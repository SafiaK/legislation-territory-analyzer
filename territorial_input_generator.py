#!/usr/bin/env python3
"""
Territorial Input Generator for LLM Classification
Generates hierarchical JSON with sections/schedules and territorial extent information from AKN tags.
"""

import xml.etree.ElementTree as ET
import json
import re
from typing import Dict, List, Any, Optional
from collections import defaultdict

class TerritorialInputGenerator:
    """
    Generates comprehensive territorial input JSON for LLM classification.
    Extracts hierarchical structure and territorial extent information from AKN tags.
    """
    
    def __init__(self, xml_file_path: str):
        """
        Initialize with the main legislation XML file.
        """
        self.xml_file_path = xml_file_path
        self.tree = ET.parse(xml_file_path)
        self.root = self.tree.getroot()
        
        # Define namespace mappings
        self.namespaces = {
            'akn': 'http://docs.oasis-open.org/legaldocml/ns/akn/3.0',
            'ukm': 'http://www.legislation.gov.uk/namespaces/metadata'
        }
        
        # Territorial extent mappings from AKN tags
        self.territorial_mappings = {
            'E+W': ['England', 'Wales'],
            'E': ['England'],
            'W': ['Wales'],
            'S': ['Scotland'],
            'NI': ['Northern Ireland'],
            'UK': ['United Kingdom'],
            'GB': ['England', 'Wales', 'Scotland']
        }
    
    def extract_territorial_extent(self, element) -> List[str]:
        """
        Extract territorial extent from AKN tags and attributes.
        """
        territories = []
        
        # Check for extent attribute
        extent = element.get('extent', '')
        if extent:
            territories.extend(self.territorial_mappings.get(extent, [extent]))
        
        # Check for extent in metadata
        extent_elem = element.find('.//{http://www.legislation.gov.uk/namespaces/metadata}extent')
        if extent_elem is not None and extent_elem.text:
            extent_text = extent_elem.text.strip()
            territories.extend(self.territorial_mappings.get(extent_text, [extent_text]))
        
        # Check for territorial scope in content
        content = ET.tostring(element, method='text', encoding='unicode').lower()
        
        # Look for territorial indicators in text
        # if 'england' in content and 'wales' in content:
        #     territories.extend(['England', 'Wales'])
        # elif 'england' in content:
        #     territories.append('England')
        # elif 'wales' in content:
        #     territories.append('Wales')
        # elif 'scotland' in content:
        #     territories.append('Scotland')
        # elif 'northern ireland' in content:
        #     territories.append('Northern Ireland')
        
        # Remove duplicates and return
        return list(set(territories)) if territories else ['England', 'Wales']  # Default fallback
    
    def extract_section_content(self, element) -> str:
        """
        Extract clean text content from a section element.
        """
        # Remove metadata and get clean text
        content = ""
        for child in element:
            if child.tag.endswith('}num') or child.tag.endswith('}heading'):
                continue
            content += ET.tostring(child, method='text', encoding='unicode')
        
        # Clean up the text
        content = re.sub(r'\s+', ' ', content.strip())
        return content
    
    def process_section(self, element) -> Dict[str, Any]:
        """
        Process a single section element.
        """
        eid = element.get('eId', '')
        title = ""
        content = ""
        
        # Extract title
        heading = element.find('.//{*}heading')
        if heading is not None:
            title = ET.tostring(heading, method='text', encoding='unicode').strip()
        
        # Extract content
        content = self.extract_section_content(element)
        
        # Extract territorial extent
        territories = self.extract_territorial_extent(element)
        
        return {
            "id": eid,
            "title": title,
            "content": content,
            "territories": territories
        }
    
    def process_schedule(self, element) -> Dict[str, Any]:
        """
        Process a single schedule element.
        """
        eid = element.get('eId', '')
        title = ""
        content = ""
        
        # Extract title
        heading = element.find('.//{*}heading')
        if heading is not None:
            title = ET.tostring(heading, method='text', encoding='unicode').strip()
        
        # Extract content
        content = self.extract_section_content(element)
        
        # Extract territorial extent
        territories = self.extract_territorial_extent(element)
        
        return {
            "id": eid,
            "title": title,
            "content": content,
            "territories": territories
        }
    
    def build_hierarchical_structure(self) -> Dict[str, Any]:
        """
        Build hierarchical structure with parts, chapters, sections, and schedules.
        """
        structure = {
            "metadata": {
                "title": "Education Act 2005",
                "year": "2005",
                "number": "18",
                "total_sections": 0,
                "total_schedules": 0
            },
            "parts": [],
            "schedules": []
        }
        
        # Find all parts
        parts = self.root.findall('.//{*}part')
        for part in parts:
            part_eid = part.get('eId', '')
            part_title = ""
            
            # Extract part title
            part_heading = part.find('.//{*}heading')
            if part_heading is not None:
                part_title = ET.tostring(part_heading, method='text', encoding='unicode').strip()
            
            part_data = {
                "id": part_eid,
                "title": part_title,
                "chapters": []
            }
            
            # Find chapters within this part
            chapters = part.findall('.//{*}chapter')
            for chapter in chapters:
                chapter_eid = chapter.get('eId', '')
                chapter_title = ""
                
                # Extract chapter title
                chapter_heading = chapter.find('.//{*}heading')
                if chapter_heading is not None:
                    chapter_title = ET.tostring(chapter_heading, method='text', encoding='unicode').strip()
                
                chapter_data = {
                    "id": chapter_eid,
                    "title": chapter_title,
                    "sections": []
                }
                
                # Find sections within this chapter
                sections = chapter.findall('.//{*}section')
                for section in sections:
                    section_data = self.process_section(section)
                    chapter_data["sections"].append(section_data)
                    structure["metadata"]["total_sections"] += 1
                
                part_data["chapters"].append(chapter_data)
            
            # Also find sections directly under part (not in chapters)
            direct_sections = part.findall('.//{*}section')
            for section in direct_sections:
                # Check if this section is not already in a chapter
                section_eid = section.get('eId', '')
                already_in_chapter = False
                
                for chapter in part_data["chapters"]:
                    for existing_section in chapter["sections"]:
                        if existing_section["id"] == section_eid:
                            already_in_chapter = True
                            break
                
                if not already_in_chapter:
                    section_data = self.process_section(section)
                    # For direct sections, use section title as chapter title for better territorial analysis
                    chapter_title = section_data.get("title", "Direct Sections")
                    if not chapter_title or chapter_title.strip() == "":
                        chapter_title = "Direct Sections"
                    
                    part_data["chapters"].append({
                        "id": f"direct-sections-{part_eid}",
                        "title": chapter_title,  # Use section title instead of "Direct Sections"
                        "sections": [section_data]
                    })
                    structure["metadata"]["total_sections"] += 1
            
            structure["parts"].append(part_data)
        
        # Find all schedules
        schedules = self.root.findall('.//{*}hcontainer[@name="schedule"]')
        for schedule in schedules:
            schedule_data = self.process_schedule(schedule)
            structure["schedules"].append(schedule_data)
            structure["metadata"]["total_schedules"] += 1
        
        return structure
    
    def generate_llm_input(self) -> Dict[str, Any]:
        """
        Generate hierarchical LLM input JSON structure.
        """
        hierarchical_structure = {
            "parts": [],
            "schedules": []
        }
        
        # Find all parts and process sections within them
        parts = self.root.findall('.//{*}part')
        for part in parts:
            part_eid = part.get('eId', '')
            part_title = ""
            
            # Extract part title
            part_heading = part.find('.//{*}heading')
            if part_heading is not None:
                part_title = ET.tostring(part_heading, method='text', encoding='unicode').strip()
            
            part_data = {
                "id": part_eid,
                "title": part_title,
                "chapters": []
            }
            
            # Find chapters within this part
            chapters = part.findall('.//{*}chapter')
            for chapter in chapters:
                chapter_eid = chapter.get('eId', '')
                chapter_title = ""
                
                # Extract chapter title
                chapter_heading = chapter.find('.//{*}heading')
                if chapter_heading is not None:
                    chapter_title = ET.tostring(chapter_heading, method='text', encoding='unicode').strip()
                
                chapter_data = {
                    "id": chapter_eid,
                    "title": chapter_title,
                    "sections": []
                }
                
                # Find sections within this chapter
                sections = chapter.findall('.//{*}section')
                for section in sections:
                    section_data = self.process_section(section)
                    chapter_data["sections"].append(section_data)
                
                part_data["chapters"].append(chapter_data)
            
            # Also find sections directly under part (not in chapters)
            direct_sections = part.findall('.//{*}section')
            if direct_sections:
                # Check if any sections are not already in chapters
                unprocessed_sections = []
                for section in direct_sections:
                    section_eid = section.get('eId', '')
                    already_in_chapter = False
                    
                    for chapter in part_data["chapters"]:
                        for existing_section in chapter["sections"]:
                            if existing_section["id"] == section_eid:
                                already_in_chapter = True
                                break
                    
                    if not already_in_chapter:
                        unprocessed_sections.append(section)
                
                if unprocessed_sections:
                    # Process each unprocessed section as its own "chapter" using section title
                    for section in unprocessed_sections:
                        section_data = self.process_section(section)
                        
                        # Use section title as chapter title for better territorial analysis
                        chapter_title = section_data.get("title", "Direct Sections")
                        if not chapter_title or chapter_title.strip() == "":
                            chapter_title = "Direct Sections"
                        
                        # Create individual chapter for each direct section
                        direct_chapter = {
                            "id": f"direct-section-{section_data.get('id', '')}",
                            "title": chapter_title,  # Use section title as chapter title
                            "sections": [section_data]
                        }
                        part_data["chapters"].append(direct_chapter)
            
            hierarchical_structure["parts"].append(part_data)
        
        # Find all schedules
        schedules = self.root.findall('.//{*}hcontainer[@name="schedule"]')
        for schedule in schedules:
            schedule_data = self.process_schedule(schedule)
            hierarchical_structure["schedules"].append(schedule_data)
        
        return hierarchical_structure
    
    def save_to_file(self, output_path: str):
        """
        Generate and save the LLM input to a file.
        """
        llm_input = self.generate_llm_input()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(llm_input, f, indent=2, ensure_ascii=False)
        
        # Count sections and schedules
        sections_count = 0
        for part in llm_input["parts"]:
            for chapter in part["chapters"]:
                sections_count += len(chapter["sections"])
        
        schedules_count = len(llm_input["schedules"])
        
        print(f"Generated hierarchical LLM input")
        print(f"Total parts: {len(llm_input['parts'])}")
        print(f"Total sections: {sections_count}")
        print(f"Total schedules: {schedules_count}")
        
        return llm_input

def main():
    """
    Example usage of the TerritorialInputGenerator.
    """
    generator = TerritorialInputGenerator("Education_Act_2005.xml")
    
    # Generate and save the input
    llm_input = generator.save_to_file("territorial_llm_input_hierarchical.json")
    
    # Show structure
    print(f"\nHierarchical structure:")
    for i, part in enumerate(llm_input["parts"]):
        print(f"  Part {i+1}: {part['title']}")
        for j, chapter in enumerate(part["chapters"]):
            print(f"    Chapter {j+1}: {chapter['title']} ({len(chapter['sections'])} sections)")
    
    print(f"\nSchedules: {len(llm_input['schedules'])}")
    
    # Show territorial distribution
    territory_counts = defaultdict(int)
    for part in llm_input["parts"]:
        for chapter in part["chapters"]:
            for section in chapter["sections"]:
                for territory in section['territories']:
                    territory_counts[territory] += 1
    
    for schedule in llm_input["schedules"]:
        for territory in schedule['territories']:
            territory_counts[territory] += 1
    
    print(f"\nTerritorial distribution:")
    for territory, count in sorted(territory_counts.items()):
        print(f"  {territory}: {count}")

if __name__ == "__main__":
    main()
