#!/usr/bin/env python3
"""
NER Territorial Assigner
Uses spaCy NER to detect geographical locations in section content and assign territories.

Input: Hierarchical JSON with original territories from extend tags (territorial_llm_input_hierarchical.json)
Output: JSON with territories assigned to each section (ner_territorial_assignment_report.json)

Process:
1. Process only sections (ignore schedules for simplicity)
2. Use spaCy NER to detect geographical entities in section content
3. Validate detected locations against UK territories (England, Wales, Northern Ireland, Scotland)
4. If valid UK territory found, use that; otherwise use original territories from input
5. For each function write proper comments explaining functionality
"""

import json
import re
import spacy
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict

class NERTerritorialAssigner:
    """
    NER-based territorial assignment using spaCy for geographical entity recognition.
    """
    
    def __init__(self, hierarchical_json_path: str):
        """
        Initialize with hierarchical JSON input and load spaCy model.
        
        Args:
            hierarchical_json_path (str): Path to the hierarchical JSON input file
        """
        self.hierarchical_json_path = hierarchical_json_path
        
        # Load hierarchical JSON
        with open(hierarchical_json_path, 'r', encoding='utf-8') as f:
            self.hierarchical_data = json.load(f)
        
        # Load spaCy model for NER
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            print("spaCy model 'en_core_web_sm' not found. Please install it using:")
            print("python -m spacy download en_core_web_sm")
            raise
        
        # UK territories mapping for validation
        self.uk_territories = {
            'England': ['England', 'English', 'London', 'Manchester', 'Birmingham', 'Liverpool', 'Leeds', 'Sheffield', 'Bristol', 'Newcastle', 'Nottingham', 'Leicester', 'Coventry', 'Bradford', 'Cardiff', 'Belfast', 'Edinburgh', 'Glasgow', 'Aberdeen', 'Dundee', 'Stirling', 'Inverness', 'Perth', 'Dumfries', 'Ayr', 'Kilmarnock', 'Greenock', 'Paisley', 'Hamilton', 'Motherwell', 'Clydebank', 'Livingston', 'Cumbernauld', 'Kirkcaldy', 'Dunfermline', 'Airdrie', 'Irvine', 'Rutherglen', 'East Kilbride', 'Greenock', 'Paisley', 'Hamilton', 'Motherwell', 'Clydebank', 'Livingston', 'Cumbernauld', 'Kirkcaldy', 'Dunfermline', 'Airdrie', 'Irvine', 'Rutherglen', 'East Kilbride'],
            'Wales': ['Wales', 'Welsh', 'Cardiff', 'Swansea', 'Newport', 'Wrexham', 'Barry', 'Caerphilly', 'Rhondda', 'Merthyr Tydfil', 'Bridgend', 'Port Talbot', 'Aberdare', 'Pontypridd', 'Caernarfon', 'Bangor', 'Llandudno', 'Colwyn Bay', 'Rhyl', 'Prestatyn', 'Denbigh', 'Ruthin', 'Mold', 'Flint', 'Holyhead', 'Llangefni', 'Pwllheli', 'Porthmadog', 'Dolgellau', 'Bala', 'Corwen', 'Llanrwst', 'Conwy', 'Llandudno', 'Colwyn Bay', 'Rhyl', 'Prestatyn', 'Denbigh', 'Ruthin', 'Mold', 'Flint', 'Holyhead', 'Llangefni', 'Pwllheli', 'Porthmadog', 'Dolgellau', 'Bala', 'Corwen', 'Llanrwst', 'Conwy'],
            'Scotland': ['Scotland', 'Scottish', 'Edinburgh', 'Glasgow', 'Aberdeen', 'Dundee', 'Stirling', 'Inverness', 'Perth', 'Dumfries', 'Ayr', 'Kilmarnock', 'Greenock', 'Paisley', 'Hamilton', 'Motherwell', 'Clydebank', 'Livingston', 'Cumbernauld', 'Kirkcaldy', 'Dunfermline', 'Airdrie', 'Irvine', 'Rutherglen', 'East Kilbride', 'Highlands', 'Lowlands', 'Hebrides', 'Orkney', 'Shetland', 'Western Isles', 'Outer Hebrides', 'Inner Hebrides', 'Skye', 'Lewis', 'Harris', 'Uist', 'Barra', 'Mull', 'Islay', 'Jura', 'Arran', 'Bute', 'Argyll', 'Bute', 'Dumfries and Galloway', 'Borders', 'Lothian', 'Fife', 'Tayside', 'Grampian', 'Highland', 'Strathclyde', 'Central', 'Lothian', 'Fife', 'Tayside', 'Grampian', 'Highland', 'Strathclyde', 'Central'],
            'Northern Ireland': ['Northern Ireland', 'Northern Irish', 'Belfast', 'Derry', 'Londonderry', 'Lisburn', 'Newry', 'Armagh', 'Downpatrick', 'Coleraine', 'Ballymena', 'Carrickfergus', 'Larne', 'Antrim', 'Ballymoney', 'Ballyclare', 'Comber', 'Donaghadee', 'Holywood', 'Bangor', 'Newtownards', 'Ards', 'North Down', 'Castlereagh', 'Lisburn', 'Banbridge', 'Craigavon', 'Dungannon', 'Cookstown', 'Magherafelt', 'Coleraine', 'Ballymoney', 'Ballyclare', 'Comber', 'Donaghadee', 'Holywood', 'Bangor', 'Newtownards', 'Ards', 'North Down', 'Castlereagh', 'Lisburn', 'Banbridge', 'Craigavon', 'Dungannon', 'Cookstown', 'Magherafelt']
        }
        
        # Initialize statistics
        self.stats = {
            "total_sections": 0,
            "ner_territories_found": 0,
            "original_territories_used": 0,
            "no_territories_found": 0
        }
    
    def extract_geographical_entities(self, text: str) -> List[Dict[str, Any]]:
        """
        Extract geographical entities from text using spaCy NER.
        
        Args:
            text (str): Input text to analyze
            
        Returns:
            List[Dict[str, Any]]: List of geographical entities with their labels and confidence
        """
        if not text or not text.strip():
            return []
        
        # Process text with spaCy
        doc = self.nlp(text)
        
        # Extract geographical entities
        geo_entities = []
        for ent in doc.ents:
            if ent.label_ in ['GPE', 'LOC', 'FAC']:  # Geopolitical entity, Location, Facility
                geo_entities.append({
                    'text': ent.text,
                    'label': ent.label_,
                    'start': ent.start_char,
                    'end': ent.end_char,
                    'confidence': 1.0  # spaCy doesn't provide confidence scores by default
                })
        
        return geo_entities
    
    def validate_uk_territory(self, entity_text: str) -> Optional[str]:
        """
        Validate if a geographical entity belongs to UK territories.
        
        Args:
            entity_text (str): The geographical entity text to validate
            
        Returns:
            Optional[str]: The UK territory name if valid, None otherwise
        """
        entity_lower = entity_text.lower().strip()
        
        # Check against UK territories
        for territory, locations in self.uk_territories.items():
            for location in locations:
                if location.lower() == entity_lower or location.lower() in entity_lower:
                    return territory
        
        # Additional pattern matching for common UK territory indicators
        if re.search(r'\b(england|english)\b', entity_lower):
            return 'England'
        elif re.search(r'\b(wales|welsh)\b', entity_lower):
            return 'Wales'
        elif re.search(r'\b(scotland|scottish)\b', entity_lower):
            return 'Scotland'
        elif re.search(r'\b(northern ireland|northern irish)\b', entity_lower):
            return 'Northern Ireland'
        
        return None
    
    def assign_territory_from_ner(self, content: str, original_territories: List[str]) -> Tuple[List[str], str, Dict[str, Any]]:
        """
        Assign territories based on NER analysis of content.
        
        Args:
            content (str): Section content to analyze
            original_territories (List[str]): Original territories from input JSON
            
        Returns:
            Tuple[List[str], str, Dict[str, Any]]: (assigned_territories, reasoning, ner_details)
        """
        # Extract geographical entities
        geo_entities = self.extract_geographical_entities(content)
        
        # Find valid UK territories
        valid_territories = set()
        ner_details = {
            'entities_found': len(geo_entities),
            'valid_territories': [],
            'invalid_entities': []
        }
        
        for entity in geo_entities:
            territory = self.validate_uk_territory(entity['text'])
            if territory:
                valid_territories.add(territory)
                ner_details['valid_territories'].append({
                    'entity': entity['text'],
                    'territory': territory,
                    'label': entity['label']
                })
            else:
                ner_details['invalid_entities'].append({
                    'entity': entity['text'],
                    'label': entity['label']
                })
        
        # Determine final territories
        if valid_territories:
            assigned_territories = list(valid_territories)
            reasoning = f"NER found valid UK territories: {', '.join(assigned_territories)}"
            self.stats["ner_territories_found"] += 1
        else:
            assigned_territories = original_territories
            reasoning = f"No valid UK territories found in NER analysis. Using original territories: {', '.join(original_territories)}"
            self.stats["original_territories_used"] += 1
        
        return assigned_territories, reasoning, ner_details
    
    def assign_territory_to_section(self, section_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assign territory to a section using NER analysis.
        
        Args:
            section_data (Dict[str, Any]): Section data from hierarchical JSON
            
        Returns:
            Dict[str, Any]: Assignment result with territories and reasoning
        """
        section_id = section_data.get('id', '')
        content = section_data.get('content', '')
        title = section_data.get('title', '')
        original_territories = section_data.get('territories', [])
        
        # Combine title and content for analysis
        full_text = f"{title} {content}" if title else content
        
        # Assign territories using NER
        assigned_territories, reasoning, ner_details = self.assign_territory_from_ner(
            full_text, original_territories
        )
        
        return {
            "id": section_id,
            "territories": assigned_territories,
            "source": "ner_analysis",
            "reasoning": reasoning,
            "ner_details": ner_details,
            "original_territories": original_territories,
            "content_preview": content[:200] + "..." if len(content) > 200 else content
        }
    
    def process_all_sections(self) -> Dict[str, Any]:
        """
        Process all sections from the hierarchical JSON using NER analysis.
        
        Returns:
            Dict[str, Any]: Results with all processed sections and statistics
        """
        results = {
            "sections": [],
            "statistics": self.stats.copy(),
            "ner_analysis_summary": {
                "total_entities_found": 0,
                "valid_territories_found": 0,
                "invalid_entities_found": 0
            }
        }
        
        # Process all sections from hierarchical JSON
        for part in self.hierarchical_data.get('parts', []):
            for chapter in part.get('chapters', []):
                for section in chapter.get('sections', []):
                    if section.get('id') and section.get('id').strip():
                        # Assign territory using NER
                        assignment = self.assign_territory_to_section(section)
                        results["sections"].append(assignment)
                        results["statistics"]["total_sections"] += 1
                        
                        # Update NER analysis summary
                        ner_details = assignment.get('ner_details', {})
                        results["ner_analysis_summary"]["total_entities_found"] += ner_details.get('entities_found', 0)
                        results["ner_analysis_summary"]["valid_territories_found"] += len(ner_details.get('valid_territories', []))
                        results["ner_analysis_summary"]["invalid_entities_found"] += len(ner_details.get('invalid_entities', []))
        
        return results
    
    def generate_report(self, output_path: str) -> Dict[str, Any]:
        """
        Generate territorial assignment report based on NER analysis.
        
        Args:
            output_path (str): Path to save the output report
            
        Returns:
            Dict[str, Any]: The generated report
        """
        # Process all sections
        results = self.process_all_sections()
        
        # Create report
        report = {
            "territorial_assignments": results,
            "summary": {
                "total_sections_processed": results["statistics"]["total_sections"],
                "ner_territories_found": results["statistics"]["ner_territories_found"],
                "original_territories_used": results["statistics"]["original_territories_used"],
                "ner_analysis_summary": results["ner_analysis_summary"]
            }
        }
        
        # Save report
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"Generated NER territorial assignment report: {output_path}")
        print(f"Total sections processed: {results['statistics']['total_sections']}")
        print(f"NER territories found: {results['statistics']['ner_territories_found']}")
        print(f"Original territories used: {results['statistics']['original_territories_used']}")
        print(f"Total entities found: {results['ner_analysis_summary']['total_entities_found']}")
        print(f"Valid territories found: {results['ner_analysis_summary']['valid_territories_found']}")
        print(f"Invalid entities found: {results['ner_analysis_summary']['invalid_entities_found']}")
        
        return report

def main():
    """
    Example usage of the NERTerritorialAssigner.
    """
    assigner = NERTerritorialAssigner(
        hierarchical_json_path="territorial_llm_input_hierarchical.json"
    )
    
    # Generate report
    report = assigner.generate_report("ner_territorial_assignment_report.json")
    
    print("\nNER Territorial Assignment completed!")
    print("Report saved to: ner_territorial_assignment_report.json")

if __name__ == "__main__":
    main()
