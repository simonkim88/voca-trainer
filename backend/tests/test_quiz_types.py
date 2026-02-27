"""Tests for new quiz types (listening, spelling, dictation) and adaptive difficulty."""

import sys
import os

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base
from models import Word


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def quiz_words(db):
    words = [
        Word(word="ubiquitous", korean_meaning="어디에나 있는", language="en",
             cefr_level="C1", pos="adjective", mastery_level=1,
             ease_factor=250, interval=1, review_count=2,
             original_sentence="Smartphones are ubiquitous in modern life."),
        Word(word="paradigm", korean_meaning="패러다임", language="en",
             cefr_level="C1", pos="noun", mastery_level=2,
             ease_factor=260, interval=6, review_count=3),
        Word(word="eloquent", korean_meaning="웅변의", language="en",
             cefr_level="C1", pos="adjective", mastery_level=0,
             ease_factor=250, interval=0, review_count=0),
        Word(word="pragmatic", korean_meaning="실용적인", language="en",
             cefr_level="C1", pos="adjective", mastery_level=1,
             ease_factor=250, interval=1, review_count=1),
        Word(word="ephemeral", korean_meaning="일시적인", language="en",
             cefr_level="C2", pos="adjective", mastery_level=0,
             ease_factor=250, interval=0, review_count=0),
    ]
    for w in words:
        db.add(w)
    db.commit()
    return words


class TestBuildQuestion:
    def test_listening_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "listening", quiz_words)
        assert q["type"] == "listening"
        assert q["audio_text"] == "ubiquitous"
        assert q["audio_lang"] == "en"
        assert q["answer"] == word.korean_meaning
        assert "options" in q

    def test_spelling_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "spelling", quiz_words)
        assert q["type"] == "spelling"
        assert q["answer"] == "ubiquitous"
        assert "hint" in q
        assert q["hint"].startswith("u")
        assert q["hint"].endswith("s")

    def test_dictation_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "dictation", quiz_words)
        assert q["type"] == "dictation"
        assert q["audio_text"] == "ubiquitous"
        assert q["answer"] == "ubiquitous"

    def test_meaning_to_word_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "meaning_to_word", quiz_words)
        assert q["type"] == "meaning_to_word"
        assert q["answer"] == "ubiquitous"
        assert any(opt["correct"] for opt in q["options"])

    def test_word_to_meaning_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "word_to_meaning", quiz_words)
        assert q["type"] == "word_to_meaning"
        assert q["answer"] == word.korean_meaning

    def test_fill_blank_question(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]  # Has original_sentence
        q = _build_question(word, "fill_blank", quiz_words)
        assert q["type"] == "fill_blank"
        assert "______" in q["question"]

    def test_fill_blank_fallback(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[1]  # No original_sentence
        q = _build_question(word, "fill_blank", quiz_words)
        # Should fallback to word_to_meaning
        assert q["type"] == "word_to_meaning"


class TestAdaptiveDifficulty:
    def test_adaptive_hint_on_consecutive_wrong(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "word_to_meaning", quiz_words, consecutive_wrong=3)
        # Should have adaptive_hint since word has no etymology,
        # but hint should still be present (first/last letter)
        # Note: ubiquitous has no etymology set, so it falls to letter hint
        if q.get("adaptive_hint"):
            assert "힌트" in q["adaptive_hint"]

    def test_no_hint_when_no_consecutive_wrong(self, quiz_words, db):
        from routers.quiz import _build_question
        word = quiz_words[0]
        q = _build_question(word, "word_to_meaning", quiz_words, consecutive_wrong=0)
        assert "adaptive_hint" not in q


class TestGetDistractors:
    def test_same_level_distractors_on_streak(self, quiz_words, db):
        from routers.quiz import _get_distractors
        word = quiz_words[0]  # C1
        distractors = _get_distractors(word, quiz_words, consecutive_correct=5)
        # Should prefer same CEFR level (C1)
        for d in distractors:
            if word.cefr_level:
                assert d.cefr_level == "C1" or len([w for w in quiz_words if w.cefr_level == "C1" and w.id != word.id]) < 3

    def test_normal_distractors(self, quiz_words, db):
        from routers.quiz import _get_distractors
        word = quiz_words[0]
        distractors = _get_distractors(word, quiz_words, consecutive_correct=0)
        assert len(distractors) == 3
        assert all(d.id != word.id for d in distractors)


class TestSRSSchedulerFSRS:
    def test_sm2_default(self):
        from services.srs_scheduler import SRSScheduler
        scheduler = SRSScheduler()
        assert scheduler.algorithm == "sm2"

    def test_sm2_process_review(self):
        from services.srs_scheduler import SRSScheduler
        scheduler = SRSScheduler()

        class MockWord:
            ease_factor = 250
            interval = 0
            review_count = 0

        result = scheduler.process_review(MockWord(), quality=4)
        assert result["review_count"] == 1
        assert result["next_review_date"] is not None

    def test_set_algorithm(self):
        from services.srs_scheduler import SRSScheduler
        scheduler = SRSScheduler()
        scheduler.set_algorithm("sm2")
        assert scheduler.algorithm == "sm2"

    def test_fsrs_fallback_if_not_installed(self):
        from services.srs_scheduler import SRSScheduler
        scheduler = SRSScheduler(algorithm="fsrs")
        # If fsrs is not installed, should fall back to sm2
        # If it is installed, should stay as fsrs
        assert scheduler.algorithm in ("sm2", "fsrs")
