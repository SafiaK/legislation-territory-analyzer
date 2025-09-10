#!/usr/bin/env python3
"""
Smart Territorial Assigner
Intelligently assigns territorial extent to sections based on content analysis.

Input: Hierarchical JSON with original territories from extend tags (territorial_llm_input_hierarchical.json)
Output: JSON with territories assigned to each section (smart_territorial_assignment_report.json)

Process:
1. Process only sections (ignore schedules for simplicity)
2. Check chapter heading for explicit territorial mentions → assign and move to next
3. If not found, check content for territorial mentions → assign and move to next
4. For each section, keep list of current chapter title and previous chapters up to the part
5. If section not found in chapter title, send list of titles to LLM for analysis
6. LLM: Use Ollama with deepseek-r1:8b model
"""


import json
import re
import requests
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict

prompt_instruction_with_KG_rules = """

ANALYSIS INSTRUCTIONS:
1. Look for section heading and if it mentions a specific territory, that is the controlling territory for all its sections.
2. Then start with the current chapter title. If it mentions a specific territory, that is the controlling territory for all its sections.
3. If the current chapter title says it continues or builds on an earlier chapter, then inherit only from that specific referenced chapter, not from all previous chapters.
4. Do not merge territories from unrelated earlier chapters. Only inherit from the one that the current chapter explicitly continues.
5. If the current chapter provides no territorial signal, then look upwards to its immediate parent part title; if still absent, fall back to analyzing the section content.
Also provide a reasoning for the extracted territories.

There are some rules or Knowledge which you should also consider while making the decision. 
[[
   "If a provision of the Act assigns a role or power solely to the **Secretary of State** (with no reference to Welsh authorities), that provision applies **only in England**.",
    "If a provision assigns duties or powers to the **National Assembly for Wales** or Welsh Ministers (and does not mention the Secretary of State), it applies **only in Wales**.",
    "If a section provides for roles of **both** the Secretary of State **and** the National Assembly for Wales (for example, giving each authority parallel powers in their jurisdiction), then it applies in **England and Wales**.",
    "Any section whose title explicitly includes a territory name (e.g., \"in England\" or \"in Wales\") is confined to that territory accordingly (England-only or Wales-only as named).",
    "If a section revolves around a Wales-specific institution or concept (for example, **HEFCW** – the Higher Education Funding Council for Wales – or **Estyn**, the Welsh inspectorate), it is a **Wales-only** provision.",
    "If a section addresses an initiative or concept unique to England’s education policy (for instance, **school profiles** or local authority target-setting introduced only in England), it applies **only in England**.",
    "When sections fall under a Part or Chapter explicitly designated for a specific country, they carry that **same territorial scope** unless stated otherwise. (For example, provisions in a chapter labeled for England remain England-only, and those under a Wales-designated chapter are Wales-only.)",
    "A provision explicitly dealing with cross-border issues between England and Wales inherently **applies to both** (e.g., a rule about a local authority not establishing a school across the England–Wales border applies in both jurisdictions).",
    "If a section involves matters that require a **UK-wide scope** (such as information sharing with UK-wide agencies or schemes like Education Maintenance Allowances), that section extends to the **whole United Kingdom**.",
   "Where the Act implements a policy for England but explicitly leaves it to Wales to opt in via future Welsh legislation or orders, the current provision is **England-only** in effect.",
  "When a section’s text explicitly distinguishes between England and Wales (for example, providing separate definitions or clauses for each), it indicates the section applies in **both England and Wales** (with territory-specific details as outlined)."
  
]]
"""
prompt_without_KG_rules ="""
ANALYSIS INSTRUCTIONS:
1. Look for section heading and if it mentions a specific territory, that is the controlling territory for all its sections.
2. Then start with the current chapter title. If it mentions a specific territory, that is the controlling territory for all its sections.
3. If the current chapter title says it continues or builds on an earlier chapter, then inherit only from that specific referenced chapter, not from all previous chapters.
4. Do not merge territories from unrelated earlier chapters. Only inherit from the one that the current chapter explicitly continues.
5. If the current chapter provides no territorial signal, then look upwards to its immediate parent part title; if still absent, fall back to analyzing the section content.
Also provide a reasoning for the extracted territories.
"""
class SmartTerritorialAssigner:
    """
    Smart territorial assignment based on content analysis and LLM assistance.
    """
    
    def __init__(self, hierarchical_json_path: str):
        """
        Initialize with hierarchical JSON input.
        """
        self.hierarchical_json_path = hierarchical_json_path
        
        # Load hierarchical JSON
        with open(hierarchical_json_path, 'r', encoding='utf-8') as f:
            self.hierarchical_data = json.load(f)
        
        # Ollama configuration
        self.ollama_url = "http://localhost:11434/api/generate"
        self.model_name = "deepseek-r1:32b"
        
        # Initialize prompt logging
        self.prompt_log_file = "llm_prompts_log.txt"
        self._initialize_prompt_log()
        
        # Territorial keywords for content analysis
        self.territorial_keywords = {
            'England': ['England', 'English', 'Secretary of State', 'Secretary of State for Education'],
            'Wales': ['Wales', 'Welsh', 'Assembly', 'Senedd', 'Welsh Assembly', 'Welsh Government'],
            'Scotland': ['Scotland', 'Scottish', 'Scottish Parliament', 'Scottish Government'],
            'Northern Ireland': ['Northern Ireland', 'Northern Irish', 'Northern Ireland Assembly']
        }
    
    def _initialize_prompt_log(self):
        """Initialize the prompt log file."""
        with open(self.prompt_log_file, 'w', encoding='utf-8') as f:
            f.write("LLM PROMPTS LOG\n")
            f.write("=" * 80 + "\n\n")
    
    def _log_prompt_to_file(self, section_id: str, prompt: str):
        """Log a prompt to the text file."""
        with open(self.prompt_log_file, 'a', encoding='utf-8') as f:
            f.write(f"PROMPT FOR SECTION: {section_id}\n")
            f.write("=" * 80 + "\n")
            f.write(prompt)
            f.write("\n\n" + "=" * 80 + "\n\n")
    
    def query_llm(self, prompt: str) -> str:
        """
        Query Ollama LLM for territorial analysis.
        """
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False
        }
        try:
            response = requests.post(self.ollama_url, json=payload, timeout=90)
            response.raise_for_status()
            result = response.json()
            return result.get('response', '').strip()
        except requests.exceptions.Timeout as e:
            print(f"LLM query timed out, retrying once: {e}")
            try:
                response = requests.post(self.ollama_url, json=payload, timeout=240)
                response.raise_for_status()
                result = response.json()
                return result.get('response', '').strip()

            except Exception as e2:
                print(f"LLM query failed after retry: {e2}")
                
                return json.dumps({"territories": ["England", "Wales"], "reasoning": "Default fallback"})  # Default fallback
        except Exception as e:
            print(f"LLM query failed: {e}")
            return json.dumps({"territories": ["England", "Wales"], "reasoning": "Default fallback"})  # Default fallback
    
    def get_comprehensive_context(self, section_id: str) -> Dict[str, Any]:
        """
        Get comprehensive context for a section including all previous chapters in the part.
        """
        context = {
            "section_id": section_id,
            "current_chapter_number": None,
            "current_chapter_title": None,
            "part_title": None,
            "previous_chapters": [],
            "all_chapters_in_part": [],
            "chapter_hierarchy": []
        }
        
        # Search through parts and chapters to find the section
        for part in self.hierarchical_data.get('parts', []):
            part_title = part.get('title', 'Unknown')
            chapters = part.get('chapters', [])
            
            for chapter_idx, chapter in enumerate(chapters):
                chapter_title = chapter.get('title', 'Unknown')
                sections = chapter.get('sections', [])
                
                for section in sections:
                    if section.get('id') == section_id:
                        # Found the section, build comprehensive context
                        context["current_chapter_number"] = chapter_idx + 1
                        context["current_chapter_title"] = chapter_title
                        context["part_title"] = part_title
                        
                        # Get all chapters in this part
                        context["all_chapters_in_part"] = [
                            {"number": i+1, "title": ch.get('title', 'Unknown')} 
                            for i, ch in enumerate(chapters)
                        ]
                        
                        # Get previous chapters (all chapters before current one)
                        context["previous_chapters"] = [
                            {"number": i+1, "title": ch.get('title', 'Unknown')} 
                            for i, ch in enumerate(chapters[:chapter_idx])
                        ]
                        
                        # Build hierarchy for backward compatibility
                        context["chapter_hierarchy"] = [
                            f"Part: {part_title}",
                            f"Current Chapter {chapter_idx + 1}: {chapter_title}"
                        ]
                        
                        # Add previous chapters to hierarchy
                        for prev_ch in context["previous_chapters"]:
                            context["chapter_hierarchy"].append(f"Previous Chapter {prev_ch['number']}: {prev_ch['title']}")
                        
                        return context
        
        return context
    
    def analyze_territorial_content(self, text: str) -> Dict[str, int]:
        """
        Analyze text content for territorial references.
        """
        text_lower = text.lower()
        territorial_counts = {}
        
        # Count territorial keywords
        for territory, keywords in self.territorial_keywords.items():
            count = 0
            for keyword in keywords:
                count += text_lower.count(keyword.lower())
            territorial_counts[territory] = count
        
        # Count territorial phrases
        for phrase, variations in self.territorial_keywords.items():
            count = 0
            for variation in variations:
                count += text_lower.count(variation.lower())
            territorial_counts[phrase] = count
        
        return territorial_counts
    
    def assign_territory_from_chapter_heading(self, chapter_heading: str) -> Optional[List[str]]:
        """
        Assign territory based on explicit chapter heading mentions.
        """
        if not chapter_heading:
            return None
        
        heading_lower = chapter_heading.lower()
        
        # Check for explicit territorial mentions
        if 'wales' in heading_lower and 'england' not in heading_lower:
            return ['Wales']
        elif 'england' in heading_lower and 'wales' not in heading_lower:
            return ['England']
        elif 'england and wales' in heading_lower:
            return ['England', 'Wales']
        elif 'scotland' in heading_lower:
            return ['Scotland']
        elif 'northern ireland' in heading_lower:
            return ['Northern Ireland']
        
        return None
    
    def assign_territory_from_content(self, content: str) -> Tuple[List[str], str]:
        """
        Assign territory based on content analysis.
        Returns (territories, reasoning)
        """
        territorial_counts = self.analyze_territorial_content(content)
        
        # Filter out zero counts
        active_territories = {k: v for k, v in territorial_counts.items() if v > 0}
        
        if not active_territories:
            return [], "No explicit territorial references found - needs LLM analysis"
        
        # If only one territory mentioned
        if len(active_territories) == 1:
            territory = list(active_territories.keys())[0]
            if territory in ['England and Wales', 'Great Britain', 'United Kingdom']:
                return self._expand_territory_phrase(territory), f"Single territorial phrase found: {territory}"
            else:
                return [territory], f"Single territory mentioned: {territory}"
        
        # If multiple territories mentioned
        if len(active_territories) > 1:
            # Check for specific combinations
            if 'England and Wales' in active_territories:
                return ['England', 'Wales'], "England and Wales phrase found"
            
            # Multiple individual territories - need LLM assistance
            territories = [k for k, v in active_territories.items() if k not in ['England and Wales', 'Great Britain', 'United Kingdom']]
            if len(territories) > 1:
                return territories, f"Multiple territories found: {territories} - LLM assistance needed"
        
        return [], "Insufficient territorial context - needs LLM analysis"
    
    def _expand_territory_phrase(self, phrase: str) -> List[str]:
        """
        Expand territorial phrases to individual territories.
        """
        expansions = {
            'England and Wales': ['England', 'Wales'],
            'Great Britain': ['England', 'Wales', 'Scotland'],
            'United Kingdom': ['England', 'Wales', 'Scotland', 'Northern Ireland']
        }
        return expansions.get(phrase, [phrase])
    
    def assign_territory_to_section(self, section_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assign territory to a section using the smart logic with comprehensive context.
        """
        section_id = section_data.get('id', '')
        content = section_data.get('content', '')
        title = section_data.get('title', '')
        
        # Get comprehensive context
        context = self.get_comprehensive_context(section_id)
        
        # Step 1: Check current chapter heading for explicit territorial mentions
        chapter_territories = self.assign_territory_from_chapter_heading(context.get("current_chapter_title", ""))
        
        if chapter_territories:
            return {
                "id": section_id,
                "territories": chapter_territories,
                "source": "chapter_heading",
                "reasoning_type": "explicit_territorial_mention",
                "reasoning": f"Explicit territorial mention in current chapter heading: {context.get('current_chapter_title', '')}",
                "comprehensive_context": context,
                "content_preview": content[:200] + "..." if len(content) > 200 else content
            }
        
        # Step 2: Check previous chapters for explicit territorial mentions
        #determine if the chapter heading is saying that it is continuing from the previous chapter
        # given this type of heading "Continuing Chapter 1" or "Continuing Chapter 2" or "Continuing Chapter 3" etc.Procedure for Inspections under Chapter 1 extract the number and from the context extract the chapter title
        if re.search(r'Chapter (\d+)', context.get("current_chapter_title", "")):
            previous_chapter_number = re.search(r'Chapter (\d+)', context.get("current_chapter_title", "")).group(1)
            print(f"Previous chapter number: {previous_chapter_number}")
            for chapter in context.get("all_chapters_in_part", []):
                print(f"Chapter number: {chapter.get('number')}")
                if chapter.get("number") == int(previous_chapter_number):
                    previous_chapter_title = chapter.get("title", "")
                    print(f"Previous chapter title: {previous_chapter_title}")
               
            if previous_chapter_title:
                previous_chapter_territories = self.assign_territory_from_chapter_heading(previous_chapter_title)
                if previous_chapter_territories:
                    return {
                    "id": section_id,
                    "territories": previous_chapter_territories,
                    "reasoning_type": "explicit_territorial_mention_in_previous_chapter_heading",
                    "source": "previous_chapter_heading",
                    "reasoning": f"Explicit territorial mention in previous chapter heading: {context.get('previous_chapters', [])[-1].get('title', '')}",
                    "comprehensive_context": context,
                    "content_preview": content[:200] + "..." if len(content) > 200 else content
                }
        
        # Step 3: Analyze content for territorial mentions
        #content_territories, reasoning = self.assign_territory_from_content(content)
        
        # If no territories found or multiple territories found, use LLM with comprehensive context
        # if not content_territories or "LLM assistance needed" in reasoning:
        llm_territories,reasoning = self._query_llm_for_territories(section_id, title, content, context)
        return {
            "id": section_id,
            "territories": llm_territories,
            "source": "llm_analysis",
            "reasoning": f"LLM analysis: {reasoning}",
            "comprehensive_context": context,
            "content_preview": content[:200] + "..." if len(content) > 200 else content
        }
        
        # return {
        #     "id": section_id,
        #     "territories": content_territories,
        #     "source": "content_analysis",
        #     "reasoning": reasoning,
        #     "comprehensive_context": context,
        #     "content_preview": content[:200] + "..." if len(content) > 200 else content
        # }
    
    def parse_llm_response(self, llm_response: str) -> tuple[list[str], str]:
        """
        Parse LLM response to extract territories, handling <think> tags, code blocks, and JSON.
        """
        territories = []
        
        # Step 1: Remove <think> tags and their content
        cleaned_response = re.sub(r'<think>.*?</think>', '', llm_response, flags=re.DOTALL)
        
        # Step 2: Replace markdown code blocks (```json and ```jsob)
        cleaned_response = re.sub(r'```(?:json|jsob)\s*', '', cleaned_response)
        cleaned_response = re.sub(r'```\s*$', '', cleaned_response, flags=re.MULTILINE)
        
        # Step 3: Extract JSON using regex to get content between { }
        json_match = re.search(r'\{[^{}]*\}', cleaned_response, re.DOTALL)
        
        if json_match:
            json_text = json_match.group(0)
            try:
                parsed = json.loads(json_text)
                territories = parsed.get('territories', [])
                reasoning = parsed.get('reasoning', '')
                
                # Ensure it's a list
                if isinstance(territories, str):
                    territories = [territories]
                if isinstance(reasoning, str):
                    reasoning = [reasoning]
                
                print(f"Parsed JSON territories: {territories}")
                return territories, reasoning
                
            except (json.JSONDecodeError, ValueError) as e:
                print(f"JSON parsing failed: {e}, falling back to regex")
        
                # Fallback: Use regex to extract territories from cleaned text
                territory_patterns = {
                    'England': r'\b(?:England|English)\b',
                    'Wales': r'\b(?:Wales|Welsh)\b',
                    'Scotland': r'\b(?:Scotland|Scottish)\b',
                    'Northern Ireland': r'\b(?:Northern Ireland|Northern Irish)\b'
                }
        
                cleaned_response_lower = cleaned_response.lower()
                
                # Check for combined phrases first
                if re.search(r'\b(?:england and wales|england & wales)\b', cleaned_response_lower):
                    territories = ['England', 'Wales']
                elif re.search(r'\b(?:great britain|gb)\b', cleaned_response_lower):
                    territories = ['England', 'Wales', 'Scotland']
                elif re.search(r'\b(?:united kingdom|uk)\b', cleaned_response_lower):
                    territories = ['England', 'Wales', 'Scotland', 'Northern Ireland']
                else:
                    # Check for individual territories
                    for territory, pattern in territory_patterns.items():
                        if re.search(pattern, cleaned_response, re.IGNORECASE):
                            territories.append(territory)
                reasoning = ""
                if re.search(r'\b(reasoning)\b', cleaned_response, re.IGNORECASE):
                    reasoning = re.search(r'\b(reasoning)\b', cleaned_response, re.IGNORECASE).group(1)
                # Remove duplicates while preserving order
                territories = list(dict.fromkeys(territories))
                
                print(f"Regex extracted territories: {territories}")
                return territories, reasoning
        
        # If no JSON found and no regex matches, return empty
        return [], "No territories found in response"
        
    def _query_llm_for_territories(self, section_id: str, title: str, content: str, context: Dict[str, Any]) -> List[str]:
        """
        Query LLM for territorial analysis of complex cases.
        """
        prompt = f"""
Analyze the following UK legislation section and determine its territorial extent (England, Wales, Scotland, Northern Ireland).

IMPORTANT CONTEXT ABOUT CHAPTER HIERARCHY:
- Chapter titles provide crucial territorial context
- If a chapter title mentions a specific territory (e.g., "Wales"), then ALL sections in that chapter apply to that territory
- If a chapter title says "continuing Chapter X" and Chapter X mentions a territory, then the continuing chapter also applies to that territory
- Look for explicit territorial mentions in chapter titles first, then analyze section content

EXAMPLE:
- Chapter 1: "Inspection of schools in England" → All sections in Chapter 1 apply to England
- Chapter 2: "Continuing Chapter 1" → All sections in Chapter 2 also apply to England (inherits from Chapter 1)
- Section 15 in Chapter 2 → Applies to England (inherited from chapter hierarchy)

CURRENT SECTION TO ANALYZE:
Section ID: {section_id}
Section Title: {title}

COMPREHENSIVE CONTEXT:
Part Title: {context.get('part_title', 'Unknown')}
Current Chapter Number: {context.get('current_chapter_number', 'Unknown')}
Current Chapter Title: {context.get('current_chapter_title', 'Unknown')}

Previous Chapters in This Part:
{chr(10).join([f"- Chapter {ch['number']}: {ch['title']}" for ch in context.get('previous_chapters', [])]) if context.get('previous_chapters') else 'None (This is the first chapter in the part)'}

Section Content: {content[:1000]}...

{prompt_without_KG_rules}

alwaysreturn a valid json as below
{{
    "territories": ["England", "Wales","Scotland","Northern Ireland"],
    "reasoning": "Reasoning for the territories"
}}
territories list will have only territories where it belongs to. 
"""

        # Log the prompt to a text file
        self._log_prompt_to_file(section_id, prompt)

        print(prompt)
        try:
            llm_response = self.query_llm(prompt)
            print("===========LLM RESPONSE===========")
            print(llm_response)
            print("===========LLM RESPONSE===========")

            # Use the new parser
            territories, reasoning = self.parse_llm_response(llm_response)
            
            # Default fallback using context if parser returns empty
            if not territories:
                # Check context for territorial clues
                previous_chapters_text = ' '.join([ch['title'] for ch in context.get('previous_chapters', [])]).lower()
                current_chapter_text = context.get('current_chapter_title', '').lower()
                part_text = context.get('part_title', '').lower()
                
                all_context_text = f"{previous_chapters_text} {current_chapter_text} {part_text}"

                if 'wales' in all_context_text and 'england' not in all_context_text:
                    territories = ["Wales"]
                elif 'england' in all_context_text and 'wales' not in all_context_text:
                    territories = ["England"]
                elif 'scotland' in all_context_text:
                    territories = ["Scotland"]
                elif 'northern ireland' in all_context_text:
                    territories = ["Northern Ireland"]
                else:
                    territories = ["England", "Wales"]  # Conservative default
                reasoning = "Ftom content analysis"
            return territories, reasoning
        except Exception as e:
            print(f"Error in _query_llm_for_territories: {e}")
            return ["England", "Wales"], "Error in _query_llm_for_territories"
    
    def process_all_sections(self) -> Dict[str, Any]:
        """
        Process all sections from the hierarchical JSON.
        """
        results = {
            "sections": [],
            "statistics": {
                "total_sections": 0,
                "chapter_heading_assigned": 0,
                "content_analysis_assigned": 0,
                "llm_assistance_needed": 0
            },
            "llm_cases": []
        }
        
        # Process all sections from hierarchical JSON
        for part in self.hierarchical_data.get('parts', []):
            for chapter in part.get('chapters', []):
                for section in chapter.get('sections', []):
                    if section.get('id') and section.get('id').strip():
                        # Assign territory
                        assignment = self.assign_territory_to_section(section)
                        results["sections"].append(assignment)
                        results["statistics"]["total_sections"] += 1
                        
                        # Update statistics
                        if assignment["source"] == "chapter_heading":
                            results["statistics"]["chapter_heading_assigned"] += 1
                        elif assignment["source"] == "content_analysis":
                            results["statistics"]["content_analysis_assigned"] += 1
                        elif assignment["source"] == "llm_analysis":
                            results["statistics"]["llm_assistance_needed"] += 1
                            results["llm_cases"].append(assignment)
        
        return results
    
    
    def generate_report(self, output_path: str):
        """
        Generate territorial assignment report.
        """
        # Process all sections
        results = self.process_all_sections()
        
        # Create report
        report = {
            "territorial_assignments": results,
            "summary": {
                "total_sections_processed": results["statistics"]["total_sections"],
                "chapter_heading_assigned": results["statistics"]["chapter_heading_assigned"],
                "content_analysis_assigned": results["statistics"]["content_analysis_assigned"],
                "llm_cases_needed": results["statistics"]["llm_assistance_needed"]
            }
        }
        
        # Save report
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"Generated territorial assignment report: {output_path}")
        print(f"Total sections processed: {results['statistics']['total_sections']}")
        print(f"Chapter heading assigned: {results['statistics']['chapter_heading_assigned']}")
        print(f"Content analysis assigned: {results['statistics']['content_analysis_assigned']}")
        print(f"LLM cases needed: {results['statistics']['llm_assistance_needed']}")
        
        return report

def main():
    """
    Example usage of the SmartTerritorialAssigner.
    """
    assigner = SmartTerritorialAssigner(
        hierarchical_json_path="territorial_llm_input_hierarchical.json"
    )
    
    # Generate report
    report = assigner.generate_report("territorial_assignments.json")
    
    print("\nTerritorial Assignment completed!")
    print("Report saved to: territorial_assignments.json")

if __name__ == "__main__":
    main()
