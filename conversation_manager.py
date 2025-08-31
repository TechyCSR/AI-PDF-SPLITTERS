#!/usr/bin/env python3
"""
Conversation Manager for AI PDF Splitter
Manages conversation history, custom instructions, and retry functionality
"""

import json
import time
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path

class ConversationManager:
    """Manages conversation history and custom instructions for AI processing"""
    
    def __init__(self):
        self.conversation_history = []
        self.current_session = None
        self.custom_instructions = ""
        self.last_pdf_path = None
        
    def start_new_session(self, pdf_path: str, custom_instructions: str = ""):
        """Start a new conversation session for a PDF"""
        self.current_session = {
            "pdf_path": pdf_path,
            "pdf_name": Path(pdf_path).name,
            "session_id": f"session_{int(time.time())}",
            "started_at": datetime.now().isoformat(),
            "custom_instructions": custom_instructions,
            "attempts": [],
            "final_result": None
        }
        
        self.custom_instructions = custom_instructions
        self.last_pdf_path = pdf_path
        
        print(f"🆕 Started new conversation session for: {Path(pdf_path).name}")
        if custom_instructions:
            print(f"📝 Custom instructions provided: {len(custom_instructions)} characters")
    
    def add_attempt(self, instructions: str, ai_response: Dict, success: bool, error_message: str = None):
        """Add an attempt to the current session"""
        if not self.current_session:
            raise Exception("No active session. Call start_new_session() first.")
        
        attempt = {
            "attempt_number": len(self.current_session["attempts"]) + 1,
            "timestamp": datetime.now().isoformat(),
            "user_instructions": instructions,
            "ai_response": ai_response,
            "success": success,
            "error_message": error_message
        }
        
        self.current_session["attempts"].append(attempt)
        
        print(f"📝 Added attempt #{attempt['attempt_number']} to conversation history")
        
        if success:
            self.current_session["final_result"] = ai_response
    
    def get_conversation_context(self) -> str:
        """Generate conversation context for AI to understand previous attempts"""
        if not self.current_session or not self.current_session["attempts"]:
            return ""
        
        context_parts = []
        
        # Add PDF context
        context_parts.append(f"PDF FILE: {self.current_session['pdf_name']}")
        
        # Add initial instructions
        if self.current_session["custom_instructions"]:
            context_parts.append(f"INITIAL USER INSTRUCTIONS: {self.current_session['custom_instructions']}")
        
        # Add previous attempts
        context_parts.append("PREVIOUS ATTEMPTS:")
        
        for attempt in self.current_session["attempts"]:
            context_parts.append(f"\n--- ATTEMPT {attempt['attempt_number']} ---")
            context_parts.append(f"User Instructions: {attempt['user_instructions']}")
            
            if attempt["success"]:
                # Show summary of successful response
                ai_response = attempt["ai_response"]
                sections_count = len(ai_response.get("sections", []))
                context_parts.append(f"AI Response: Successfully identified {sections_count} sections")
                
                # Show first few sections as examples
                sections = ai_response.get("sections", [])[:3]
                for section in sections:
                    context_parts.append(f"  - {section.get('title', 'Unknown')} (pages {section.get('page_range', 'Unknown')})")
            else:
                context_parts.append(f"AI Response: FAILED - {attempt.get('error_message', 'Unknown error')}")
        
        context_parts.append("\n--- CURRENT RETRY ---")
        context_parts.append("Based on the above conversation history, please provide an improved analysis.")
        context_parts.append("Focus on addressing any issues from previous attempts.")
        
        return "\n".join(context_parts)
    
    def get_enhanced_prompt(self, base_prompt: str, current_instructions: str) -> str:
        """Create enhanced prompt with conversation history and custom instructions"""
        
        # Start with conversation context
        conversation_context = self.get_conversation_context()
        
        enhanced_prompt = f"""
{base_prompt}

CONVERSATION HISTORY AND CONTEXT:
{conversation_context if conversation_context else "This is the first attempt for this PDF."}

CURRENT USER INSTRUCTIONS:
{current_instructions if current_instructions else "No specific instructions provided."}

ENHANCED REQUIREMENTS FOR THIS ATTEMPT:
1. Read the PDF content carefully
2. Pay special attention to the user's custom instructions above
3. If this is a retry, learn from previous attempts and improve the analysis
4. Extract FULL chapter names and titles as specified by the user
5. Be more precise with page ranges based on user feedback
6. Return valid JSON in the exact format specified

IMPORTANT: If the user has provided specific instructions about:
- Page numbering conventions
- Chapter naming patterns  
- Section types to look for
- Specific content to include/exclude

Please follow those instructions precisely in your analysis.
"""
        
        return enhanced_prompt
    
    def save_session(self, output_dir: str):
        """Save the current session to a file"""
        if not self.current_session:
            return
        
        session_file = Path(output_dir) / f"conversation_session_{self.current_session['session_id']}.json"
        
        try:
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(self.current_session, f, indent=2, ensure_ascii=False, default=str)
            
            print(f"💾 Conversation session saved to: {session_file}")
            
        except Exception as e:
            print(f"❌ Error saving session: {e}")
    
    def load_session(self, session_file: str) -> bool:
        """Load a previous conversation session"""
        try:
            with open(session_file, 'r', encoding='utf-8') as f:
                self.current_session = json.load(f)
            
            self.custom_instructions = self.current_session.get("custom_instructions", "")
            self.last_pdf_path = self.current_session.get("pdf_path", "")
            
            print(f"📂 Loaded conversation session: {self.current_session['session_id']}")
            return True
            
        except Exception as e:
            print(f"❌ Error loading session: {e}")
            return False
    
    def get_instruction_templates(self) -> Dict[str, str]:
        """Get common instruction templates for users"""
        return {
            "Book with Chapters": """
Please identify:
- All chapters with their exact titles (not just "Chapter 1")
- Front matter (preface, introduction, table of contents)
- Back matter (appendix, index, bibliography)
- Use format: "Chapter X: Actual Title" for chapter names
""",
            
            "Academic Paper": """
Please identify:
- Abstract and introduction
- Main sections and subsections
- Figures and tables sections
- References and appendices
- Use academic section numbering (1.1, 1.2, etc.)
""",
            
            "Technical Manual": """
Please identify:
- Installation/setup sections
- Feature descriptions
- Troubleshooting sections
- API reference sections
- Use descriptive titles from actual headings
""",
            
            "Report with Custom Pages": """
Please identify sections starting from specific pages:
- Executive summary (pages 1-3)
- Main content (pages 4-50)
- Data analysis (pages 51-80)
- Conclusions (pages 81-end)
Adjust page numbers as they appear in the document.
""",
            
            "Custom Instructions": """
Add your specific requirements here:
- Specific page ranges to focus on
- Chapter naming conventions to follow
- Sections to include or exclude
- Any special formatting requirements
"""
        }
    
    def get_retry_suggestions(self, last_error: str = None) -> List[str]:
        """Get suggestions for retry instructions based on last error"""
        suggestions = []
        
        if last_error:
            error_lower = last_error.lower()
            
            if "page" in error_lower:
                suggestions.append("Try specifying exact page ranges where sections begin")
                suggestions.append("Check if the PDF uses different page numbering (Roman numerals, etc.)")
            
            if "chapter" in error_lower or "section" in error_lower:
                suggestions.append("Provide examples of how chapter titles appear in your PDF")
                suggestions.append("Specify if chapters use numbers, names, or both")
            
            if "json" in error_lower or "format" in error_lower:
                suggestions.append("Ask AI to be more careful with JSON formatting")
                suggestions.append("Request simpler section titles without special characters")
        
        # General suggestions
        suggestions.extend([
            "Be more specific about what constitutes a 'section' in your document",
            "Provide examples of section titles from your PDF",
            "Specify the document type (book, manual, report, etc.)",
            "Mention any unique formatting or structure in your PDF"
        ])
        
        return suggestions[:5]  # Return top 5 suggestions

