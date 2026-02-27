"""Tests for SM-2 Spaced Repetition Scheduler."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import date, timedelta
from services.srs_scheduler import SRSScheduler


class TestCalculateNextReview:
    """Tests for the core SM-2 algorithm."""

    def setup_method(self):
        self.srs = SRSScheduler()

    def test_perfect_recall_first_review(self):
        """Quality 5 on first review should give 4-day interval."""
        reps, ease, interval, next_date = self.srs.calculate_next_review(
            quality=5, repetition=0, ease_factor=2.5, interval=0
        )
        assert reps == 1
        assert interval == 4  # INITIAL_INTERVALS[5] = 4
        assert ease >= 2.5  # Ease should increase or stay
        assert next_date == date.today() + timedelta(days=4)

    def test_quality_3_first_review(self):
        """Quality 3 on first review should give 1-day interval."""
        reps, ease, interval, next_date = self.srs.calculate_next_review(
            quality=3, repetition=0, ease_factor=2.5, interval=0
        )
        assert reps == 1
        assert interval == 1
        assert next_date == date.today() + timedelta(days=1)

    def test_failed_review_resets(self):
        """Quality < 3 should reset repetition to 0 and interval to 1."""
        reps, ease, interval, next_date = self.srs.calculate_next_review(
            quality=2, repetition=5, ease_factor=2.5, interval=30
        )
        assert reps == 0
        assert interval == 1
        assert next_date == date.today() + timedelta(days=1)

    def test_failed_review_quality_0(self):
        """Complete blackout should reset and reduce ease factor."""
        reps, ease, interval, _ = self.srs.calculate_next_review(
            quality=0, repetition=3, ease_factor=2.5, interval=10
        )
        assert reps == 0
        assert interval == 1
        assert ease < 2.5  # Ease should decrease

    def test_ease_factor_minimum(self):
        """Ease factor should never go below 1.3."""
        # Repeated failures should still have minimum ease
        reps, ease, interval, _ = self.srs.calculate_next_review(
            quality=0, repetition=0, ease_factor=1.3, interval=1
        )
        assert ease >= 1.3

    def test_second_review_gives_6_days(self):
        """Second successful review should give 6-day interval."""
        reps, ease, interval, _ = self.srs.calculate_next_review(
            quality=4, repetition=1, ease_factor=2.5, interval=1
        )
        assert reps == 2
        assert interval == 6

    def test_subsequent_reviews_multiply(self):
        """Third+ reviews should multiply interval by ease factor."""
        reps, ease, interval, _ = self.srs.calculate_next_review(
            quality=4, repetition=2, ease_factor=2.5, interval=6
        )
        assert reps == 3
        assert interval == round(6 * ease)  # ~15 days

    def test_quality_clamped_to_0_5(self):
        """Quality values outside 0-5 should be clamped."""
        reps1, _, _, _ = self.srs.calculate_next_review(
            quality=-1, repetition=0, ease_factor=2.5, interval=0
        )
        assert reps1 == 0  # Should be treated as quality=0 (failed)

        reps2, _, _, _ = self.srs.calculate_next_review(
            quality=10, repetition=0, ease_factor=2.5, interval=0
        )
        assert reps2 == 1  # Should be treated as quality=5 (success)

    def test_ease_increases_with_perfect_answers(self):
        """Repeated quality 5 should increase ease factor."""
        ease = 2.5
        for _ in range(5):
            _, ease, _, _ = self.srs.calculate_next_review(
                quality=5, repetition=5, ease_factor=ease, interval=10
            )
        assert ease > 2.5


class TestMasteryLevel:

    def setup_method(self):
        self.srs = SRSScheduler()

    def test_no_reviews(self):
        assert self.srs.get_mastery_level(0, 2.5) == 0

    def test_first_review(self):
        assert self.srs.get_mastery_level(1, 2.5) == 1

    def test_few_reviews(self):
        assert self.srs.get_mastery_level(3, 2.5) == 2

    def test_moderate_reviews(self):
        assert self.srs.get_mastery_level(5, 2.5) == 3

    def test_many_reviews_good_ease(self):
        assert self.srs.get_mastery_level(10, 2.0) == 4

    def test_mastered(self):
        assert self.srs.get_mastery_level(11, 2.3) == 5


class TestQualityFromResponse:

    def test_incorrect_no_hint(self):
        assert SRSScheduler.quality_from_response(correct=False) == 0

    def test_incorrect_with_hint(self):
        assert SRSScheduler.quality_from_response(correct=False, hint_used=True) == 1

    def test_correct_with_hint(self):
        assert SRSScheduler.quality_from_response(correct=True, hint_used=True) == 3

    def test_correct_fast(self):
        assert SRSScheduler.quality_from_response(correct=True, hesitation_ms=1000) == 5

    def test_correct_medium(self):
        assert SRSScheduler.quality_from_response(correct=True, hesitation_ms=3000) == 4

    def test_correct_slow(self):
        assert SRSScheduler.quality_from_response(correct=True, hesitation_ms=8000) == 3

    def test_correct_default(self):
        assert SRSScheduler.quality_from_response(correct=True) == 4


class TestProcessReview:

    def setup_method(self):
        self.srs = SRSScheduler()

    def test_process_review_returns_dict(self):
        """process_review should return a properly structured dict."""
        class FakeWord:
            ease_factor = 250
            interval = 0
            review_count = 0

        result = self.srs.process_review(FakeWord(), quality=4)
        assert 'review_count' in result
        assert 'ease_factor' in result
        assert 'interval' in result
        assert 'next_review_date' in result
        assert 'mastery_level' in result
        assert isinstance(result['ease_factor'], int)  # Stored as int (x100)

    def test_process_review_failed(self):
        """Failed review should reset count."""
        class FakeWord:
            ease_factor = 260
            interval = 6
            review_count = 3

        result = self.srs.process_review(FakeWord(), quality=1)
        assert result['review_count'] == 0
        assert result['interval'] == 1
