"""
Google Gemini AI service for vocabulary analysis and story generation.
"""

import logging
import os
import re
import json
import asyncio
import threading
from typing import List, Dict, Optional
from dotenv import load_dotenv
from cachetools import TTLCache

logger = logging.getLogger(__name__)

load_dotenv()


class GeminiService:
    """
    Handles AI-powered vocabulary analysis using Google Gemini.
    Generates stories, etymologies, synonyms, and translations.
    """
    
    _CACHE_TTL = 86400  # 24 hours

    def __init__(self):
        self._model = None
        self._model_lock = threading.Lock()
        self._api_key = os.getenv("GOOGLE_API_KEY")
        self._analyze_cache = TTLCache(maxsize=500, ttl=self._CACHE_TTL)
        self._cache_lock = threading.Lock()

    def _get_model(self):
        """Lazy load Gemini model (thread-safe double-check locking)."""
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    try:
                        import google.generativeai as genai

                        if not self._api_key:
                            raise ValueError("GOOGLE_API_KEY not set in environment variables")

                        genai.configure(api_key=self._api_key)
                        self._model = genai.GenerativeModel('gemini-2.0-flash')

                    except ImportError:
                        raise ImportError(
                            "google-generativeai is required. "
                            "Install with: pip install google-generativeai"
                        )

        return self._model
    
    async def analyze_word(self, word: str, context: str = "") -> Dict:
        """
        Analyze a word using Gemini AI.
        
        Args:
            word: The word to analyze
            context: Optional sentence context
            
        Returns:
            Dictionary with etymology, synonyms, collocations, and Korean meaning
        """
        # Check cache first (thread-safe)
        cache_key = (word, context)
        with self._cache_lock:
            cached = self._analyze_cache.get(cache_key)
            if cached is not None:
                logger.debug("Cache hit for word: %s", word)
                return cached

        model = self._get_model()
        
        # Determine pronunciation format based on language
        pronunciation_instruction = "/IPA pronunciation/ (Standard IPA, Mandatory)"
        if re.search(r'[ぁ-んァ-ン\u4e00-\u9fff]', word):
             pronunciation_instruction = "Hiragana (Reading/Furigana) (e.g. わたし, にほんご)"

        prompt = f"""Analyze the English word "{word}" and provide the following information in JSON format:

Word: {word}
{f'Context: "{context}"' if context else ''}

Please respond with a valid JSON object containing:
{{
    "korean_meaning": "한국어 뜻 (가장 정확한 번역, 필수)",
    "pronunciation": "{pronunciation_instruction}",
    "etymology": "어원 설명 (영어로)",
    "synonyms": [
        {{"word": "synonym1", "nuance": "뉘앙스 차이 설명 (한국어)"}},
        {{"word": "synonym2", "nuance": "뉘앙스 차이 설명 (한국어)"}}
    ],
    "collocations": [
        {{"phrase": "collocation 1", "example": "예문"}},
        {{"phrase": "collocation 2", "example": "예문"}},
        {{"phrase": "collocation 3", "example": "예문"}}
    ],
    "example_sentences": [
        "This word is used in this typical sentence.",
        "Here is another common usage example.",
        "A third example showing natural usage."
    ],
    "usage_note": "사용 시 주의할 점이나 뉘앙스 (한국어)"
}}

Important: Respond ONLY with the JSON object, no additional text."""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            # Try to parse JSON from response
            # Clean up response if needed
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            result = json.loads(text.strip())
            with self._cache_lock:
                self._analyze_cache[cache_key] = result
            return result
            
        except Exception as e:
            logger.error("Error analyzing word '%s': %s", word, e)
            return {
                "korean_meaning": "",
                "etymology": "",
                "synonyms": [],
                "collocations": [],
                "usage_note": "",
                "error": str(e)
            }
    
    async def generate_story(self, words: List[str], theme: str = "general") -> str:
        """
        Generate a story incorporating all given words.
        
        Args:
            words: List of words to include in the story
            theme: Optional theme for the story
            
        Returns:
            Generated story text
        """
        model = self._get_model()
        
        words_str = ", ".join(words)
        
        prompt = f"""Create a short, engaging story (approx. 150-200 words) that naturally incorporates ALL of the following vocabulary words:

Words to include: {words_str}

Requirements:
1.  **Integrated Story**: Create ONE continuous, interesting story that includes all 7 words.
2.  **Contextual Meaning**: Use synonyms or explanatory phrases immediately after or near the target word.
    *   Example: "Alex was **progeny** <span style="color:#00B894">(offspring)</span> of..."
3.  **Styling**:
    *   **Target Words**: Mark with `<b style="color:#6C5CE7">word</b>`.
    *   **Synonyms/Meanings**: Mark with `<span style="color:#00B894">(synonym)</span>`.
4.  **Simplicity**: Aside from the target words, use simple, easy-to-understand English (A2/B1 level).
5.  **Length**: Keep it concise (150-200 words).

Theme: {theme}

After the story, provide:
1.  **Korean Summary**: A brief summary in Korean (2-3 sentences).
2.  **Key Expressions**: A list of key phrases from the story.

Write the story in HTML format. **IMPORTANT: Do NOT use markdown code blocks (like ```html). Return ONLY the raw HTML content.**"""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            # Clean up markdown code blocks if present
            if text.startswith("```html"):
                text = text[7:]
            elif text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            return text.strip()
        except Exception as e:
            return f"Story generation failed: {str(e)}"
    
    async def generate_quiz(self, word: str, word_data: Dict) -> Dict:
        """
        Generate quiz questions for a word.
        
        Args:
            word: The target word
            word_data: Dictionary with word information (meaning, synonyms, etc.)
            
        Returns:
            Dictionary with quiz questions
        """
        model = self._get_model()
        
        prompt = f"""Create quiz questions for the vocabulary word "{word}".

Word information:
- Korean meaning: {word_data.get('korean_meaning', 'N/A')}
- Example: {word_data.get('original_sentence', 'N/A')}

Generate 3 different types of quiz questions in JSON format:

{{
    "fill_in_blank": {{
        "sentence": "A sentence with _____ where the word should go",
        "answer": "{word}",
        "hint": "첫 글자 힌트 또는 의미 힌트"
    }},
    "multiple_choice": {{
        "question": "What does '{word}' mean?",
        "options": ["option1", "option2", "option3", "option4"],
        "correct_index": 0,
        "explanation": "정답 설명 (한국어)"
    }},
    "synonym_match": {{
        "question": "Which word is closest in meaning to '{word}'?",
        "options": ["synonym", "wrong1", "wrong2", "wrong3"],
        "correct_index": 0
    }}
}}

Respond ONLY with the JSON object."""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            return json.loads(text.strip())
            
        except Exception as e:
            return {"error": str(e)}
    
    async def translate_and_explain(self, sentence: str) -> Dict:
        """
        Translate a sentence and explain its vocabulary.
        
        Args:
            sentence: English sentence to translate
            
        Returns:
            Dictionary with translation and vocabulary notes
        """
        model = self._get_model()
        
        prompt = f"""Translate and analyze this English sentence:

"{sentence}"

Provide the response in JSON format:
{{
    "translation": "한국어 번역",
    "vocabulary_notes": [
        {{"word": "difficult word 1", "meaning": "뜻", "note": "학습 포인트"}},
        {{"word": "difficult word 2", "meaning": "뜻", "note": "학습 포인트"}}
    ],
    "grammar_points": ["문법 포인트 1", "문법 포인트 2"]
}}

Respond ONLY with the JSON object."""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            
            
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            return json.loads(text.strip())
            
        except Exception as e:
            return {"error": str(e)}
    
    def analyze_word_sync(self, word: str, context: str = "") -> Dict:
        """Synchronous version of analyze_word."""
        
        return asyncio.run(self.analyze_word(word, context))
    
    async def suggest_word_groupings(
        self, 
        words: List[Dict], 
        group_size: int = 7,
        num_suggestions: int = 3
    ) -> Dict:
        """
        Use AI to suggest optimal word groupings for story generation.
        
        Args:
            words: List of word dictionaries with 'word' and optionally 'korean_meaning'
            group_size: Number of words per group (default: 7)
            num_suggestions: Number of alternative group suggestions
            
        Returns:
            Dictionary with suggested groups and rationale
        """
        model = self._get_model()
        
        # Format words for the prompt
        words_list = []
        for w in words:
            if isinstance(w, dict):
                word_str = w.get('word', str(w))
                meaning = w.get('korean_meaning', '')
                if meaning:
                    words_list.append(f"{word_str} ({meaning})")
                else:
                    words_list.append(word_str)
            else:
                words_list.append(str(w))
        
        words_str = ", ".join(words_list)
        
        prompt = f"""You are a vocabulary learning assistant. Given a list of English vocabulary words, 
create {num_suggestions} different suggested groupings of exactly {group_size} words each.

Words available: {words_str}

For each group, select words that would work well together for creating an engaging, memorable story.
Consider:
1. Thematic connections (e.g., workplace, emotions, nature)
2. Etymology connections (shared Latin/Greek roots)
3. Semantic relationships (synonyms, antonyms, related concepts)
4. Story potential (words that could naturally appear together in narratives)

Respond in JSON format:
{{
    "suggestions": [
        {{
            "group_number": 1,
            "words": ["word1", "word2", "word3", "word4", "word5", "word6", "word7"],
            "theme": "그룹의 테마 (한국어)",
            "rationale": "이 단어들이 함께 묶인 이유 설명 (한국어, 2-3문장)",
            "story_hint": "이 단어들로 만들 수 있는 스토리 아이디어 (한국어, 1문장)"
        }},
        {{
            "group_number": 2,
            "words": ["word1", "word2", ...],
            "theme": "...",
            "rationale": "...",
            "story_hint": "..."
        }},
        {{
            "group_number": 3,
            "words": ["word1", "word2", ...],
            "theme": "...",
            "rationale": "...",
            "story_hint": "..."
        }}
    ]
}}

Important: 
- Each group must have exactly {group_size} words
- Use only words from the provided list
- Respond ONLY with the JSON object, no additional text"""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            
            
            # Clean up response
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            result = json.loads(text.strip())
            return result
            
        except Exception as e:
            return {
                "suggestions": [],
                "error": str(e)
            }
    
    def suggest_word_groupings_sync(
        self, 
        words: List[Dict], 
        group_size: int = 7,
        num_suggestions: int = 3
    ) -> Dict:
        """Synchronous version of suggest_word_groupings."""
        
        return asyncio.run(self.suggest_word_groupings(words, group_size, num_suggestions))

    def generate_story_sync(self, words: List[str], theme: str = "general") -> str:
        """Synchronous version of generate_story."""
        
        return asyncio.run(self.generate_story(words, theme))

    async def filter_jlpt_n1_words(self, words: List[str]) -> List[str]:
        """
        Filter a list of words to return only JLPT N1 level words using a local whitelist.
        
        Args:
            words: List of words to check
            
        Returns:
            List of words that are found in the N1 whitelist
        """
        # Load N1 vocabulary list
        n1_vocab_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'n1_vocab.json')
        
        try:
            
            if not os.path.exists(n1_vocab_path):
                logger.warning("N1 vocabulary file not found at %s", n1_vocab_path)
                return []
                
            with open(n1_vocab_path, 'r', encoding='utf-8') as f:
                n1_whitelist = set(json.load(f))
                
            # Filter words
            # Check exact match
            filtered_words = [w for w in words if w in n1_whitelist]
            
            return filtered_words
            
        except Exception as e:
            logger.error("Error filtering N1 words: %s", e)
            return []

    def filter_jlpt_n1_words_sync(self, words: List[str]) -> List[str]:
        """Synchronous version of filter_jlpt_n1_words."""
        
        return asyncio.run(self.filter_jlpt_n1_words(words))
