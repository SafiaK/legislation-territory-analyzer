#!/usr/bin/env python3
"""
Complete Annex to LLM Input Generator
Generates territorial_sections_for_llm_education.json from both sections and schedules tables.
"""

import xml.etree.ElementTree as ET
import json
import re
from typing import Dict, List, Any

class CompleteAnnexToLLMInputGenerator:
    """
    Generates LLM input JSON from both sections and schedules tables in the Annex.
    """
    
    def __init__(self, xml_file_path: str):
        """
        Initialize with the Annex XML file.
        """
        self.xml_file_path = xml_file_path
        self.tree = ET.parse(xml_file_path)
        self.root = self.tree.getroot()
    
    def normalize_territory(self, territory_text: str) -> List[str]:
        """
        Normalize territory labels to canonical territories.
        """
        territory_text = territory_text.strip()
        
        # Normalize variations
        if territory_text in ["England only", "England Only"]:
            return ["England"]
        elif territory_text in ["Wales only", "Wales Only"]:
            return ["Wales"]
        elif territory_text == "England and Wales":
            return ["England", "Wales"]
        elif territory_text == "United Kingdom":
            return ["England", "Wales", "Scotland", "Northern Ireland"]
        elif territory_text == "Great Britain":
            return ["England", "Wales", "Scotland"]
        else:
            # Default case - return as is
            return [territory_text]
    
    def extract_all_from_annex(self) -> List[Dict[str, Any]]:
        """
        Extract sections and schedules from both Annex tables.
        """
        items = []
        
        # Find both tables
        tables = self.root.findall(".//{http://www.w3.org/1999/xhtml}table")
        
        for table in tables:
            thead = table.find(".//{http://www.w3.org/1999/xhtml}thead")
            if thead is not None:
                header_text = ET.tostring(thead, method='text', encoding='unicode')
                
                # Check if this is the sections table
                if "Section number" in header_text:
                    items.extend(self._extract_from_table(table, "section"))
                # Check if this is the schedules table
                elif "Schedule number" in header_text:
                    items.extend(self._extract_from_table(table, "schedule"))
        
        return items
    
    def _extract_from_table(self, table, item_type: str) -> List[Dict[str, Any]]:
        """
        Extract items from a specific table (sections or schedules).
        """
        items = []
        tbody = table.find(".//{http://www.w3.org/1999/xhtml}tbody")
        
        if tbody is not None:
            for row in tbody.findall(".//{http://www.w3.org/1999/xhtml}tr"):
                # Check both td and th cells
                cells = row.findall(".//{http://www.w3.org/1999/xhtml}td") + row.findall(".//{http://www.w3.org/1999/xhtml}th")
                if len(cells) >= 4:
                    # Try different cell arrangements
                    item_num = None
                    title = None
                    application = None
                    
                    # Check if first cell is a number (item number)
                    if cells[0].text and cells[0].text.strip().isdigit():
                        item_num = cells[0].text
                        title = cells[1].text
                        application = cells[2].text
                    # Check if second cell is a number (item number)
                    elif cells[1].text and cells[1].text.strip().isdigit():
                        item_num = cells[1].text
                        title = cells[2].text
                        application = cells[3].text
                    
                    if item_num and item_num.strip().isdigit():
                        item_id = f"{item_type}-{item_num.strip()}"
                        territories = self.normalize_territory(application)
                        
                        items.append({
                            "id": item_id,
                            "text": title.strip() if title else "",
                            "territories": territories
                        })
        
        return items
    
    def generate_llm_input(self) -> List[Dict[str, Any]]:
        """
        Generate the LLM input from both Annex tables.
        """
        return self.extract_all_from_annex()
    
    def save_to_file(self, output_path: str):
        """
        Generate and save the LLM input to a file.
        """
        llm_input = self.generate_llm_input()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(llm_input, f, indent=2, ensure_ascii=False)
        
        # Count sections and schedules
        sections = [item for item in llm_input if item['id'].startswith('section-')]
        schedules = [item for item in llm_input if item['id'].startswith('schedule-')]
        
        print(f"Generated complete LLM input from Annex with {len(llm_input)} items")
        print(f"Total sections: {len(sections)}")
        print(f"Total schedules: {len(schedules)}")
        
        # Show territorial distribution
        territory_counts = {}
        for item in llm_input:
            for territory in item['territories']:
                territory_counts[territory] = territory_counts.get(territory, 0) + 1
        
        print(f"\nTerritorial distribution:")
        for territory, count in sorted(territory_counts.items()):
            print(f"  {territory}: {count}")
        
        return llm_input

def main():
    """
    Example usage of the CompleteAnnexToLLMInputGenerator.
    """
    generator = CompleteAnnexToLLMInputGenerator("Data/data.xml")
    
    # Generate and save the input
    llm_input = generator.save_to_file("territorial_sections_for_llm_education_complete.json")
    
    # Show some examples
    print("\nFirst 5 items:")
    for item in llm_input[:5]:
        print(f"  {item['id']}: {item['territories']} - {item['text'][:50]}...")
    
    # Show last 5 items
    print("\nLast 5 items:")
    for item in llm_input[-5:]:
        print(f"  {item['id']}: {item['territories']} - {item['text'][:50]}...")

if __name__ == "__main__":
    main()
