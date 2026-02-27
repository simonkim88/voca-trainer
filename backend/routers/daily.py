"""Daily batch and story generation API routes."""

import logging
import random
from datetime import date

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session

try:
    from ..dependencies import gemini_service, srs_scheduler, get_db
    from ..models import Word, DailyBatch
    from ..schemas import WordResponse
    from ..language_utils import is_japanese, is_chinese, is_english
except ImportError:
    from dependencies import gemini_service, srs_scheduler, get_db
    from models import Word, DailyBatch
    from schemas import WordResponse
    from language_utils import is_japanese, is_chinese, is_english

logger = logging.getLogger(__name__)

router = APIRouter(tags=["daily"])


@router.get("/api/daily-batch")
async def get_daily_batch(
    language: str = Query("all", description="Filter by language: all, en, ja, zh"),
    new_batch: bool = Query(False, description="Force new batch generation"),
    db: Session = Depends(get_db)
):
    """Get a batch of 7 words for study. Can be called multiple times per day."""
    today = date.today()

    if not new_batch:
        existing_batch = db.query(DailyBatch).filter(
            DailyBatch.batch_date == today
        ).order_by(DailyBatch.id.desc()).first()

        if existing_batch and existing_batch.word_ids:
            word_ids = existing_batch.word_ids
            words = db.query(Word).filter(Word.id.in_(word_ids)).all()
            return {
                "batch_id": existing_batch.id,
                "date": today.isoformat(),
                "words": [WordResponse.from_orm(w).dict() for w in words],
                "story": existing_batch.story_content,
                "status": existing_batch.completion_status
            }

    # Get all words first, then filter by language in Python
    all_words_query = db.query(Word).all()

    if language and language != "all":
        if language == "ja":
            all_words = [w for w in all_words_query if is_japanese(w.word)]
        elif language == "zh":
            all_words = [w for w in all_words_query if is_chinese(w.word)]
        elif language == "en":
            all_words = [w for w in all_words_query if is_english(w.word)]
        else:
            all_words = all_words_query
    else:
        all_words = all_words_query

    if not all_words:
        return {"message": f"No words available for language: {language}", "words": [], "batch_id": None}

    if new_batch:
        batch_words = random.sample(all_words, min(7, len(all_words)))
    else:
        batch_words = srs_scheduler.get_daily_batch(all_words, batch_size=7)

    if not batch_words:
        return {"message": "No words available for study", "words": [], "batch_id": None}

    word_ids = [w.id for w in batch_words]

    new_batch_record = DailyBatch(
        batch_date=today,
        word_ids=word_ids,
        completion_status="pending"
    )
    db.add(new_batch_record)
    db.commit()

    return {
        "batch_id": new_batch_record.id,
        "date": today.isoformat(),
        "words": [WordResponse.from_orm(w).dict() for w in batch_words],
        "story": None,
        "status": "pending"
    }


@router.post("/api/daily-batch/{batch_id}/story")
async def generate_batch_story(
    batch_id: int,
    theme: str = Query("general"),
    db: Session = Depends(get_db)
):
    """Generate a story for the daily batch."""
    batch = db.query(DailyBatch).filter(DailyBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    words = db.query(Word).filter(Word.id.in_(batch.word_ids)).all()
    word_list = [w.word for w in words]

    try:
        story = await gemini_service.generate_story(word_list, theme=theme)

        batch.story_content = story
        db.commit()

        return {
            "batch_id": batch_id,
            "story": story,
            "words": word_list
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
