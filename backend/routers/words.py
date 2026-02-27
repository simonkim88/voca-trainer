"""Word management API routes."""

import csv
import io
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

try:
    from ..dependencies import gemini_service, srs_scheduler, get_db
    from ..models import Word, Collocation, Synonym, Review, DailyBatch, Document
    from ..schemas import WordCreate, WordResponse, GroupSuggestionRequest, ConfirmGroupRequest
    from ..language_utils import is_japanese, is_chinese, is_english
except ImportError:
    from dependencies import gemini_service, srs_scheduler, get_db
    from models import Word, Collocation, Synonym, Review, DailyBatch, Document
    from schemas import WordCreate, WordResponse, GroupSuggestionRequest, ConfirmGroupRequest
    from language_utils import is_japanese, is_chinese, is_english

logger = logging.getLogger(__name__)

router = APIRouter(tags=["words"])


@router.get("/api/documents")
def get_documents(db: Session = Depends(get_db)):
    """Get list of unique document sources."""
    sources = db.query(Word.source_document).distinct().all()
    return [s[0] for s in sources if s[0]]


@router.get("/api/words")
def get_words(
    skip: int = 0,
    limit: int = 50,
    sort_by: str = "date_added",
    order: str = "desc",
    level: Optional[str] = None,
    priority: Optional[int] = None,
    language: Optional[str] = Query(None, description="Filter by language: en, ja, zh"),
    source: Optional[str] = Query(None, description="Filter by source document"),
    search: Optional[str] = Query(None, description="Search word, meaning, or sentence"),
    db: Session = Depends(get_db)
):
    query = db.query(Word)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Word.word.ilike(term)) |
            (Word.korean_meaning.ilike(term)) |
            (Word.original_sentence.ilike(term))
        )

    if level:
        query = query.filter(Word.cefr_level == level)

    if priority is not None:
        if priority == 0:
            query = query.filter((Word.priority == 0) | (Word.priority == None))
        else:
            query = query.filter(Word.priority == priority)

    if source:
        query = query.filter(Word.source_document == source)

    if language and language != "all":
        query = query.filter(Word.language == language)

    total = query.count()

    if sort_by == "date_added":
        if order == "desc":
            query = query.order_by(Word.date_added.desc())
        else:
            query = query.order_by(Word.date_added.asc())
    elif sort_by == "mastery_level":
        if order == "desc":
            query = query.order_by(Word.mastery_level.desc())
        else:
            query = query.order_by(Word.mastery_level.asc())
    elif sort_by == "priority":
        if order == "desc":
            query = query.order_by(Word.priority.asc())
        else:
            query = query.order_by(Word.priority.desc())

    words = query.offset(skip).limit(limit).all()
    return {
        "words": [WordResponse.from_orm(w).dict() for w in words],
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.get("/api/words/{word_id}", response_model=WordResponse)
async def get_word(word_id: int, db: Session = Depends(get_db)):
    """Get a specific word by ID."""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")
    return word


@router.get("/api/words/{word_id}/related")
async def get_related_words(word_id: int, db: Session = Depends(get_db)):
    """Get related words: synonyms + same CEFR level words."""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    # Get synonyms from Synonym table
    synonym_records = db.query(Synonym).filter(Synonym.word_id == word_id).all()
    synonym_words = []
    for s in synonym_records:
        # Try to find the synonym in Word table
        matched = db.query(Word).filter(Word.word == s.synonym).first()
        synonym_words.append({
            "word": s.synonym,
            "nuance": s.nuance,
            "word_id": matched.id if matched else None,
            "relation": "synonym"
        })

    # Get synonyms from JSON field
    if word.synonyms_list:
        syn_list = word.synonyms_list
        if isinstance(syn_list, str):
            import json
            try:
                syn_list = json.loads(syn_list)
            except (json.JSONDecodeError, TypeError):
                syn_list = []
        if isinstance(syn_list, list):
            existing_syns = {s["word"] for s in synonym_words}
            for s in syn_list:
                syn_word = s.get("word", s) if isinstance(s, dict) else str(s)
                if syn_word not in existing_syns:
                    matched = db.query(Word).filter(Word.word == syn_word).first()
                    synonym_words.append({
                        "word": syn_word,
                        "nuance": s.get("nuance", "") if isinstance(s, dict) else "",
                        "word_id": matched.id if matched else None,
                        "relation": "synonym"
                    })

    # Get same CEFR level words (up to 10, excluding current word and synonyms)
    same_level = []
    if word.cefr_level:
        syn_names = {s["word"] for s in synonym_words}
        level_words = db.query(Word).filter(
            Word.cefr_level == word.cefr_level,
            Word.id != word_id,
            Word.language == word.language
        ).limit(10).all()
        for w in level_words:
            if w.word not in syn_names:
                same_level.append({
                    "word": w.word,
                    "korean_meaning": w.korean_meaning,
                    "word_id": w.id,
                    "relation": "same_level"
                })

    return {
        "word_id": word_id,
        "word": word.word,
        "synonyms": synonym_words[:10],
        "same_level": same_level[:10]
    }


@router.post("/api/words")
async def create_word(word_data: WordCreate, db: Session = Depends(get_db)):
    """Create a new word entry."""
    existing = db.query(Word).filter(Word.word == word_data.word).first()
    if existing:
        raise HTTPException(status_code=400, detail="Word already exists")

    new_word = Word(**word_data.dict())
    db.add(new_word)
    db.commit()
    db.refresh(new_word)

    return {"message": "Word created", "word_id": new_word.id}


@router.put("/api/words/{word_id}/priority")
def update_word_priority(word_id: int, priority: int = Query(..., ge=0, le=5), db: Session = Depends(get_db)):
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    word.priority = priority
    db.commit()
    return {"message": "Priority updated", "priority": priority}


@router.delete("/api/words/{word_id}")
async def delete_word(word_id: int, db: Session = Depends(get_db)):
    """Delete a word."""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    db.delete(word)
    db.commit()

    return {"message": "Word deleted"}


@router.post("/api/words/{word_id}/analyze")
async def analyze_word(word_id: int, db: Session = Depends(get_db)):
    """Analyze a word using AI and update its information."""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    try:
        analysis = await gemini_service.analyze_word(
            word.word,
            context=word.original_sentence or ""
        )

        if analysis.get('pronunciation'):
            word.pronunciation = analysis['pronunciation']
        if analysis.get('korean_meaning'):
            word.korean_meaning = analysis['korean_meaning']
        if analysis.get('etymology'):
            word.etymology = analysis['etymology']

        if analysis.get('synonyms'):
            word.synonyms_list = analysis['synonyms']

        if analysis.get('example_sentences'):
            word.example_sentences = analysis['example_sentences']

        for syn_data in analysis.get('synonyms', []):
            synonym = Synonym(
                word_id=word.id,
                synonym=syn_data.get('word', ''),
                nuance=syn_data.get('nuance', '')
            )
            db.add(synonym)

        for coll_data in analysis.get('collocations', []):
            collocation = Collocation(
                word_id=word.id,
                collocation=coll_data.get('phrase', ''),
                example_sentence=coll_data.get('example', '')
            )
            db.add(collocation)

        db.commit()

        return {
            "message": "Word analyzed successfully",
            "analysis": analysis
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/pending-words")
async def get_pending_words(
    exclude_ids: str = Query("", description="Comma-separated word IDs to exclude"),
    db: Session = Depends(get_db)
):
    """Get words available for grouping (new words and due words)."""
    today = date.today()

    excluded = []
    if exclude_ids:
        excluded = [int(x.strip()) for x in exclude_ids.split(",") if x.strip().isdigit()]

    new_words = db.query(Word).filter(
        Word.review_count == 0,
        Word.id.notin_(excluded) if excluded else True
    ).all()

    due_words = db.query(Word).filter(
        Word.next_review_date <= today,
        Word.review_count > 0,
        Word.id.notin_(excluded) if excluded else True
    ).all()

    all_words = new_words + due_words

    return {
        "total": len(all_words),
        "new_words": len(new_words),
        "due_words": len(due_words),
        "words": [
            {
                "id": w.id,
                "word": w.word,
                "korean_meaning": w.korean_meaning,
                "cefr_level": w.cefr_level,
                "mastery_level": w.mastery_level,
                "is_new": w.review_count == 0
            }
            for w in all_words
        ]
    }


@router.post("/api/suggest-groups")
async def suggest_word_groups(
    request: GroupSuggestionRequest,
    db: Session = Depends(get_db)
):
    """Get AI-suggested word groupings for story generation."""
    today = date.today()

    excluded = request.exclude_word_ids or []

    query = db.query(Word).filter(Word.id.notin_(excluded) if excluded else True)

    due_words = query.filter(
        Word.next_review_date <= today,
        Word.review_count > 0
    ).all()

    new_words = query.filter(Word.review_count == 0).all()

    all_words = due_words + new_words

    if len(all_words) < request.group_size:
        return {
            "error": f"Not enough words available. Need {request.group_size}, have {len(all_words)}",
            "available": len(all_words),
            "suggestions": []
        }

    words_for_ai = [
        {"word": w.word, "korean_meaning": w.korean_meaning or ""}
        for w in all_words
    ]

    try:
        result = await gemini_service.suggest_word_groupings(
            words_for_ai,
            group_size=request.group_size,
            num_suggestions=request.num_suggestions
        )

        word_id_map = {w.word.lower(): w.id for w in all_words}

        if "suggestions" in result:
            for suggestion in result["suggestions"]:
                word_ids = []
                for word_str in suggestion.get("words", []):
                    word_id = word_id_map.get(word_str.lower())
                    if word_id:
                        word_ids.append(word_id)
                suggestion["word_ids"] = word_ids

                suggestion["word_details"] = [
                    {
                        "id": w.id,
                        "word": w.word,
                        "korean_meaning": w.korean_meaning,
                        "cefr_level": w.cefr_level
                    }
                    for w in all_words if w.id in word_ids
                ]

        return {
            "total_available": len(all_words),
            "group_size": request.group_size,
            **result
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/confirm-group")
async def confirm_word_group(
    request: ConfirmGroupRequest,
    db: Session = Depends(get_db)
):
    """Confirm a word group and create a daily batch."""
    today = date.today()

    existing_batch = db.query(DailyBatch).filter(
        DailyBatch.batch_date == today
    ).first()

    if existing_batch:
        existing_batch.word_ids = request.word_ids
        existing_batch.story_content = None
        existing_batch.completion_status = "pending"
        db.commit()
        batch = existing_batch
    else:
        batch = DailyBatch(
            batch_date=today,
            word_ids=request.word_ids,
            completion_status="pending"
        )
        db.add(batch)
        db.commit()

    words = db.query(Word).filter(Word.id.in_(request.word_ids)).all()

    return {
        "message": "Group confirmed successfully",
        "batch_id": batch.id,
        "date": today.isoformat(),
        "words": [
            {
                "id": w.id,
                "word": w.word,
                "korean_meaning": w.korean_meaning,
                "cefr_level": w.cefr_level
            }
            for w in words
        ],
        "theme": request.theme
    }


@router.get("/api/stats")
async def get_statistics(db: Session = Depends(get_db)):
    """Get learning statistics."""
    total_words = db.query(Word).count()
    mastered_words = db.query(Word).filter(Word.mastery_level >= 4).count()
    learning_words = db.query(Word).filter(
        Word.mastery_level > 0,
        Word.mastery_level < 4
    ).count()
    new_words = db.query(Word).filter(Word.mastery_level == 0).count()

    today = date.today()
    due_today = db.query(Word).filter(Word.next_review_date <= today).count()

    total_reviews = db.query(Review).count()

    return {
        "total_words": total_words,
        "mastered": mastered_words,
        "learning": learning_words,
        "new": new_words,
        "due_today": due_today,
        "total_reviews": total_reviews,
        "mastery_rate": round(mastered_words / total_words * 100, 1) if total_words > 0 else 0
    }


# ---- Phase 5: Document Management ----

@router.get("/api/documents/detail")
def get_documents_detail(db: Session = Depends(get_db)):
    """Get detailed document list with word counts."""
    docs = db.query(Document).order_by(Document.upload_date.desc()).all()
    result = []
    for doc in docs:
        word_count = db.query(Word).filter(Word.source_document == doc.filename).count()
        result.append({
            "id": doc.id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "upload_date": doc.upload_date.isoformat() if doc.upload_date else None,
            "word_count": word_count,
        })
    # Also include words with source_document not matching any Document record
    orphan_sources = (
        db.query(Word.source_document, func.count(Word.id))
        .filter(Word.source_document != None)
        .group_by(Word.source_document)
        .all()
    )
    doc_filenames = {d.filename for d in docs}
    for src, cnt in orphan_sources:
        if src not in doc_filenames:
            result.append({
                "id": None,
                "filename": src,
                "file_type": "unknown",
                "upload_date": None,
                "word_count": cnt,
            })
    return result


@router.delete("/api/documents/{doc_name}")
def delete_document_words(doc_name: str, db: Session = Depends(get_db)):
    """Delete all words from a specific document source."""
    words = db.query(Word).filter(Word.source_document == doc_name).all()
    if not words:
        raise HTTPException(status_code=404, detail="No words found for this document")
    count = len(words)
    for w in words:
        db.delete(w)
    # Also delete the Document record if it exists
    doc = db.query(Document).filter(Document.filename == doc_name).first()
    if doc:
        db.delete(doc)
    db.commit()
    logger.info(f"Deleted {count} words from document: {doc_name}")
    return {"message": f"Deleted {count} words from '{doc_name}'", "deleted_count": count}


# ---- Phase 5: Anki Export ----

@router.get("/api/export/anki")
def export_anki_csv(
    language: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Export words as Anki-compatible CSV (front: word, back: meaning + example)."""
    query = db.query(Word)
    if source:
        query = query.filter(Word.source_document == source)
    # Language filter uses the indexed column
    if language and language != "all":
        query = query.filter(Word.language == language)

    words = query.order_by(Word.word).all()
    if not words:
        raise HTTPException(status_code=404, detail="No words to export")

    output = io.StringIO()
    writer = csv.writer(output)
    # Anki CSV: front, back, tags
    for w in words:
        front = w.word
        back_parts = []
        if w.korean_meaning:
            back_parts.append(str(w.korean_meaning))
        if w.pos:
            back_parts.append(f"({w.pos})")
        if w.pronunciation:
            back_parts.append(f"[{w.pronunciation}]")
        if w.original_sentence:
            back_parts.append(f'"{w.original_sentence}"')
        back = " | ".join(back_parts) if back_parts else "(no meaning)"
        tags = " ".join(filter(None, [w.cefr_level, w.source_document]))
        writer.writerow([front, back, tags])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vocabulary_anki.csv"}
    )


# ---- Phase 5: Learning Stats (streak, weekly) ----

@router.get("/api/stats/history")
def get_stats_history(days: int = Query(30, ge=7, le=365), db: Session = Depends(get_db)):
    """Get daily review activity for the past N days."""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    # Daily review counts
    daily_reviews = (
        db.query(
            func.date(Review.review_date).label("day"),
            func.count(Review.id).label("count"),
            func.avg(Review.quality).label("avg_quality")
        )
        .filter(Review.review_date >= start_date)
        .group_by(func.date(Review.review_date))
        .all()
    )

    review_map = {str(r.day): {"count": r.count, "avg_quality": round(float(r.avg_quality or 0), 1)} for r in daily_reviews}

    # Build day-by-day data
    history = []
    current = start_date.date() if hasattr(start_date, 'date') else start_date
    end = end_date.date() if hasattr(end_date, 'date') else end_date
    while current <= end:
        day_str = current.isoformat()
        data = review_map.get(day_str, {"count": 0, "avg_quality": 0})
        history.append({"date": day_str, **data})
        current += timedelta(days=1)

    # Calculate streak
    streak = 0
    for entry in reversed(history):
        if entry["count"] > 0:
            streak += 1
        else:
            break

    # Words added per day (last N days)
    daily_added = (
        db.query(
            func.date(Word.date_added).label("day"),
            func.count(Word.id).label("count")
        )
        .filter(Word.date_added >= start_date)
        .group_by(func.date(Word.date_added))
        .all()
    )
    added_map = {str(r.day): r.count for r in daily_added}

    # Language breakdown
    lang_stats = (
        db.query(Word.language, func.count(Word.id))
        .filter(Word.language != None)
        .group_by(Word.language)
        .all()
    )

    return {
        "streak": streak,
        "history": history,
        "words_added": added_map,
        "language_breakdown": {lang: cnt for lang, cnt in lang_stats if lang}
    }