class InstructionTemplateManager:
    """Manages instruction templates and examples"""
    
    @staticmethod
    def get_common_patterns():
        """Get common PDF structure patterns"""
        return {
            "academic": {
                "name": "Academic Paper",
                "description": "Research papers, theses, journals",
                "template": "Focus on: Abstract, Introduction, Methodology, Results, Discussion, Conclusion, References"
            },
            "book": {
                "name": "Book/Novel", 
                "description": "Books, novels, textbooks",
                "template": "Focus on: Front matter, Chapters with full titles, Parts/Sections, Back matter"
            },
            "manual": {
                "name": "Technical Manual",
                "description": "User guides, API docs, manuals",
                "template": "Focus on: Setup/Installation, Features, Configuration, Troubleshooting, Reference"
            },
            "report": {
                "name": "Business Report",
                "description": "Business reports, white papers",
                "template": "Focus on: Executive Summary, Analysis sections, Data sections, Recommendations, Appendices"
            }
        }
    
    @staticmethod
    def get_instruction_examples():
        """Get example instructions for different scenarios"""
        return {
            "specific_pages": "Please focus on pages 10-50 only. The document has front matter before page 10 that should be grouped separately.",
            
            "chapter_format": "Chapters follow the format 'Chapter X: Title Name' where X is the number and Title Name is the actual chapter title. Please extract both parts.",
            
            "multi_part": "This is a multi-part document. Look for 'Part I', 'Part II', etc. Each part contains multiple chapters.",
            
            "custom_naming": "Use the format 'Document_Name_Section_Title' for all section names. Avoid spaces and use underscores.",
            
            "exclude_pages": "Please exclude the first 5 pages (cover/title pages) and last 10 pages (advertisements) from analysis."
        }
