"""Shared dependencies and singleton services for API routers."""

import os

try:
    from .database import get_db
    from .services import (
        GeminiService,
        ObsidianService,
        PDFParser,
        SRSScheduler,
        TTSService,
        UploadService,
        WordExtractor,
    )
except ImportError:
    from database import get_db
    from services import (
        GeminiService,
        ObsidianService,
        PDFParser,
        SRSScheduler,
        TTSService,
        UploadService,
        WordExtractor,
    )

pdf_parser = PDFParser()
word_extractor = WordExtractor()
gemini_service = GeminiService()
srs_scheduler = SRSScheduler()
upload_service = UploadService()
obsidian_service = ObsidianService()
tts_service = TTSService(output_dir=os.path.join(os.path.dirname(__file__), '..', 'frontend', 'audio'))

__all__ = [
    'get_db',
    'pdf_parser',
    'word_extractor',
    'gemini_service',
    'srs_scheduler',
    'upload_service',
    'obsidian_service',
    'tts_service',
]
