import asyncio
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
from models import Word, Synonym, Collocation
from services import GeminiService

async def analyze_all_pending_words():
    db = SessionLocal()
    gemini_service = GeminiService()
    
    try:
        # DB에서 한국어 뜻이 없는 단어들 조회
        words_to_analyze = db.query(Word).filter(
            (Word.korean_meaning == None) | (Word.korean_meaning == "")
        ).all()
        
        print(f"Found {len(words_to_analyze)} words needing analysis.")
        
        for i, word in enumerate(words_to_analyze):
            print(f"[{i+1}/{len(words_to_analyze)}] Analyzing: {word.word}...")
            
            try:
                # AI 분석
                analysis = await gemini_service.analyze_word(
                    word.word,
                    context=word.original_sentence or ""
                )
                
                # Update word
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
                
                # Add relationships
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
                print(f"  -> Done.")
                
            except Exception as e:
                print(f"  -> Failed: {e}")
                db.rollback()
                
    except Exception as e:
        print(f"Critical Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(analyze_all_pending_words())
