"""
SQLAlchemy models for the Vocabulary Trainer database.
"""

from sqlalchemy import Column, Integer, Float, String, Text, Date, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime, timedelta

try:
    from .database import Base
except ImportError:
    from database import Base


class Word(Base):
    """단어 정보 테이블"""
    __tablename__ = "words"

    id = Column(Integer, primary_key=True, index=True)
    word = Column(String(100), unique=True, nullable=False, index=True)
    pos = Column(String(50))  # Part of speech
    cefr_level = Column(String(10), index=True)  # A1, A2, B1, B2, C1, C2
    pronunciation = Column(String(100))  # IPA string
    korean_meaning = Column(Text)
    etymology = Column(Text)
    source_document = Column(String(255), index=True)
    author = Column(String(255))
    original_sentence = Column(Text)
    language = Column(String, nullable=True, index=True)
    synonyms_list = Column(JSON)  # List of synonyms with nuances
    example_sentences = Column(JSON)  # List of typical example sentences
    date_added = Column(DateTime, default=func.now())
    mastery_level = Column(Integer, default=0)  # 0-5
    review_count = Column(Integer, default=0)
    next_review_date = Column(Date, default=lambda: datetime.now().date() + timedelta(days=1), index=True)
    
    # SRS parameters (SM-2 algorithm)
    ease_factor = Column(Integer, default=250)  # Stored as integer (2.5 * 100)
    interval = Column(Integer, default=0)
    priority = Column(Integer, default=0)  # 0: Unclassified, 1: High(3 stars), 2: Medium(2 stars), 3: Low(1 star), 4: Very Low, 5: Trash  # Days until next review
    
    # FSRS parameters (used when FSRS mode enabled)
    fsrs_stability = Column(Float, nullable=True)
    fsrs_difficulty = Column(Float, nullable=True)
    fsrs_state = Column(Integer, default=0)  # 0=New, 1=Learning, 2=Review, 3=Relearning
    fsrs_last_review = Column(DateTime, nullable=True)

    # Relationships
    collocations = relationship("Collocation", back_populates="word", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="word", cascade="all, delete-orphan")
    synonyms = relationship("Synonym", back_populates="word", cascade="all, delete-orphan")


class Collocation(Base):
    """콜로케이션 테이블"""
    __tablename__ = "collocations"

    id = Column(Integer, primary_key=True, index=True)
    word_id = Column(Integer, ForeignKey("words.id"), nullable=False)
    collocation = Column(String(255), nullable=False)
    example_sentence = Column(Text)
    
    word = relationship("Word", back_populates="collocations")


class Synonym(Base):
    """유의어 및 뉘앙스 테이블"""
    __tablename__ = "synonyms"

    id = Column(Integer, primary_key=True, index=True)
    word_id = Column(Integer, ForeignKey("words.id"), nullable=False)
    synonym = Column(String(100), nullable=False)
    nuance = Column(Text)
    
    word = relationship("Word", back_populates="synonyms")


class Review(Base):
    """복습 기록 테이블"""
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    word_id = Column(Integer, ForeignKey("words.id"), nullable=False)
    review_date = Column(DateTime, default=func.now())
    result = Column(String(20))  # correct, incorrect, partial
    response_time = Column(Integer)  # milliseconds
    confidence_level = Column(Integer)  # 1-5
    quality = Column(Integer)  # 0-5 for SM-2 algorithm
    notes = Column(Text)
    
    word = relationship("Word", back_populates="reviews")


class DailyBatch(Base):
    """일일 학습 묶음 테이블"""
    __tablename__ = "daily_batches"

    id = Column(Integer, primary_key=True, index=True)
    batch_date = Column(Date, default=func.current_date(), index=True)
    word_ids = Column(JSON)  # Array of 7 word IDs
    story_content = Column(Text)
    completion_status = Column(String(20), default="pending")  # pending, in_progress, completed
    created_at = Column(DateTime, default=func.now())
    completed_at = Column(DateTime, nullable=True)


class Document(Base):
    """업로드된 문서 테이블"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(20))  # pdf, epub, txt
    author = Column(String(255))
    upload_date = Column(DateTime, default=func.now())
    total_words_extracted = Column(Integer, default=0)
    processed = Column(Integer, default=0)  # 0: not processed, 1: processed


class UserProgress(Base):
    """사용자 진행 상황 (게이미피케이션)"""
    __tablename__ = "user_progress"

    id = Column(Integer, primary_key=True)
    total_xp = Column(Integer, default=0)
    level = Column(Integer, default=1)
    current_streak = Column(Integer, default=0)
    longest_streak = Column(Integer, default=0)
    last_study_date = Column(Date, nullable=True)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class Badge(Base):
    """배지 (게이미피케이션)"""
    __tablename__ = "badges"

    id = Column(Integer, primary_key=True)
    badge_type = Column(String(50), unique=True, nullable=False)
    earned_at = Column(DateTime, default=func.now())


class AppSetting(Base):
    """앱 설정 (SRS 알고리즘 등)"""
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(String(500), nullable=True)
