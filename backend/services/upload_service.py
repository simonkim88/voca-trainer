import logging
import os
import csv
import io
import fitz  # pymupdf
from typing import List

logger = logging.getLogger(__name__)

class UploadService:
    def parse_word_list_file(self, file_content: bytes, filename: str) -> List[str]:
        """
        Parse uploaded file (PDF, CSV, TXT) and return a list of words.
        """
        ext = filename.lower().split('.')[-1]
        words = []

        if ext == 'pdf':
            words = self._parse_pdf(file_content)
        elif ext == 'csv':
            words = self._parse_csv(file_content)
        elif ext == 'txt':
            words = self._parse_txt(file_content)
        else:
            raise ValueError(f"Unsupported file extension: {ext}")

        # Basic cleaning
        unique_words = []
        seen = set()
        
        # Helper to process a single word string
        def process_word(raw_w: str):
            w = raw_w.strip()
            if not w: return
            
            # Remove "1. " or "1) " pattern
            import re
            w_clean = re.sub(r'^\d+[\.\)]\s*', '', w).strip()
            
            # If it still contains a dash (meaning separation), take left part?
            # User might input "Word - Meaning".
            # Assume left side is word.
            if ' - ' in w_clean:
                w_clean = w_clean.split(' - ')[0].strip()
            
            if w_clean and w_clean not in seen:
                unique_words.append(w_clean)
                seen.add(w_clean)

        for w in words:
            # If line contains commas, split it!
            # This handles "apple, banana, orange" input style
            if ',' in w:
                parts = w.split(',')
                for p in parts:
                    process_word(p)
            else:
                process_word(w)
        
        return unique_words

    def _parse_pdf(self, content: bytes) -> List[str]:
        words = []
        try:
            with fitz.open(stream=content, filetype="pdf") as doc:
                for page in doc:
                    text = page.get_text()
                    lines = text.split('\n')
                    for line in lines:
                        if line.strip():
                            words.append(line.strip())
        except Exception as e:
            error_msg = f"PDF Parse Error: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        return words

    def _parse_csv(self, content: bytes) -> List[str]:
        words = []
        try:
            # Decode bytes to string
            text = content.decode('utf-8-sig', errors='replace')
            reader = csv.reader(io.StringIO(text))
            for row in reader:
                if row:
                    # Assume first column is the word
                    words.append(row[0])
        except Exception as e:
            error_msg = f"CSV Parse Error: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        return words

    def _parse_txt(self, content: bytes) -> List[str]:
        words = []
        try:
            text = content.decode('utf-8-sig', errors='replace')
            lines = text.split('\n')
            for line in lines:
                if line.strip():
                    words.append(line.strip())
        except Exception as e:
            error_msg = f"TXT Parse Error: {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        return words
