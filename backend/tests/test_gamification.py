"""Tests for gamification system (XP, levels, badges, streaks)."""

import sys
import os
import math
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base
from models import Word, UserProgress, Badge


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def sample_words(db):
    words = [
        Word(word="ubiquitous", korean_meaning="어디에나 있는", language="en",
             mastery_level=0, ease_factor=250, interval=0, review_count=1),
        Word(word="paradigm", korean_meaning="패러다임", language="en",
             mastery_level=5, ease_factor=300, interval=30, review_count=15),
    ]
    for w in words:
        db.add(w)
    db.commit()
    return words


class TestLevelCalculation:
    def test_level_1_at_0_xp(self):
        from routers.gamification import _calculate_level
        assert _calculate_level(0) == 1

    def test_level_2_at_100_xp(self):
        from routers.gamification import _calculate_level
        assert _calculate_level(100) == 2

    def test_level_3_at_400_xp(self):
        from routers.gamification import _calculate_level
        assert _calculate_level(400) == 3

    def test_level_formula(self):
        from routers.gamification import _calculate_level
        # level = floor(sqrt(xp / 100)) + 1
        assert _calculate_level(900) == 4
        assert _calculate_level(1600) == 5

    def test_xp_for_level(self):
        from routers.gamification import _xp_for_level
        assert _xp_for_level(1) == 0
        assert _xp_for_level(2) == 100
        assert _xp_for_level(3) == 400


class TestProgress:
    def test_create_progress(self, db):
        from routers.gamification import _get_or_create_progress
        progress = _get_or_create_progress(db)
        assert progress is not None
        assert progress.total_xp == 0
        assert progress.level == 1

    def test_create_progress_singleton(self, db):
        from routers.gamification import _get_or_create_progress
        p1 = _get_or_create_progress(db)
        p2 = _get_or_create_progress(db)
        assert p1.id == p2.id


class TestStreak:
    def test_first_study_starts_streak(self, db):
        from routers.gamification import _get_or_create_progress, _update_streak
        progress = _get_or_create_progress(db)
        _update_streak(progress)
        assert progress.current_streak == 1
        assert progress.last_study_date == date.today()

    def test_same_day_no_change(self, db):
        from routers.gamification import _get_or_create_progress, _update_streak
        progress = _get_or_create_progress(db)
        progress.last_study_date = date.today()
        progress.current_streak = 5
        db.commit()
        _update_streak(progress)
        assert progress.current_streak == 5

    def test_consecutive_day_increments(self, db):
        from routers.gamification import _get_or_create_progress, _update_streak
        progress = _get_or_create_progress(db)
        progress.last_study_date = date.today() - timedelta(days=1)
        progress.current_streak = 3
        db.commit()
        _update_streak(progress)
        assert progress.current_streak == 4

    def test_gap_resets_streak(self, db):
        from routers.gamification import _get_or_create_progress, _update_streak
        progress = _get_or_create_progress(db)
        progress.last_study_date = date.today() - timedelta(days=3)
        progress.current_streak = 10
        db.commit()
        _update_streak(progress)
        assert progress.current_streak == 1

    def test_longest_streak_tracked(self, db):
        from routers.gamification import _get_or_create_progress, _update_streak
        progress = _get_or_create_progress(db)
        progress.last_study_date = date.today() - timedelta(days=1)
        progress.current_streak = 7
        progress.longest_streak = 5
        db.commit()
        _update_streak(progress)
        assert progress.longest_streak == 8


class TestBadges:
    def test_first_word_badge(self, db, sample_words):
        from routers.gamification import _get_or_create_progress, _check_and_award_badges
        progress = _get_or_create_progress(db)
        new_badges = _check_and_award_badges(db, progress)
        assert "first_word" in new_badges

    def test_no_duplicate_badges(self, db, sample_words):
        from routers.gamification import _get_or_create_progress, _check_and_award_badges
        progress = _get_or_create_progress(db)
        _check_and_award_badges(db, progress)
        new_badges = _check_and_award_badges(db, progress)
        assert "first_word" not in new_badges

    def test_mastery_badge(self, db, sample_words):
        from routers.gamification import _get_or_create_progress, _check_and_award_badges
        progress = _get_or_create_progress(db)
        new_badges = _check_and_award_badges(db, progress)
        assert "mastery_first" in new_badges

    def test_streak_badge(self, db, sample_words):
        from routers.gamification import _get_or_create_progress, _check_and_award_badges
        progress = _get_or_create_progress(db)
        progress.current_streak = 7
        db.commit()
        new_badges = _check_and_award_badges(db, progress)
        assert "streak_7" in new_badges
        assert "streak_3" in new_badges


class TestXPRules:
    def test_xp_rules_defined(self):
        from routers.gamification import XP_RULES
        assert XP_RULES["review"] == 10
        assert XP_RULES["quiz_correct"] == 15
        assert XP_RULES["quiz_perfect"] == 50
        assert XP_RULES["daily_complete"] == 30
        assert XP_RULES["story_read"] == 20
