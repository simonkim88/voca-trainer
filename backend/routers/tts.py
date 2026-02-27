"""Text-to-Speech API routes."""

import logging

from fastapi import APIRouter, HTTPException

try:
    from ..dependencies import tts_service
    from ..schemas import TTSRequest
except ImportError:
    from dependencies import tts_service
    from schemas import TTSRequest

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tts"])


@router.post("/api/tts/story")
async def generate_story_audio(request: TTSRequest):
    try:
        voice = tts_service.get_voice_for_language(request.language)
        filename = await tts_service.generate_audio(request.text, voice)
        return {"audio_url": f"/static/audio/{filename}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/tts/generate")
async def generate_word_audio(request: TTSRequest):
    """Generate TTS audio for a single word/phrase (used by quiz)."""
    try:
        voice = tts_service.get_voice_for_language(request.language)
        filename = await tts_service.generate_audio(request.text, voice)
        return {"audio_url": f"/static/audio/{filename}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
