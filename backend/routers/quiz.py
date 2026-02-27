"""Quiz generation API routes."""

import logging
import random
import re
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session

try:
    from ..dependencies import gemini_service, get_db
    from ..models import Word
except ImportError:
    from dependencies import gemini_service, get_db
    from models import Word

logger = logging.getLogger(__name__)

router = APIRouter(tags=["quiz"])


@router.get("/api/quiz/{word_id}")
async def get_quiz(word_id: int, db: Session = Depends(get_db)):
    """Generate a quiz for a word using AI."""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    word_data = {
        "korean_meaning": word.korean_meaning,
        "original_sentence": word.original_sentence
    }

    try:
        quiz = await gemini_service.generate_quiz(word.word, word_data)
        return {"word_id": word_id, "word": word.word, "quiz": quiz}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _get_distractors(word, all_words, consecutive_correct=0):
    """Get distractor words. If consecutive_correct >= 3, prefer same CEFR level."""
    others = [w for w in all_words if w.id != word.id]
    if consecutive_correct >= 3 and word.cefr_level:
        same_level = [w for w in others if w.cefr_level == word.cefr_level]
        if len(same_level) >= 3:
            others = same_level
    return random.sample(others, min(3, len(others)))


def _build_question(word, q_type, all_words, consecutive_correct=0, consecutive_wrong=0):
    """Build a single quiz question based on type."""
    distractors = _get_distractors(word, all_words, consecutive_correct)

    # Auto hint for consecutive wrong answers
    hint = None
    if consecutive_wrong >= 2:
        if word.etymology:
            hint = f"힌트: {word.etymology[:60]}..."
        elif word.word:
            hint = f"힌트: {word.word[0]}...{word.word[-1]}" if len(word.word) > 2 else None

    if q_type == "meaning_to_word":
        options = [{"text": str(word.word), "correct": True}]
        for d in distractors:
            options.append({"text": str(d.word), "correct": False})
        random.shuffle(options)
        question = {
            "type": "meaning_to_word",
            "question": f"다음 뜻에 해당하는 단어는? \n\"{word.korean_meaning}\"",
            "options": options,
            "word_id": word.id,
            "answer": str(word.word),
        }

    elif q_type == "word_to_meaning":
        options = [{"text": str(word.korean_meaning), "correct": True}]
        for d in distractors:
            if d.korean_meaning:
                options.append({"text": str(d.korean_meaning), "correct": False})
        random.shuffle(options)
        question = {
            "type": "word_to_meaning",
            "question": f"\"{word.word}\" 의 뜻은?",
            "options": options,
            "word_id": word.id,
            "answer": str(word.korean_meaning),
        }

    elif q_type == "fill_blank":
        sentence = str(word.original_sentence) if word.original_sentence else None
        if sentence and str(word.word).lower() in sentence.lower():
            blanked = re.sub(re.escape(str(word.word)), "______", sentence, flags=re.IGNORECASE)
            options = [
                {"text": str(word.word), "correct": True},
                *[{"text": str(d.word), "correct": False} for d in distractors]
            ]
            random.shuffle(options)
            question = {
                "type": "fill_blank",
                "question": f"빈칸에 들어갈 단어는?\n\"{blanked}\"",
                "options": options,
                "word_id": word.id,
                "answer": str(word.word),
            }
        else:
            # Fallback to word_to_meaning
            return _build_question(word, "word_to_meaning", all_words, consecutive_correct, consecutive_wrong)

    elif q_type == "listening":
        options = [{"text": str(word.korean_meaning), "correct": True}]
        for d in distractors:
            if d.korean_meaning:
                options.append({"text": str(d.korean_meaning), "correct": False})
        random.shuffle(options)
        question = {
            "type": "listening",
            "audio_text": str(word.word),
            "audio_lang": word.language or "en",
            "question": "들려주는 단어의 뜻은?",
            "options": options,
            "word_id": word.id,
            "answer": str(word.korean_meaning),
        }

    elif q_type == "spelling":
        word_str = str(word.word)
        hint_text = f"{word_str[0]}...{word_str[-1]}" if len(word_str) > 2 else word_str[0] + "..."
        question = {
            "type": "spelling",
            "question": f"다음 뜻의 단어를 입력하세요:\n\"{word.korean_meaning}\"",
            "hint": hint_text,
            "word_id": word.id,
            "answer": word_str,
        }

    elif q_type == "dictation":
        question = {
            "type": "dictation",
            "audio_text": str(word.word),
            "audio_lang": word.language or "en",
            "question": "들려주는 단어를 입력하세요.",
            "hint": f"{str(word.word)[0]}..." if word.word else "",
            "word_id": word.id,
            "answer": str(word.word),
        }

    else:
        return _build_question(word, "word_to_meaning", all_words, consecutive_correct, consecutive_wrong)

    if hint:
        question["adaptive_hint"] = hint

    return question


@router.get("/api/quiz/batch/generate")
def generate_batch_quiz(
    count: int = Query(10, ge=5, le=30),
    quiz_type: Optional[str] = Query("mixed", description="meaning, word, fill_blank, listening, spelling, dictation, mixed"),
    language: Optional[str] = Query(None),
    consecutive_correct: int = Query(0, ge=0),
    consecutive_wrong: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Generate a batch quiz from existing word data (no AI needed)."""
    query = db.query(Word).filter(Word.korean_meaning != None)
    if language and language != "all":
        query = query.filter(Word.language == language)

    all_words = query.all()
    if len(all_words) < 4:
        raise HTTPException(status_code=400, detail="Need at least 4 words with meanings to generate a quiz")

    # Pick quiz words (prefer due/low-mastery words)
    due_words = [w for w in all_words if w.mastery_level is not None and w.mastery_level < 4]
    pool = due_words if len(due_words) >= count else all_words
    quiz_words = random.sample(pool, min(count, len(pool)))

    questions = []
    all_types = ["meaning_to_word", "word_to_meaning", "fill_blank"]
    extended_types = all_types + ["listening", "spelling", "dictation"]

    type_map = {
        "mixed": None,
        "meaning": "meaning_to_word",
        "word": "word_to_meaning",
        "fill_blank": "fill_blank",
        "listening": "listening",
        "spelling": "spelling",
        "dictation": "dictation",
    }

    for word in quiz_words:
        if quiz_type == "mixed":
            q_type = random.choice(all_types)
        elif quiz_type in type_map:
            q_type = type_map[quiz_type]
        else:
            q_type = random.choice(all_types)

        question = _build_question(word, q_type, all_words, consecutive_correct, consecutive_wrong)
        questions.append(question)

    return {
        "quiz_type": quiz_type,
        "total_questions": len(questions),
        "questions": questions
    }
