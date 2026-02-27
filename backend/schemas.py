"""Pydantic schemas shared across API routers."""

from datetime import date
from typing import Dict, List, Optional

from pydantic import BaseModel


class SynonymBase(BaseModel):
    synonym: str
    nuance: Optional[str] = None


class WordCreate(BaseModel):
    word: str
    pos: Optional[str] = None
    pronunciation: Optional[str] = None
    cefr_level: Optional[str] = None
    korean_meaning: Optional[str] = None
    source_document: Optional[str] = None
    original_sentence: Optional[str] = None
    interval: int = 0
    priority: int = 0
    synonyms_list: Optional[List[SynonymBase]] = []
    example_sentences: Optional[List[str]] = None


class WordResponse(BaseModel):
    id: int
    word: str
    pos: Optional[str]
    pronunciation: Optional[str]
    cefr_level: Optional[str]
    korean_meaning: Optional[str]
    etymology: Optional[str]
    source_document: Optional[str]
    original_sentence: Optional[str]
    synonyms_list: Optional[List[Dict]] = None
    example_sentences: Optional[List[str]] = None
    mastery_level: int
    priority: int = 0
    review_count: int
    next_review_date: Optional[date]
    language: Optional[str]

    class Config:
        orm_mode = True


class ReviewCreate(BaseModel):
    word_id: int
    quality: int
    response_time: Optional[int] = None
    notes: Optional[str] = None


class StoryRequest(BaseModel):
    word_ids: List[int]
    theme: Optional[str] = "general"


class GroupSuggestionRequest(BaseModel):
    exclude_word_ids: Optional[List[int]] = []
    group_size: int = 7
    num_suggestions: int = 3


class ConfirmGroupRequest(BaseModel):
    word_ids: List[int]
    theme: Optional[str] = None


class ConfirmDocumentUploadRequest(BaseModel):
    filename: str
    file_type: str = "unknown"
    author: str = ""
    words: List[Dict]


class ConfirmUploadRequest(BaseModel):
    words: List[str]
    language: str
    filename: Optional[str] = "manual_selection"


class ObsidianSettings(BaseModel):
    vocab_path: str
    daily_path: str


class TTSRequest(BaseModel):
    text: str
    language: str
