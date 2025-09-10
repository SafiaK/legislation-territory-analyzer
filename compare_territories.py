#!/usr/bin/env python3
"""
Compare territories between territorial_llm_input_hierarchical.json and territorial_sections_for_llm_education.json
"""

import json
from collections import defaultdict

def load_hierarchical_data(file_path):
    """
    Load hierarchical data and create a flat mapping of id -> territories
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    territories_map = {}
    
    # Extract sections from parts
    for part in data.get('parts', []):
        for chapter in part.get('chapters', []):
            for section in chapter.get('sections', []):
                territories_map[section['id']] = set(section['territories'])
    
    # Extract schedules
    for schedule in data.get('schedules', []):
        territories_map[schedule['id']] = set(schedule['territories'])
    
    return territories_map

def load_annex_data(file_path):
    """
    Load annex data and create a mapping of id -> territories
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    territories_map = {}
    for item in data:
        territories_map[item['id']] = set(item['territories'])
    
    return territories_map

def compare_territories():
    """
    Compare territories between the two files
    """
    print("Loading data...")
    
    # Load both datasets
    hierarchical_territories = load_hierarchical_data("territorial_llm_input_hierarchical.json")
    annex_territories = load_annex_data("territorial_sections_for_llm_education.json")
    
    print(f"Hierarchical data: {len(hierarchical_territories)} items")
    print(f"Annex data: {len(annex_territories)} items")
    
    # Find common sections
    common_sections = set(hierarchical_territories.keys()) & set(annex_territories.keys())
    print(f"Common sections: {len(common_sections)}")
    
    # Find sections only in hierarchical
    only_hierarchical = set(hierarchical_territories.keys()) - set(annex_territories.keys())
    print(f"Only in hierarchical: {len(only_hierarchical)}")
    
    # Find sections only in annex
    only_annex = set(annex_territories.keys()) - set(hierarchical_territories.keys())
    print(f"Only in annex: {len(only_annex)}")
    
    # Compare territories for common sections
    matches = 0
    mismatches = []
    
    for section_id in common_sections:
        hierarchical_terr = hierarchical_territories[section_id]
        annex_terr = annex_territories[section_id]
        
        if hierarchical_terr == annex_terr:
            matches += 1
        else:
            mismatches.append({
                'section_id': section_id,
                'hierarchical': sorted(hierarchical_terr),
                'annex': sorted(annex_terr)
            })
    
    print(f"\nTerritory comparison for common sections:")
    print(f"Matches: {matches}/{len(common_sections)} ({matches/len(common_sections)*100:.1f}%)")
    print(f"Mismatches: {len(mismatches)}")
    
    if mismatches:
        print(f"\nMismatches (first 10):")
        for mismatch in mismatches[:10]:
            print(f"  {mismatch['section_id']}: Hierarchical={mismatch['hierarchical']} vs Annex={mismatch['annex']}")
    
    # Show sections only in hierarchical (schedules and others)
    if only_hierarchical:
        print(f"\nSections only in hierarchical (first 10):")
        for section_id in sorted(only_hierarchical)[:10]:
            territories = sorted(hierarchical_territories[section_id])
            print(f"  {section_id}: {territories}")
    
    # Show sections only in annex
    if only_annex:
        print(f"\nSections only in annex (first 10):")
        for section_id in sorted(only_annex)[:10]:
            territories = sorted(annex_territories[section_id])
            print(f"  {section_id}: {territories}")
    
    # Territory distribution comparison
    print(f"\nTerritory distribution comparison:")
    
    # Count territories in hierarchical data
    hierarchical_counts = defaultdict(int)
    for territories in hierarchical_territories.values():
        for territory in territories:
            hierarchical_counts[territory] += 1
    
    # Count territories in annex data
    annex_counts = defaultdict(int)
    for territories in annex_territories.values():
        for territory in territories:
            annex_counts[territory] += 1
    
    print("Hierarchical data:")
    for territory, count in sorted(hierarchical_counts.items()):
        print(f"  {territory}: {count}")
    
    print("Annex data:")
    for territory, count in sorted(annex_counts.items()):
        print(f"  {territory}: {count}")
    
    return {
        'common_sections': len(common_sections),
        'only_hierarchical': len(only_hierarchical),
        'only_annex': len(only_annex),
        'matches': matches,
        'mismatches': len(mismatches),
        'match_percentage': matches/len(common_sections)*100 if common_sections else 0,
        'mismatch_details': mismatches
    }

if __name__ == "__main__":
    results = compare_territories()
