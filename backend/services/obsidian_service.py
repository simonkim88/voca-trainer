import logging
import os
import datetime
import re
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)

class ObsidianService:
    def create_word_note(self, word_data: Dict, vocab_dir: str, daily_note_dir: str) -> Dict:
        """
        Creates a markdown note for a word in the specified vocabulary directory
        and links it to today's daily note.
        """
        try:
            # 1. Validate directories
            if not os.path.exists(vocab_dir):
                os.makedirs(vocab_dir, exist_ok=True)
            
            # 2. Sanitize filename
            safe_word = re.sub(r'[\\/*?:"<>|]', "", word_data['word'])
            filename = f"{safe_word}.md"
            filepath = os.path.join(vocab_dir, filename)
            
            # 3. Prepare Content
            # Date format: 2026-01-26(Mon)
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            day_name = datetime.date.today().strftime("%a")
            daily_note_name = f"{today_str}({day_name})"
            
            content = self._generate_markdown_content(word_data, daily_note_name)
            
            # 4. Write Word Note
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
                
            # 5. Link to Daily Note
            daily_link_result = self._link_to_daily_note(daily_note_dir, daily_note_name, safe_word)
            
            return {
                "success": True,
                "filepath": filepath,
                "daily_link": daily_link_result
            }
            
        except Exception as e:
            logger.error("Obsidian Export Error: %s", e)
            raise e

    def _generate_markdown_content(self, word: Dict, daily_note_name: str) -> str:
        """Generates the markdown content for the word note."""
        
        tags = ["#vocabulary"]
        if word.get('cefr_level'):
            tags.append(f"#level/{word['cefr_level'].lower()}")
        
        md = f"""---
created: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
tags:
{''.join([f"  - {t[1:]}\n" for t in tags])}---

# {word['word']}

**Meaning**: {word.get('korean_meaning', '')}
**POS (품사)**: {word.get('pos', '')}
**Pronunciation**: {word.get('pronunciation', '')}

## Examples
"""
        examples = word.get('examples', [])
        # Handle examples if they are stored as JSON or list
        if isinstance(examples, str):
            # If it's a JSON string, might need parsing, but assuming list for now or string
             md += f"{examples}\n"
        elif isinstance(examples, list):
             for ex in examples:
                 # Assuming example structure might be dict or string
                 if isinstance(ex, dict):
                     md += f"- {ex.get('sentence', '')}\n  - {ex.get('translation', '')}\n"
                 else:
                     md += f"- {ex}\n"

        md += f"""
## Notes
- Source: {word.get('source_document', 'Manual')}
- Level: {word.get('cefr_level', 'Unknown')}

## Links
- [[{daily_note_name}]]
"""
        return md

    def _link_to_daily_note(self, daily_dir: str, daily_note_name: str, word: str) -> str:
        """Appends a link to the word in today's daily note."""
        if not daily_dir or not os.path.exists(daily_dir):
            return "Daily note directory not found"
            
        daily_filepath = os.path.join(daily_dir, f"{daily_note_name}.md")
        
        link_text = f"\n- [[{word}]] #vocabulary"
        
        if os.path.exists(daily_filepath):
            # Append if exists
            with open(daily_filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Avoid duplicates
            if f"[[{word}]]" in content:
                return "Already linked in Daily Note"
                
            with open(daily_filepath, 'a', encoding='utf-8') as f:
                f.write(link_text)
            return "Linked to existing Daily Note"
        else:
            # Create if doesn't exist
            with open(daily_filepath, 'w', encoding='utf-8') as f:
                f.write(f"# {daily_note_name}\n\n## Vocabulary{link_text}")
            return "Created new Daily Note and linked"
