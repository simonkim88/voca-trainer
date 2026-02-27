import asyncio
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
from models import Word, Synonym, Collocation
from services import GeminiService

async def analyze_words_force_update():
    db = SessionLocal()
    gemini_service = GeminiService()
    
    try:
        # 타겟 단어: 뜻이 없거나 발음이 없는 경우
        words_to_analyze = db.query(Word).filter(
            (Word.korean_meaning == None) | 
            (Word.korean_meaning == "") |
            (Word.pronunciation == None) |
            (Word.pronunciation == "")
        ).all()
        
        print(f"Found {len(words_to_analyze)} words needing update.")
        
        for i, word in enumerate(words_to_analyze):
            print(f"[{i+1}/{len(words_to_analyze)}] Updating: {word.word}...")
            
            try:
                # AI 분석
                analysis = await gemini_service.analyze_word(
                    word.word,
                    context=word.original_sentence or ""
                )
                
                # Update fields (overwrite)
                if analysis.get('korean_meaning'):
                    word.korean_meaning = analysis['korean_meaning']
                if analysis.get('etymology'):
                    word.etymology = analysis['etymology']
                if analysis.get('pronunciation'):
                    word.pronunciation = analysis['pronunciation']
                
                # JSON fields update
                if analysis.get('synonyms'):
                    word.synonyms_list = analysis['synonyms']
                
                if analysis.get('example_sentences'):
                    word.example_sentences = analysis['example_sentences']
                
                # Add relationships (중복 방지 로직 필요하나 간단히 추가. 에러나면 넘어감)
                try:
                    for syn_data in analysis.get('synonyms', []):
                        # check duplication roughly
                        exists = db.query(Synonym).filter(
                            Synonym.word_id == word.id, 
                            Synonym.synonym == syn_data.get('word', '')
                        ).first()
                        if not exists:
                            synonym = Synonym(
                                word_id=word.id,
                                synonym=syn_data.get('word', ''),
                                nuance=syn_data.get('nuance', '')
                            )
                            db.add(synonym)
                except:
                    pass
                
                db.commit()
                print(f"  -> Updated: {word.korean_meaning}, {word.pronunciation}")
                
            except Exception as e:
                print(f"  -> Failed: {e}")
                db.rollback()
            
            # Rate Limit 방지를 위한 딜레이
            import time
            time.sleep(2)
                
    except Exception as e:
        print(f"Critical Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(analyze_words_force_update())
