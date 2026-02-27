from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from backend.models import Word

# Use absolute path to the database
DATABASE_URL = "sqlite:///d:/Programing/Vocabulary Trainer/data/vocabulary.db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

try:
    sources = db.query(Word.source_document, func.count(Word.id)).group_by(Word.source_document).all()

    print("--- Source Documents found in DB ---")
    if not sources:
        print("No sources found (all null or empty)")
    else:
        for source, count in sources:
            print(f"Source: '{source}', Count: {count}")
except Exception as e:
    print(f"Error: {e}")
finally:
    db.close()
