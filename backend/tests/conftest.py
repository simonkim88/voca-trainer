"""Shared test fixtures for Vocabulary Trainer backend tests."""

import sys
import os
import pytest

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base
from models import Word


@pytest.fixture
def db():
    """In-memory SQLite database session for testing."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def sample_words(db):
    """Pre-populated database with sample words across languages."""
    words_data = [
        Word(word="ubiquitous", pos="adjective", cefr_level="C1", korean_meaning="어디에나 있는",
             language="en", source_document="test.pdf", mastery_level=0, ease_factor=250, interval=0, review_count=0),
        Word(word="paradigm", pos="noun", cefr_level="C1", korean_meaning="패러다임",
             language="en", source_document="test.pdf", mastery_level=2, ease_factor=260, interval=6, review_count=3),
        Word(word="good", pos="adjective", cefr_level="A1", korean_meaning="좋은",
             language="en", source_document="test2.pdf", mastery_level=5, ease_factor=300, interval=30, review_count=15),
        Word(word="哲学", pos="noun", cefr_level="C1", korean_meaning="철학",
             language="zh", source_document="test_zh.pdf", mastery_level=1, ease_factor=250, interval=1, review_count=1),
        Word(word="勉強", pos="noun", cefr_level="N4", korean_meaning="공부",
             language="ja", source_document="test_ja.pdf", mastery_level=0, ease_factor=250, interval=0, review_count=0),
    ]
    for w in words_data:
        db.add(w)
    db.commit()
    return words_data
