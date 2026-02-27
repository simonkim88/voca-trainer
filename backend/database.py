"""
Database configuration and session management for Vocabulary Trainer.
Uses SQLite with SQLAlchemy async support.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

# Get the backend directory (where this file is located)
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
# Default database path in backend/data directory
DEFAULT_DB_PATH = os.path.join(BACKEND_DIR, "data", "vocabulary.db")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

# For SQLite, we need to handle the path correctly
if DATABASE_URL.startswith("sqlite"):
    # Create the data directory if it doesn't exist
    db_path = DATABASE_URL.replace("sqlite:///", "")
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    import logging as _logging
    _logging.getLogger(__name__).info("Using database at: %s", db_path)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Dependency for getting database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize the database tables."""
    from . import models  # Import models to register them
    Base.metadata.create_all(bind=engine)
