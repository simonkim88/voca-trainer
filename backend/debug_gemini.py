import asyncio
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services import GeminiService

async def test_single_word():
    gemini = GeminiService()
    print("Analyzing 'ephemeral'...")
    try:
        result = await gemini.analyze_word("ephemeral")
        with open("result.txt", "w", encoding="utf-8") as f:
            f.write(str(result))
    except Exception as e:
        with open("result.txt", "w", encoding="utf-8") as f:
            f.write(f"Error: {e}")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(test_single_word())
