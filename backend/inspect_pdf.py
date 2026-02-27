import sys
import os
import fitz  # pymupdf

def inspect_pdf():
    pdf_path = r"d:\Programing\Vocabulary Trainer\JLPT-N1-Vocabulary-1-1.pdf"
    
    try:
        doc = fitz.open(pdf_path)
        print(f"Opened PDF: {pdf_path}")
        print(f"Pages: {len(doc)}")
        
        # Search for specific words
        targets = ["mediation", "hesitate"] # English meanings
        found = {t: False for t in targets}
        
        for i, page in enumerate(doc):
            text = page.get_text()
            for t in targets:
                if t in text:
                    print(f"Found '{t}' on page {i+1}")
                    # Print context
                    idx = text.find(t)
                    start = max(0, idx - 20)
                    end = min(len(text), idx + 100)
                    print(f"Context: {text[start:end].replace(chr(10), ' ')}")
                    found[t] = True
                    
        print("Search completed.")

        
    except Exception as e:
        print(f"Error reading PDF: {e}")

if __name__ == "__main__":
    inspect_pdf()
