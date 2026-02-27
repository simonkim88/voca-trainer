import fitz
import re
import json
import os

def extract_and_save_n1():
    pdf_path = r"d:\Programing\Vocabulary Trainer\JLPT-N1-Vocabulary-1-1.pdf"
    json_path = r"d:\Programing\Vocabulary Trainer\backend\data\n1_vocab.json"
    
    words_set = set()
    
    try:
        doc = fitz.open(pdf_path)
        print(f"Processing {len(doc)} pages...")
        
        for page in doc:
            text = page.get_text()
            lines = text.split('\n')
            
            for line in lines:
                line = line.strip()
                if not line or not line[0].isdigit(): continue
                
                # Check for "Number." pattern
                if not re.match(r'^\d+\.', line):
                    continue

                # Pattern 1: Split by " - " (Common separator for meaning)
                # Example: "16. 赤字, あかじ - deficit"
                # Example: "1. Word - Meaning"
                
                parts = line.split(' - ', 1)
                head_part = parts[0]
                
                # Remove number "16. "
                head_part = re.sub(r'^\d+\.\s*', '', head_part)
                
                # Split by comma (Separator for Kanji, Reading)
                # "赤字, あかじ" -> ["赤字", "あかじ"]
                # "あくどい" -> ["あくどい"]
                
                word_parts = head_part.split(',')
                word = word_parts[0].strip()
                
                # Clean up junk
                # Sometimes word captures " - ..." if split failed?
                word = word.split(' - ')[0].strip()
                
                if word:
                    words_set.add(word)
        
        words_list = sorted(list(words_set))
        print(f"Extracted {len(words_list)} unique words.")
        
        # Save to JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(words_list, f, ensure_ascii=False, indent=2)
            
        print(f"Saved to {json_path}")
        
        # Preview
        print("First 10 words:", words_list[:10])
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    extract_and_save_n1()
