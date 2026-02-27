"""
PDF and EPUB parser service.
Extracts text content from documents for vocabulary analysis.
"""

import logging
import os
from typing import List, Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class PDFParser:
    """
    Handles parsing of PDF and EPUB files.
    Extracts text content with sentence-level granularity.
    """
    
    def __init__(self):
        self.supported_formats = ['.pdf', '.epub', '.txt']
    
    def parse_file(self, file_path: str) -> Dict:
        """
        Parse a document file and extract text content.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Dictionary with extracted content and metadata
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        extension = path.suffix.lower()
        
        if extension == '.pdf':
            return self._parse_pdf(file_path)
        elif extension == '.epub':
            return self._parse_epub(file_path)
        elif extension == '.txt':
            return self._parse_txt(file_path)
        else:
            raise ValueError(f"Unsupported file format: {extension}")
    
    def _parse_pdf(self, file_path: str) -> Dict:
        """Parse PDF file using PyMuPDF."""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError("PyMuPDF is required. Install with: pip install pymupdf")

        try:
            doc = fitz.open(file_path)
        except Exception as e:
            raise ValueError(f"Failed to open PDF file: {str(e)}")

        text_content = []
        failed_pages = 0

        try:
            metadata = {
                "filename": os.path.basename(file_path),
                "file_type": "pdf",
                "page_count": len(doc),
                "author": doc.metadata.get("author", "") if doc.metadata else "",
                "title": doc.metadata.get("title", "") if doc.metadata else "",
            }

            for page_num, page in enumerate(doc):
                try:
                    page_text = page.get_text()
                    if page_text.strip():
                        text_content.append({
                            "page": page_num + 1,
                            "text": page_text
                        })
                except Exception as e:
                    failed_pages += 1
                    logger.warning(f"Warning: Failed to extract text from page {page_num + 1}: {e}")
                    continue

        finally:
            doc.close()

        if failed_pages > 0:
            logger.warning(f"Warning: Failed to process {failed_pages} pages in PDF")

        if not text_content:
            raise ValueError("No text content could be extracted from PDF file")

        # Combine all text and split into sentences
        full_text = "\n".join([p["text"] for p in text_content])
        sentences = self._split_into_sentences(full_text)

        return {
            "metadata": metadata,
            "text": full_text,
            "sentences": sentences,
            "pages": text_content
        }
    
    def _parse_epub(self, file_path: str) -> Dict:
        """Parse EPUB file using ebooklib."""
        try:
            import ebooklib
            from ebooklib import epub
            from html.parser import HTMLParser
        except ImportError:
            raise ImportError("ebooklib is required. Install with: pip install ebooklib")

        class HTMLTextExtractor(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []

            def handle_data(self, data):
                self.text.append(data)

            def get_text(self):
                return ' '.join(self.text)

        # Read EPUB file with error handling
        try:
            book = epub.read_epub(file_path)
        except Exception as e:
            raise ValueError(f"Failed to read EPUB file: {str(e)}")

        # Extract metadata safely
        try:
            title_meta = book.get_metadata('DC', 'title')
            title = title_meta[0][0] if title_meta and len(title_meta) > 0 else ""
        except (IndexError, KeyError, AttributeError) as e:
            logger.warning(f"Warning: Failed to extract title: {e}")
            title = ""

        try:
            author_meta = book.get_metadata('DC', 'creator')
            author = author_meta[0][0] if author_meta and len(author_meta) > 0 else ""
        except (IndexError, KeyError, AttributeError) as e:
            logger.warning(f"Warning: Failed to extract author: {e}")
            author = ""

        metadata = {
            "filename": os.path.basename(file_path),
            "file_type": "epub",
            "title": title,
            "author": author,
        }

        text_content = []
        failed_items = 0

        # Extract text from each document item
        for item in book.get_items():
            try:
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    parser = HTMLTextExtractor()
                    content_bytes = item.get_content()

                    # Try to decode with UTF-8, fallback to other encodings
                    try:
                        content_str = content_bytes.decode('utf-8')
                    except UnicodeDecodeError:
                        try:
                            content_str = content_bytes.decode('latin-1')
                        except UnicodeDecodeError:
                            content_str = content_bytes.decode('utf-8', errors='ignore')
                            logger.warning(f"Warning: Had to ignore decoding errors for item")

                    parser.feed(content_str)
                    text = parser.get_text()
                    if text.strip():
                        text_content.append(text)
            except Exception as e:
                failed_items += 1
                logger.warning(f"Warning: Failed to extract text from one item: {e}")
                continue

        if failed_items > 0:
            logger.warning(f"Warning: Failed to process {failed_items} items in EPUB")

        logger.warning(f"DEBUG: EPUB extracted text segments: {len(text_content)}")
        if len(text_content) > 0:
            logger.warning(f"DEBUG: First segment sample: {text_content[0][:100]}")

        if not text_content:
            raise ValueError("No text content could be extracted from EPUB file")

        full_text = "\n".join(text_content)
        sentences = self._split_into_sentences(full_text)

        return {
            "metadata": metadata,
            "text": full_text,
            "sentences": sentences
        }
    
    def _parse_txt(self, file_path: str) -> Dict:
        """Parse plain text file with automatic encoding detection."""
        text = None
        
        # Try different encodings
        encodings = ['utf-8', 'utf-16', 'utf-16-le', 'utf-16-be', 'latin-1', 'cp1252']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    text = f.read()
                # Check if text looks valid (no null bytes or garbage)
                if text and '\x00' not in text:
                    break
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        if text is None:
            # Fallback: read as binary and decode
            with open(file_path, 'rb') as f:
                raw = f.read()
            text = raw.decode('utf-8', errors='ignore')
        
        # Clean up any remaining null bytes or control characters
        text = text.replace('\x00', '').strip()
        
        sentences = self._split_into_sentences(text)
        
        return {
            "metadata": {
                "filename": os.path.basename(file_path),
                "file_type": "txt",
                "author": "",
                "title": os.path.basename(file_path).replace('.txt', ''),
            },
            "text": text,
            "sentences": sentences
        }
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences.
        Uses basic punctuation-based splitting with some cleanup.
        """
        import re
        
        # Clean up text
        text = re.sub(r'\s+', ' ', text)  # Normalize whitespace
        text = text.strip()
        
        # Split on sentence-ending punctuation
        # Enhanced for Japanese support
        # English: . ! ? followed by space and capital letter (roughly)
        # Japanese: 。 ！ ？ (no space needed)
        
        # 1. Replace Japanese punctuation with a marker to make splitting easier
        text = text.replace('。', '。<STOP>')
        text = text.replace('！', '！<STOP>')
        text = text.replace('？', '？<STOP>')
        
        # 2. Use regex for English splitting
        sentence_pattern = r'(?<=[.!?])\s+(?=[A-Z])'
        english_splits = re.split(sentence_pattern, text)
        
        final_sentences = []
        for segment in english_splits:
            # 3. Split by the Japanese marker
            jp_splits = segment.split('<STOP>')
            for s in jp_splits:
                cleaned = s.strip()
                if len(cleaned) > 1: # Allow shorter sentences for Japanese
                    final_sentences.append(cleaned)
        
        return final_sentences
    
    def extract_text_from_bytes(self, file_bytes: bytes, filename: str) -> Dict:
        """
        Extract text from file bytes (for uploaded files).

        Args:
            file_bytes: The file content as bytes
            filename: Original filename for extension detection

        Returns:
            Dictionary with extracted content and metadata
        """
        import tempfile

        if not file_bytes:
            raise ValueError("File content is empty")

        extension = Path(filename).suffix.lower()

        if extension not in self.supported_formats:
            raise ValueError(f"Unsupported file format: {extension}. Supported formats: {', '.join(self.supported_formats)}")

        # Write to temporary file
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name

            logger.warning(f"DEBUG: Processing {extension} file: {filename} ({len(file_bytes)} bytes)")
            result = self.parse_file(tmp_path)

        except Exception as e:
            error_msg = f"Failed to parse {extension} file '{filename}': {str(e)}"
            logger.warning(f"ERROR: {error_msg}")
            raise ValueError(error_msg)

        finally:
            # Clean up temporary file
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception as e:
                    logger.warning(f"Warning: Failed to delete temporary file {tmp_path}: {e}")

        return result
