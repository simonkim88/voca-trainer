"""
Spaced Repetition System (SRS) Scheduler.
Implements SM-2 algorithm for optimal review scheduling.
Optionally supports FSRS algorithm as a parallel option.
"""

from datetime import datetime, date, timedelta
from typing import Optional, Tuple


class SRSScheduler:
    """
    Implements the SM-2 (SuperMemo 2) algorithm for spaced repetition.
    Optionally supports FSRS when configured.

    Quality ratings:
    0 - Complete blackout, no recall
    1 - Incorrect response, but upon seeing correct answer, remembered
    2 - Incorrect response, but correct answer seemed easy to recall
    3 - Correct response with serious difficulty
    4 - Correct response after some hesitation
    5 - Perfect response with no hesitation
    """

    # Minimum ease factor (prevents intervals from becoming too short)
    MIN_EASE_FACTOR = 1.3

    # Initial intervals for new cards (in days)
    INITIAL_INTERVALS = {
        0: 0,  # Same day review
        1: 1,  # Next day
        2: 1,  # Next day
        3: 1,  # Next day
        4: 1,  # Next day
        5: 4,  # 4 days for perfect recall
    }

    def __init__(self, algorithm="sm2"):
        self.algorithm = algorithm
        self._fsrs = None
        if algorithm == "fsrs":
            self._init_fsrs()

    def _init_fsrs(self):
        """Initialize FSRS engine if available."""
        try:
            from fsrs import FSRS, Card, Rating
            self._fsrs = FSRS()
            self._fsrs_Card = Card
            self._fsrs_Rating = Rating
        except ImportError:
            import logging
            logging.getLogger(__name__).warning(
                "FSRS package not installed. Falling back to SM-2. "
                "Install with: pip install fsrs"
            )
            self.algorithm = "sm2"

    def set_algorithm(self, algorithm: str):
        """Switch between sm2 and fsrs."""
        self.algorithm = algorithm
        if algorithm == "fsrs" and self._fsrs is None:
            self._init_fsrs()

    def calculate_next_review(
        self,
        quality: int,
        repetition: int,
        ease_factor: float,
        interval: int
    ) -> Tuple[int, float, int, date]:
        """
        Calculate the next review date and updated parameters (SM-2).

        Args:
            quality: Quality of recall (0-5)
            repetition: Number of successful repetitions
            ease_factor: Current ease factor (typically starts at 2.5)
            interval: Current interval in days

        Returns:
            Tuple of (new_repetition, new_ease_factor, new_interval, next_review_date)
        """
        # Validate quality
        quality = max(0, min(5, quality))

        # Calculate new ease factor
        new_ease = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        new_ease = max(self.MIN_EASE_FACTOR, new_ease)

        # Handle failed reviews (quality < 3)
        if quality < 3:
            # Reset repetition count but keep some progress
            new_repetition = 0
            new_interval = 1  # Review again tomorrow
        else:
            # Successful review
            new_repetition = repetition + 1

            if repetition == 0:
                # First successful review
                new_interval = self.INITIAL_INTERVALS.get(quality, 1)
            elif repetition == 1:
                # Second successful review
                new_interval = 6
            else:
                # Subsequent reviews - multiply by ease factor
                new_interval = round(interval * new_ease)

        # Calculate next review date
        next_review = date.today() + timedelta(days=new_interval)

        return (new_repetition, new_ease, new_interval, next_review)

    def get_mastery_level(self, repetition: int, ease_factor: float) -> int:
        """
        Calculate mastery level (0-5) based on repetition and ease.
        """
        if repetition == 0:
            return 0
        elif repetition == 1:
            return 1
        elif repetition <= 3:
            return 2
        elif repetition <= 5:
            return 3
        elif repetition <= 10 and ease_factor >= 2.0:
            return 4
        elif repetition > 10 and ease_factor >= 2.3:
            return 5
        else:
            return min(5, repetition // 3)

    def get_due_words(
        self,
        words: list,
        include_new: bool = True,
        new_words_limit: int = 7
    ) -> list:
        """
        Get words that are due for review today.
        """
        today = date.today()
        due_words = []
        new_words = []

        for word in words:
            review_date = word.next_review_date

            if review_date is None:
                if include_new:
                    new_words.append(word)
            elif review_date <= today:
                due_words.append(word)

        due_words.sort(key=lambda w: w.next_review_date or today)

        if include_new:
            due_words.extend(new_words[:new_words_limit])

        return due_words

    def get_daily_batch(
        self,
        words: list,
        batch_size: int = 7
    ) -> list:
        """
        Get a batch of words for daily study.
        """
        due_words = self.get_due_words(words, include_new=True, new_words_limit=batch_size)
        return due_words[:batch_size]

    def _quality_to_fsrs_rating(self, quality: int):
        """Map SM-2 quality (0-5) to FSRS Rating."""
        if quality <= 1:
            return self._fsrs_Rating.Again
        elif quality == 2:
            return self._fsrs_Rating.Hard
        elif quality <= 4:
            return self._fsrs_Rating.Good
        else:
            return self._fsrs_Rating.Easy

    def _process_review_fsrs(self, word, quality: int) -> dict:
        """Process a review using FSRS algorithm."""
        from fsrs import Card

        card = Card()

        # Restore FSRS state if available
        if hasattr(word, 'fsrs_stability') and word.fsrs_stability is not None:
            card.stability = word.fsrs_stability
            card.difficulty = word.fsrs_difficulty or 0.3
            card.state = word.fsrs_state or 0
            if word.fsrs_last_review:
                card.last_review = word.fsrs_last_review

        rating = self._quality_to_fsrs_rating(quality)
        now = datetime.now()

        scheduling_cards = self._fsrs.repeat(card, now)
        result_card = scheduling_cards[rating].card

        # Calculate interval in days
        if result_card.due and now:
            interval_delta = result_card.due - now
            new_interval = max(0, interval_delta.days)
        else:
            new_interval = 1

        next_review = date.today() + timedelta(days=new_interval)

        # Estimate repetition count from state
        current_reps = getattr(word, 'review_count', 0) or 0
        new_reps = current_reps + 1 if quality >= 3 else 0

        current_ease = getattr(word, 'ease_factor', 250) / 100
        mastery = self.get_mastery_level(new_reps, current_ease)

        return {
            'review_count': new_reps,
            'ease_factor': getattr(word, 'ease_factor', 250),  # Keep SM-2 ease untouched
            'interval': new_interval,
            'next_review_date': next_review,
            'mastery_level': mastery,
            'quality': quality,
            'response_time': None,
            # FSRS-specific fields for storage
            'fsrs_stability': result_card.stability,
            'fsrs_difficulty': result_card.difficulty,
            'fsrs_state': result_card.state.value if hasattr(result_card.state, 'value') else result_card.state,
            'fsrs_last_review': now,
        }

    def process_review(
        self,
        word,
        quality: int,
        response_time_ms: Optional[int] = None
    ) -> dict:
        """
        Process a review and calculate next review parameters.
        Uses FSRS if configured, otherwise SM-2.
        """
        if self.algorithm == "fsrs" and self._fsrs is not None:
            return self._process_review_fsrs(word, quality)

        # SM-2 algorithm
        current_ease = getattr(word, 'ease_factor', 250) / 100  # Stored as int
        current_interval = getattr(word, 'interval', 0)
        current_reps = getattr(word, 'review_count', 0)

        new_reps, new_ease, new_interval, next_date = self.calculate_next_review(
            quality=quality,
            repetition=current_reps,
            ease_factor=current_ease,
            interval=current_interval
        )

        mastery = self.get_mastery_level(new_reps, new_ease)

        return {
            'review_count': new_reps,
            'ease_factor': int(new_ease * 100),  # Store as int
            'interval': new_interval,
            'next_review_date': next_date,
            'mastery_level': mastery,
            'quality': quality,
            'response_time': response_time_ms
        }

    @staticmethod
    def quality_from_response(
        correct: bool,
        hesitation_ms: Optional[int] = None,
        hint_used: bool = False
    ) -> int:
        """
        Determine quality rating from user response.
        """
        if not correct:
            if hint_used:
                return 1
            return 0

        if hint_used:
            return 3

        if hesitation_ms is not None:
            if hesitation_ms < 2000:
                return 5
            elif hesitation_ms < 5000:
                return 4
            else:
                return 3

        return 4  # Default for correct without timing
