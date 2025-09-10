#!/usr/bin/env python3
"""
Comprehensive Territorial Evaluation Script
Compares XML input, Smart Assigner output, and Annex ground truth for the 128 sections.
"""

import json
from collections import defaultdict, Counter
from typing import Dict, List, Set, Tuple, Any

class TerritorialEvaluator:
    """
    Comprehensive evaluator for territorial assignments across XML, Smart Assigner, and Annex.
    """
    
    def __init__(self):
        self.xml_data = {}
        self.smart_assignments = {}
        self.annex_gt = {}
        self.annex_section_ids = set()
        
    def load_xml_hierarchical(self, file_path: str) -> Dict[str, Any]:
        """
        Load and process XML hierarchical input.
        Returns a dictionary mapping section_id to territories.
        """
        print(f"Loading XML hierarchical data from: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        xml_territories = {}
        
        # Extract territories from hierarchical structure
        for part in data.get('parts', []):
            for chapter in part.get('chapters', []):
                for section in chapter.get('sections', []):
                    section_id = section.get('id', '')
                    territories = section.get('territories', [])
                    if section_id and territories:
                        xml_territories[section_id] = set(territories)
        
        print(f"  Found {len(xml_territories)} sections with territories in XML")
        return xml_territories
    
    def load_smart_assignments(self, file_path: str) -> Dict[str, Any]:
        """
        Load and process Smart Assigner output.
        Returns a dictionary mapping section_id to territories and method.
        """
        print(f"Loading Smart Assigner output from: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        assignments = {}
        
        # Process regular sections
        for section in data.get('territorial_assignments', {}).get('sections', []):
            section_id = section.get('id', '')
            territories = section.get('territories', [])
            method = section.get('source', 'unknown')
            if section_id and territories:
                assignments[section_id] = {
                    'territories': set(territories),
                    'method': method
                }
        
        # Process LLM cases (these take precedence)
        for section in data.get('territorial_assignments', {}).get('llm_cases', []):
            section_id = section.get('id', '')
            territories = section.get('territories', [])
            method = section.get('source', 'unknown')
            if section_id and territories:
                assignments[section_id] = {
                    'territories': set(territories),
                    'method': method
                }
        
        print(f"  Found {len(assignments)} sections with territories in Smart Assignments")
        return assignments
    
    def load_annex_ground_truth(self, file_path: str) -> Dict[str, Any]:
        """
        Load and process Annex ground truth.
        Returns a dictionary mapping section_id to territories (only sections, not schedules).
        """
        print(f"Loading Annex ground truth from: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        annex_territories = {}
        
        # Filter only sections (not schedules)
        for item in data:
            section_id = item.get('id', '')
            territories = item.get('territories', [])
            if section_id.startswith('section-') and territories:
                annex_territories[section_id] = set(territories)
                self.annex_section_ids.add(section_id)
        
        print(f"  Found {len(annex_territories)} sections in Annex ground truth")
        return annex_territories
    
    def normalize_territories(self, territories: Set[str]) -> Set[str]:
        """
        Normalize territory names to standard format.
        """
        expand = {
            'England and Wales': ['England', 'Wales'],
            'Great Britain': ['England', 'Wales', 'Scotland'],
            'United Kingdom': ['England', 'Wales', 'Scotland', 'Northern Ireland'],
            'UK': ['England', 'Wales', 'Scotland', 'Northern Ireland'],
        }
        
        result = set()
        for territory in territories:
            if territory in expand:
                result.update(expand[territory])
            else:
                result.add(territory)
        
        return result
    
    def compare_with_annex(self, source_data: Dict[str, Any], source_name: str) -> Dict[str, Any]:
        """
        Compare a source (XML or Smart Assigner) with Annex ground truth.
        """
        print(f"\n=== COMPARING {source_name.upper()} WITH ANNEX ===")
        
        correct = 0
        total = 0
        mismatches = []
        method_stats = defaultdict(lambda: {'correct': 0, 'total': 0})
        
        for section_id in self.annex_section_ids:
            if section_id in source_data:
                if source_name == "Smart Assigner":
                    assigned_territories = source_data[section_id]['territories']
                    method = source_data[section_id]['method']
                else:
                    assigned_territories = source_data[section_id]
                    method = 'xml_territories'
                
                annex_territories = self.normalize_territories(self.annex_gt[section_id])
                assigned_normalized = self.normalize_territories(assigned_territories)
                
                total += 1
                method_stats[method]['total'] += 1
                
                if assigned_normalized == annex_territories:
                    correct += 1
                    method_stats[method]['correct'] += 1
                else:
                    mismatches.append({
                        'section_id': section_id,
                        'assigned': sorted(assigned_normalized),
                        'annex': sorted(annex_territories),
                        'method': method
                    })
        
        accuracy = correct / total if total > 0 else 0
        
        print(f"Accuracy: {correct}/{total} = {accuracy:.3f} ({accuracy*100:.1f}%)")
        print(f"Mismatches: {len(mismatches)}")
        
        # Show method-wise accuracy
        print(f"\nMethod-wise accuracy for {source_name}:")
        for method, stats in method_stats.items():
            if stats['total'] > 0:
                method_acc = stats['correct'] / stats['total']
                print(f"  {method}: {stats['correct']}/{stats['total']} = {method_acc:.3f} ({method_acc*100:.1f}%)")
        
        # Show sample mismatches
        print(f"\nSample mismatches for {source_name}:")
        for i, mismatch in enumerate(mismatches[:20]):
            print(f"  {mismatch['section_id']}: {mismatch['assigned']} vs {mismatch['annex']} (method: {mismatch['method']})")
        
        if len(mismatches) > 10:
            print(f"  ... and {len(mismatches) - 10} more")
        
        return {
            'accuracy': accuracy,
            'correct': correct,
            'total': total,
            'mismatches': mismatches,
            'method_stats': dict(method_stats)
        }
    
    def analyze_territory_patterns(self):
        """
        Analyze common territory patterns and errors.
        """
        print(f"\n=== TERRITORY PATTERN ANALYSIS ===")
        
        # Analyze Annex patterns
        annex_patterns = Counter()
        for section_id, territories in self.annex_gt.items():
            if section_id in self.annex_section_ids:
                pattern = tuple(sorted(self.normalize_territories(territories)))
                annex_patterns[pattern] += 1
        
        print("Annex territory patterns:")
        for pattern, count in annex_patterns.most_common():
            print(f"  {list(pattern)}: {count} sections")
        
        # Analyze XML patterns
        xml_patterns = Counter()
        for section_id in self.annex_section_ids:
            if section_id in self.xml_data:
                pattern = tuple(sorted(self.normalize_territories(self.xml_data[section_id])))
                xml_patterns[pattern] += 1
        
        print(f"\nXML territory patterns (for Annex sections):")
        for pattern, count in xml_patterns.most_common():
            print(f"  {list(pattern)}: {count} sections")
        
        # Analyze Smart Assigner patterns
        smart_patterns = Counter()
        for section_id in self.annex_section_ids:
            if section_id in self.smart_assignments:
                pattern = tuple(sorted(self.normalize_territories(self.smart_assignments[section_id]['territories'])))
                smart_patterns[pattern] += 1
        
        print(f"\nSmart Assigner territory patterns (for Annex sections):")
        for pattern, count in smart_patterns.most_common():
            print(f"  {list(pattern)}: {count} sections")
    
    def run_evaluation(self, xml_file: str, smart_file: str, annex_file: str):
        """
        Run the complete evaluation.
        """
        print("=" * 80)
        print("COMPREHENSIVE TERRITORIAL EVALUATION")
        print("=" * 80)
        
        # Load all data
        self.xml_data = self.load_xml_hierarchical(xml_file)
        self.smart_assignments = self.load_smart_assignments(smart_file)
        self.annex_gt = self.load_annex_ground_truth(annex_file)
        
        print(f"\nFocus: {len(self.annex_section_ids)} sections from Annex ground truth")
        
        # Compare XML with Annex
        xml_results = self.compare_with_annex(self.xml_data, "XML")
        
        # Compare Smart Assigner with Annex
        smart_results = self.compare_with_annex(self.smart_assignments, "Smart Assigner")
        
        # Analyze patterns
        self.analyze_territory_patterns()
        
        # Summary
        print(f"\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print(f"XML vs Annex:        {xml_results['accuracy']:.3f} ({xml_results['correct']}/{xml_results['total']})")
        print(f"Smart vs Annex:      {smart_results['accuracy']:.3f} ({smart_results['correct']}/{smart_results['total']})")
        print(f"Improvement:         {smart_results['accuracy'] - xml_results['accuracy']:+.3f}")
        
        return {
            'xml_results': xml_results,
            'smart_results': smart_results
        }

def main():
    """
    Main function to run the evaluation.
    """
    evaluator = TerritorialEvaluator()
    
    # File paths
    xml_file = "territorial_llm_input_hierarchical.json"
    smart_file = "Result/territorial_assignments_32b_with_rule.json"
    annex_file = "territorial_sections_for_llm_education_complete.json"
    
    # Run evaluation
    results = evaluator.run_evaluation(xml_file, smart_file, annex_file)
    
    print(f"\nEvaluation complete!")

if __name__ == "__main__":
    main()
