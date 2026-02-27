"""Review submission and history API routes."""

import logging
from datetime import date

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

try:
    from ..dependencies import srs_scheduler, get_db
    from ..models import Word, Review
    from ..schemas import ReviewCreate
except ImportError:
    from dependencies import srs_scheduler, get_db
    from models import Word, Review
    from schemas import ReviewCreate

logger = logging.getLogger(__name__)

router = APIRouter(tags=["reviews"])


@router.post("/api/reviews")
async def submit_review(review_data: ReviewCreate, db: Session = Depends(get_db)):
    """Submit a review for a word."""
    word = db.query(Word).filter(Word.id == review_data.word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    result = srs_scheduler.process_review(
        word,
        quality=review_data.quality,
        response_time_ms=review_data.response_time
    )

    word.review_count = result['review_count']
    word.ease_factor = result['ease_factor']
    word.interval = result['interval']
    word.next_review_date = result['next_review_date']
    word.mastery_level = result['mastery_level']

    # Store FSRS-specific fields if present
    if 'fsrs_stability' in result:
        word.fsrs_stability = result['fsrs_stability']
        word.fsrs_difficulty = result['fsrs_difficulty']
        word.fsrs_state = result['fsrs_state']
        word.fsrs_last_review = result['fsrs_last_review']

    review = Review(
        word_id=word.id,
        result="correct" if review_data.quality >= 3 else "incorrect",
        response_time=review_data.response_time,
        quality=review_data.quality,
        confidence_level=review_data.quality,
        notes=review_data.notes
    )
    db.add(review)
    db.commit()

    # Award XP for review
    xp_gained = 0
    try:
        try:
            from ..routers.gamification import _get_or_create_progress, _calculate_level, _update_streak, _check_and_award_badges
        except ImportError:
            from routers.gamification import _get_or_create_progress, _calculate_level, _update_streak, _check_and_award_badges
        progress = _get_or_create_progress(db)
        progress.total_xp += 10  # review XP
        xp_gained = 10
        progress.level = _calculate_level(progress.total_xp)
        _update_streak(progress)
        _check_and_award_badges(db, progress)
        db.commit()
    except Exception as e:
        logger.warning("XP award failed (non-fatal): %s", e)

    return {
        "message": "Review recorded",
        "next_review": result['next_review_date'].isoformat(),
        "mastery_level": result['mastery_level'],
        "interval_days": result['interval'],
        "xp_gained": xp_gained
    }


@router.get("/api/reviews/{word_id}")
async def get_word_reviews(word_id: int, db: Session = Depends(get_db)):
    """Get review history for a word."""
    reviews = db.query(Review).filter(Review.word_id == word_id).order_by(
        Review.review_date.desc()
    ).all()

    return [
        {
            "id": r.id,
            "date": r.review_date.isoformat() if r.review_date else None,
            "result": r.result,
            "quality": r.quality,
            "response_time": r.response_time,
            "notes": r.notes
        }
        for r in reviews
    ]
