"""Settings and Obsidian export API routes."""

import json
import logging
import os

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from ..dependencies import gemini_service, obsidian_service, srs_scheduler, get_db
    from ..models import Word, AppSetting
    from ..schemas import ObsidianSettings
except ImportError:
    from dependencies import gemini_service, obsidian_service, srs_scheduler, get_db
    from models import Word, AppSetting
    from schemas import ObsidianSettings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["settings"])

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "settings.json")


@router.get("/api/settings/obsidian")
async def get_obsidian_settings():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, 'r') as f:
            return json.load(f)
    # Cross-platform default: use home directory
    home = os.path.expanduser("~")
    return {
        "vocab_path": os.path.join(home, "Obsidian", "Vocabulary"),
        "daily_path": os.path.join(home, "Obsidian", "Daily")
    }


@router.post("/api/settings/obsidian")
async def save_obsidian_settings(settings: ObsidianSettings):
    with open(SETTINGS_FILE, 'w') as f:
        json.dump(settings.dict(), f)
    return {"message": "Settings saved"}


@router.post("/api/export/obsidian/{word_id}")
async def export_to_obsidian(word_id: int, db: Session = Depends(get_db)):
    # 1. Get Settings
    if not os.path.exists(SETTINGS_FILE):
        home = os.path.expanduser("~")
        vocab_path = os.path.join(home, "Obsidian", "Vocabulary")
        daily_path = os.path.join(home, "Obsidian", "Daily")
    else:
        with open(SETTINGS_FILE, 'r') as f:
            settings = json.load(f)
            vocab_path = settings.get('vocab_path')
            daily_path = settings.get('daily_path')

    if not vocab_path or not daily_path:
        raise HTTPException(status_code=400, detail="Obsidian paths not set")

    # 2. Get Word Data
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    # 2.1 On-Demand Analysis Check
    if not word.korean_meaning or word.korean_meaning == "Analzying..." or word.korean_meaning == "Analysis Pending":
        try:
            logger.info("Triggering On-Demand Analysis for: %s", word.word)
            analysis = await gemini_service.analyze_word(word.word, context=word.original_sentence or "")

            word.korean_meaning = analysis.get('korean_meaning', '')
            word.pos = analysis.get('pos', 'Unknown')
            word.pronunciation = analysis.get('pronunciation', '')
            word.cefr_level = analysis.get('cefr_level', 'Unknown')
            word.etymology = analysis.get('etymology', '')

            if analysis.get('synonyms'):
                word.synonyms_list = json.dumps(analysis['synonyms'], ensure_ascii=False)

            if analysis.get('examples'):
                word.example_sentences = analysis['examples']

            db.commit()
            db.refresh(word)
            logger.info("On-Demand Analysis Complete")

        except Exception as e:
            logger.error("On-Demand Analysis Failed: %s", e)

    # Prepare data dict
    word_data = {
        "word": word.word,
        "korean_meaning": word.korean_meaning,
        "pos": word.pos,
        "pronunciation": word.pronunciation,
        "cefr_level": word.cefr_level,
        "source_document": word.source_document,
        "examples": word.example_sentences if word.example_sentences else (
            [{"sentence": word.original_sentence, "translation": ""}] if word.original_sentence else []
        )
    }

    # 3. Export
    try:
        result = obsidian_service.create_word_note(word_data, vocab_path, daily_path)
        return result
    except Exception as e:
        logger.error("Export Error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


class SRSSettingsRequest(BaseModel):
    algorithm: str  # "sm2" or "fsrs"


@router.get("/api/settings/srs")
def get_srs_settings(db: Session = Depends(get_db)):
    """Get current SRS algorithm setting."""
    setting = db.query(AppSetting).filter(AppSetting.key == "srs_algorithm").first()
    return {"algorithm": setting.value if setting else "sm2"}


@router.post("/api/settings/srs")
def set_srs_settings(req: SRSSettingsRequest, db: Session = Depends(get_db)):
    """Set SRS algorithm (sm2 or fsrs)."""
    if req.algorithm not in ("sm2", "fsrs"):
        raise HTTPException(status_code=400, detail="Algorithm must be 'sm2' or 'fsrs'")

    setting = db.query(AppSetting).filter(AppSetting.key == "srs_algorithm").first()
    if setting:
        setting.value = req.algorithm
    else:
        setting = AppSetting(key="srs_algorithm", value=req.algorithm)
        db.add(setting)
    db.commit()

    # Update the live scheduler instance
    srs_scheduler.set_algorithm(req.algorithm)

    return {"message": "SRS algorithm updated", "algorithm": req.algorithm}
