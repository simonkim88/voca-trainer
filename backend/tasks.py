"""Background tasks for asynchronous vocabulary processing."""

import logging
from typing import List

try:
    from .dependencies import gemini_service
    from .models import Collocation, Synonym, Word
except ImportError:
    from dependencies import gemini_service
    from models import Collocation, Synonym, Word

logger = logging.getLogger(__name__)


async def analyze_document_words(word_ids: List[int]) -> None:
    """Background task to analyze words extracted from a document."""
    try:
        from .database import SessionLocal
    except ImportError:
        from database import SessionLocal

    db = SessionLocal()
    try:
        logger.info('Starting background analysis for %d words', len(word_ids))

        for word_id in word_ids:
            try:
                word = db.query(Word).filter(Word.id == word_id).first()
                if not word or word.korean_meaning:
                    continue

                logger.info('Analyzing word: %s', word.word)
                analysis = await gemini_service.analyze_word(
                    word.word,
                    context=word.original_sentence or '',
                )

                if analysis.get('korean_meaning'):
                    word.korean_meaning = analysis['korean_meaning']
                if analysis.get('etymology'):
                    word.etymology = analysis['etymology']
                if analysis.get('pronunciation'):
                    word.pronunciation = analysis['pronunciation']
                if analysis.get('synonyms'):
                    word.synonyms_list = analysis['synonyms']
                if analysis.get('example_sentences'):
                    word.example_sentences = analysis['example_sentences']

                for syn_data in analysis.get('synonyms', []):
                    synonym = Synonym(
                        word_id=word.id,
                        synonym=syn_data.get('word', ''),
                        nuance=syn_data.get('nuance', ''),
                    )
                    db.add(synonym)

                for coll_data in analysis.get('collocations', []):
                    collocation = Collocation(
                        word_id=word.id,
                        collocation=coll_data.get('phrase', ''),
                        example_sentence=coll_data.get('example', ''),
                    )
                    db.add(collocation)

                db.commit()
            except Exception:
                logger.exception('Error analyzing word_id=%s', word_id)
                continue

        logger.info('Background analysis completed')
    finally:
        db.close()
