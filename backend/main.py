"""
FastAPI server for Vocabulary Trainer.
Provides REST API endpoints for vocabulary learning.
"""

import glob
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Add parent directory to path for imports when running directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from .database import engine, Base, SessionLocal
    from .models import Word
    from .language_utils import detect_language
    from .routers import words, upload, daily, quiz, review, settings, tts, gamification
except ImportError:
    from database import engine, Base, SessionLocal
    from models import Word
    from language_utils import detect_language
    from routers import words, upload, daily, quiz, review, settings, tts, gamification

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    # --- Startup ---
    logger.info("Starting Vocabulary Trainer server...")

    # Create tables
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized")

    # Runtime migration: add language column if missing
    try:
        from sqlalchemy import inspect as sa_inspect, text
        inspector = sa_inspect(engine)
        columns = [c['name'] for c in inspector.get_columns('words')]
        if 'language' not in columns:
            logger.info("Adding 'language' column to words table...")
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE words ADD COLUMN language VARCHAR"))
            # Populate existing words
            db = SessionLocal()
            try:
                words_without_lang = db.query(Word).filter(Word.language == None).all()
                for w in words_without_lang:
                    w.language = detect_language(w.word)
                db.commit()
                logger.info("Populated language for %d existing words", len(words_without_lang))
            finally:
                db.close()
    except Exception as e:
        logger.error("Database migration failed (non-fatal): %s", e)

    # Runtime migration: add FSRS columns if missing
    try:
        columns = [c['name'] for c in inspector.get_columns('words')]
        if 'fsrs_stability' not in columns:
            logger.info("Adding FSRS columns to words table...")
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE words ADD COLUMN fsrs_stability FLOAT"))
                conn.execute(text("ALTER TABLE words ADD COLUMN fsrs_difficulty FLOAT"))
                conn.execute(text("ALTER TABLE words ADD COLUMN fsrs_state INTEGER DEFAULT 0"))
                conn.execute(text("ALTER TABLE words ADD COLUMN fsrs_last_review DATETIME"))
            logger.info("FSRS columns added successfully")
    except Exception as e:
        logger.error("FSRS migration failed (non-fatal): %s", e)

    # TTS audio cleanup: delete files older than 1 hour
    tts_dir = os.path.join(os.path.dirname(__file__), "..", "frontend", "audio")
    if os.path.exists(tts_dir):
        removed = 0
        for f in glob.glob(os.path.join(tts_dir, "tts_*.mp3")):
            if time.time() - os.path.getmtime(f) > 3600:
                try:
                    os.remove(f)
                    removed += 1
                except OSError:
                    pass
        if removed:
            logger.info("Cleaned up %d old TTS audio files", removed)

    yield

    # --- Shutdown ---
    logger.info("Shutting down Vocabulary Trainer server")


app = FastAPI(
    title="Vocabulary Trainer API",
    description="AI-powered vocabulary learning system",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include routers
app.include_router(words.router)
app.include_router(upload.router)
app.include_router(daily.router)
app.include_router(quiz.router)
app.include_router(review.router)
app.include_router(settings.router)
app.include_router(tts.router)
app.include_router(gamification.router)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s %s: %s", request.method, request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "서버 내부 오류가 발생했습니다."}
    )


@app.get("/")
async def root():
    return {"message": "Vocabulary Trainer API", "version": "1.0.0"}


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


# Serve frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

    @app.get("/app")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_path, "index.html"))


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8080))
    host = os.getenv("HOST", "0.0.0.0")

    logger.info("=" * 60)
    logger.info("Starting Vocabulary Trainer Server")
    logger.info("=" * 60)
    logger.info("Host: %s", host)
    logger.info("Port: %d", port)
    logger.info("Frontend: http://localhost:%d/app", port)
    logger.info("API Docs: http://localhost:%d/docs", port)
    logger.info("=" * 60)

    uvicorn.run(app, host=host, port=port)
