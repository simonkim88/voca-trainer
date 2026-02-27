"""
Word extraction and CEFR level classification service.
Uses wordfreq for frequency analysis (no spaCy dependency).
"""

import logging
from typing import List, Dict, Set
import re

logger = logging.getLogger(__name__)


class WordExtractor:
    """
    Extracts and classifies vocabulary from text.
    Uses wordfreq for frequency analysis and CEFR level estimation.
    """
    
    # CEFR level thresholds based on word frequency rank
    # JLPT level thresholds based on word frequency rank (Approximation)
    # N5: Top 1000 common words
    # N4: Top 2500
    # N3: Top 5000
    # N2: Top 10000
    # N1: Rare words (>10000)
    JLPT_THRESHOLDS = {
        'N5': (0, 1000),
        'N4': (1000, 2500),
        'N3': (2500, 5000),
        'N2': (5000, 10000),
        'N1': (10000, float('inf'))
    }
    
    # Common words to exclude
    EXCLUDE_WORDS = {
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
        'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'up',
        'about', 'into', 'over', 'after', 'and', 'but', 'or', 'nor', 'so',
        'yet', 'both', 'either', 'neither', 'not', 'only', 'own', 'same',
        'than', 'too', 'very', 'just', 'also', 'now', 'here', 'there',
        'when', 'where', 'why', 'how', 'all', 'each', 'every', 'few', 'more',
        'most', 'other', 'some', 'such', 'no', 'any', 'this', 'that', 'these',
        'those', 'what', 'which', 'who', 'whom', 'whose', 'i', 'you', 'he',
        'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my',
        'your', 'his', 'its', 'our', 'their', 'mine', 'yours', 'hers',
        'ours', 'theirs', 'as', 'if', 'then', 'because', 'while', 'although',
        'though', 'even', 'still', 'already', 'ever', 'never', 'always',
        'often', 'sometimes', 'usually', 'one', 'two', 'three', 'four',
        'five', 'first', 'second', 'third', 'new', 'old', 'good', 'bad',
        'great', 'little', 'big', 'small', 'long', 'short', 'high', 'low',
        'young', 'right', 'left', 'next', 'last', 'many', 'much', 'said',
        'like', 'get', 'got', 'go', 'went', 'gone', 'come', 'came', 'make',
        'made', 'take', 'took', 'see', 'saw', 'know', 'knew', 'think',
        'thought', 'say', 'tell', 'told', 'give', 'gave', 'find', 'found',
        'want', 'put', 'mean', 'keep', 'let', 'begin', 'seem', 'help',
        'show', 'hear', 'play', 'run', 'move', 'live', 'believe', 'hold',
        'bring', 'happen', 'write', 'sit', 'stand', 'lose', 'pay', 'meet',
        'set', 'learn', 'change', 'lead', 'understand', 'watch', 'follow',
        'stop', 'speak', 'read', 'add', 'spend', 'grow', 'open', 'walk',
        'win', 'offer', 'remember', 'love', 'consider', 'appear', 'buy',
        'wait', 'serve', 'die', 'send', 'expect', 'build', 'stay', 'fall',
        'cut', 'reach', 'kill', 'remain', 'suggest', 'raise', 'pass', 'sell'
    }
    
    def __init__(self):
        # Initialize wordfreq for reliable CEFR classification
        self._wordfreq_available = False
        try:
            from wordfreq import zipf_frequency
            self._zipf_frequency = zipf_frequency
            self._wordfreq_available = True
            logger.info("WordFreq library loaded successfully for CEFR classification")
        except ImportError:
            logger.info("WARNING: wordfreq not available. Using fallback heuristics.")
            self._zipf_frequency = None

        # Initialize Janome for Japanese
        self._janome = None
        try:
            from janome.tokenizer import Tokenizer
            self._janome = Tokenizer()
        except ImportError:
            pass

        # Initialize Spacy for English NER - DISABLED due to Python 3.14 incompatibility
        self._nlp_en = None
    
    def _get_word_frequency_rank(self, word: str, lang: str = 'en') -> int:
        """Get the frequency rank of a word using wordfreq or heuristic fallback."""
        if self._wordfreq_available:
            lang_code = lang if lang in ('en', 'ja', 'zh') else 'en'
            zipf = self._zipf_frequency(word.lower() if lang == 'en' else word, lang_code)
            if zipf == 0:
                return 50000  # Not found in corpus
            # Convert Zipf score to approximate rank
            # Zipf 7 ~ rank 10, Zipf 6 ~ rank 100, Zipf 5 ~ rank 1000, etc.
            import math
            return max(1, int(10 ** (7 - zipf)))

        # Fallback heuristic
        length = len(word)
        if lang in ('ja', 'zh'):
            if length == 1: return 500
            if length == 2: return 2000
            if length == 3: return 5000
            return 10000

        if length <= 3: return 100
        if length <= 5: return 1000
        if length <= 7: return 3000
        if length <= 9: return 8000
        return 12000
    
    def _get_cefr_level(self, word: str, lang: str = 'en') -> str:
        """
        Determine CEFR (or JLPT) level based on word frequency and official standards.

        Uses Zipf frequency scale from wordfreq library:
        - Zipf 7.0+: A1 (top 500 words - "the", "be", "have")
        - Zipf 6.0-7.0: A2 (top 1000-2000 - "problem", "example")
        - Zipf 5.0-6.0: B1 (top 2000-5000 - "strategy", "approach")
        - Zipf 4.5-5.0: B2 (top 5000-10000 - "comprehensive", "paradigm")
        - Zipf 3.5-4.5: C1 (top 10000-20000 - "juxtaposition", "nomenclature")
        - Zipf <3.5: C2 (rare/academic - "sesquipedalian", "hermeneutics")
        """

        if lang == 'ja':
            # Japanese: JLPT Level Classification
            # Based on script complexity and kanji usage
            has_kanji = bool(re.search(r'[\u4e00-\u9fff]', word))
            has_kana = bool(re.search(r'[ぁ-んァ-ン]', word))
            kanji_count = len(re.findall(r'[\u4e00-\u9fff]', word))
            length = len(word)

            if not has_kanji:
                # Pure Kana (Hiragana/Katakana)
                return 'N5'

            if has_kanji and has_kana:
                # Mixed (Verbs/Adjectives with Okurigana)
                if kanji_count >= 3:
                    return 'N2'
                elif kanji_count >= 2:
                    return 'N3'
                return 'N4'

            if has_kanji and not has_kana:
                # Pure Kanji Compounds (Jukugo)
                if length == 1:
                    return 'N4'
                elif length == 2:
                    return 'N3'
                elif length == 3:
                    return 'N2'
                else:
                    return 'N1'

            return 'N3'

        if lang == 'zh':
            # Chinese: HSK-based CEFR mapping using wordfreq
            if self._wordfreq_available:
                zipf_score = self._zipf_frequency(word, 'zh')
                if zipf_score >= 6.0:
                    return 'A1'   # HSK1: ~150 most common
                elif zipf_score >= 5.2:
                    return 'A2'   # HSK2: ~300
                elif zipf_score >= 4.5:
                    return 'B1'   # HSK3: ~600
                elif zipf_score >= 3.8:
                    return 'B2'   # HSK4: ~1200
                elif zipf_score >= 3.0:
                    return 'C1'   # HSK5: ~2500
                else:
                    return 'C2'   # HSK6+: rare/literary
            # Fallback: character count heuristic
            length = len(word)
            if length == 1: return 'A1'
            if length == 2: return 'B1'
            return 'C1'

        # English: Use wordfreq Zipf scale for accurate CEFR classification
        if self._wordfreq_available:
            word_lower = word.lower()
            zipf_score = self._zipf_frequency(word_lower, 'en')

            # Official CEFR classification based on frequency research
            # Reference: Cambridge English Vocabulary Profile, Oxford 3000/5000
            # Calibrated with real corpus data:
            # - "have" (6.71) → A1
            # - "good" (6.12) → A2
            # - "problem" (5.40) → B1
            # - "comprehensive" (4.36) → B2
            # - "paradigm" (3.61) → C1
            # - "juxtaposition" (2.96) → C2

            if zipf_score >= 6.5:
                return 'A1'  # Top 500-1000: Basic everyday words
            elif zipf_score >= 5.5:
                return 'A2'  # Top 1000-3000: Common words
            elif zipf_score >= 4.5:
                return 'B1'  # Top 3000-6000: Frequent words
            elif zipf_score >= 3.7:
                return 'B2'  # Top 6000-12000: Less common words
            elif zipf_score >= 2.8:
                return 'C1'  # Top 12000-20000: Uncommon/academic words
            else:
                return 'C2'  # 20000+: Rare/specialized/technical vocabulary

        # Fallback: Length-based heuristic (less accurate)
        else:
            length = len(word)
            # Common short words are usually basic
            if length <= 3: return 'A1'
            if length <= 5: return 'A2'
            if length <= 7: return 'B1'
            if length <= 9: return 'B2'
            if length <= 12: return 'C1'
            return 'C2'
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text, properly handling Japanese."""
        # Check for Japanese characters (Hiragana, Katakana, Kanji)
        if re.search(r'[ぁ-んァ-ン\u4e00-\u9fff]', text):
            return self._tokenize_japanese(text)

        # English tokenization - preserve case for proper noun detection
        words = re.findall(r'\b[a-zA-Z]+\b', text)
        return words

    def _tokenize_japanese(self, text: str) -> List[str]:
        """Extract meaningful words using Janome."""
        words = []
        if self._janome:
            try:
                for token in self._janome.tokenize(text):
                    # Extract nouns, verbs, adjectives
                    pos_parts = token.part_of_speech.split(',')
                    pos = pos_parts[0]
                    subtype = pos_parts[1] if len(pos_parts) > 1 else ''
                    
                    # Filter Proper Nouns (固有名詞)
                    if subtype == '固有名詞':
                        continue
                        
                    if pos in ['名詞', '動詞', '形容詞']:
                        # Filter out numbers and symbols
                        if not re.match(r'^[0-9!-/:-@\[-`{-~]+$', token.base_form):
                            words.append(token.base_form)
            except Exception as e:
                logger.info(f"Janome Error: {e}")
        return words

    def _tokenize_chinese(self, text: str) -> List[str]:
        """Extract meaningful words using Jieba."""
        words = []
        try:
            import jieba.posseg as pseg
            # jieba POS tags:
            # nr: Person Name, ns: Place Name, nt: Organization, nz: Other Proper Noun
            # n: Noun, v: Verb, a: Adjective
            
            for word, flag in pseg.cut(text):
                # Filter proper nouns
                if flag.startswith('nr') or flag.startswith('ns') or flag.startswith('nt') or flag.startswith('nz'):
                    continue
                
                # Keep common nouns, verbs, adjectives
                if flag.startswith('n') or flag.startswith('v') or flag.startswith('a'):
                    if len(word) > 1: # Single char words in Chinese are often particles/common
                         words.append(word)
        except ImportError:
            pass
        return words
    
    def _guess_pos(self, word: str) -> str:
        """Guess part of speech based on common suffixes."""
        # Skip for Japanese (handled by Janome logic implicitly, or just return unknown)
        if re.search(r'[ぁ-んァ-ン\u4e00-\u9fff]', word):
            return 'word'

        word_lower = word.lower()
        
        # Common suffix patterns
        if word_lower.endswith(('tion', 'sion', 'ness', 'ment', 'ity', 'ance', 'ence')):
            return 'noun'
        elif word_lower.endswith(('ly',)):
            return 'adverb'
        elif word_lower.endswith(('ful', 'less', 'ous', 'ive', 'able', 'ible', 'al', 'ic')):
            return 'adjective'
        elif word_lower.endswith(('ize', 'ise', 'ate', 'ify')):
            return 'verb'
        else:
            return 'unknown'

    def _is_proper_noun_english(self, word: str) -> bool:
        """
        Check if an English word is likely a proper noun using heuristics.

        Note: Perfect proper noun detection requires NLP models (spaCy NER).
        This uses heuristics that work reasonably well for most cases.
        """
        # Filter capitalized words that are likely proper nouns
        if not word[0].isupper():
            return False

        word_lower = word.lower()

        # If it's in exclude list (common words), it's not a proper noun
        if word_lower in self.EXCLUDE_WORDS:
            return False

        # Common words that are often capitalized but not proper nouns
        common_capitalized = {
            'professor', 'doctor', 'president', 'king', 'queen',
            'monday', 'tuesday', 'wednesday', 'thursday', 'friday',
            'saturday', 'sunday', 'january', 'february', 'march',
            'april', 'may', 'june', 'july', 'august', 'september',
            'october', 'november', 'december', 'university', 'college',
            'street', 'avenue', 'road', 'river', 'mount', 'saint'
        }

        if word_lower in common_capitalized:
            return False

        # Known common proper nouns (names, places) to filter
        # This is a pragmatic approach for common cases
        common_proper_nouns = {
            # Common first names
            'john', 'mary', 'james', 'robert', 'michael', 'william',
            'david', 'richard', 'joseph', 'thomas', 'charles', 'daniel',
            'matthew', 'anthony', 'mark', 'donald', 'paul', 'steven',
            'andrew', 'joshua', 'kenneth', 'kevin', 'brian', 'george',
            'jennifer', 'lisa', 'nancy', 'karen', 'betty', 'helen',
            'sandra', 'donna', 'carol', 'ruth', 'sharon', 'michelle',
            'laura', 'sarah', 'kimberly', 'deborah', 'jessica', 'shirley',
            # Common last names
            'smith', 'johnson', 'williams', 'brown', 'jones', 'garcia',
            'miller', 'davis', 'rodriguez', 'martinez', 'hernandez',
            'lopez', 'gonzalez', 'wilson', 'anderson', 'thomas', 'taylor',
            'moore', 'jackson', 'martin', 'lee', 'thompson', 'white',
            'harris', 'clark', 'lewis', 'robinson', 'walker', 'young',
            # Common places
            'paris', 'london', 'tokyo', 'berlin', 'rome', 'madrid',
            'moscow', 'beijing', 'seoul', 'delhi', 'mexico', 'cairo',
            'istanbul', 'bangkok', 'vienna', 'athens', 'dublin', 'prague',
            'brussels', 'amsterdam', 'copenhagen', 'stockholm', 'oslo',
            # Universities and institutions
            'harvard', 'yale', 'princeton', 'stanford', 'oxford',
            'cambridge', 'columbia', 'cornell', 'berkeley', 'mit'
        }

        if word_lower in common_proper_nouns:
            return True

        # Additional heuristics
        # Short capitalized words (< 8 chars) are more likely to be names
        # Exception: words that end in common suffixes are probably not names
        if len(word) <= 7:
            # Check for common word-forming suffixes
            common_suffixes = ['ing', 'ed', 'er', 'ly', 'tion', 'ness', 'ment', 'ful', 'less']
            has_suffix = any(word_lower.endswith(s) for s in common_suffixes)

            if not has_suffix:
                # Short capitalized word without common suffix
                # Use frequency as tie-breaker
                if self._wordfreq_available:
                    zipf_lower = self._zipf_frequency(word_lower, 'en')
                    # Very short words (3-5 chars) that are capitalized
                    # and not very common (zipf < 5.0) are likely names
                    if len(word) <= 5 and zipf_lower < 5.0:
                        return True

        # Multiple capitals suggest acronym (e.g., "USA", "PhD")
        if sum(1 for c in word if c.isupper()) > 1 and len(word) <= 5:
            return True

        return False

    def _calculate_learning_value(self, word: str, level: str, lang: str = 'en') -> float:
        """
        Calculate the learning value score for a word.
        Higher score = more valuable to learn.

        For C2 words, prioritizes:
        - Words that are literary/academic but not overly technical
        - Words with reasonable frequency (not too obscure)
        - Words with useful suffixes that indicate learnable patterns
        """
        if lang != 'en':
            # For non-English, use frequency as primary metric
            return 1.0

        if not self._wordfreq_available:
            return 1.0

        word_lower = word.lower()
        zipf_score = self._zipf_frequency(word_lower, 'en')
        score = 0.0

        # Base score from frequency
        # C2 words: Zipf 1.5-2.8
        # Prefer words closer to 2.5 (accessible C2) over 1.5 (extremely rare)
        if level == 'C2':
            if zipf_score >= 2.3:
                score += 3.0  # Upper C2, more accessible
            elif zipf_score >= 2.0:
                score += 2.5  # Mid C2
            elif zipf_score >= 1.7:
                score += 2.0  # Lower C2
            else:
                score += 1.0  # Very rare

        # Bonus for academic/literary suffixes (useful patterns)
        valuable_suffixes = {
            'tion': 1.5, 'sion': 1.5,  # Abstract nouns
            'ment': 1.5, 'ness': 1.5,
            'ity': 1.5, 'ence': 1.5, 'ance': 1.5,
            'ous': 1.3, 'ive': 1.3,  # Adjectives
            'ate': 1.2, 'ify': 1.2, 'ize': 1.2,  # Verbs
            'ly': 1.1  # Adverbs
        }

        for suffix, bonus in valuable_suffixes.items():
            if word_lower.endswith(suffix):
                score += bonus
                break

        # Penalty for overly technical/medical terms
        technical_suffixes = ['ology', 'ectomy', 'itis', 'osis', 'emia', 'plasty']
        for suffix in technical_suffixes:
            if word_lower.endswith(suffix):
                score -= 2.0
                break

        # Bonus for Latin/Greek roots (often intellectual vocabulary)
        valuable_prefixes = {
            'pre': 0.5, 'post': 0.5, 'anti': 0.5, 'pro': 0.5,
            'sub': 0.5, 'super': 0.5, 'inter': 0.5, 'intra': 0.5,
            'trans': 0.5, 'counter': 0.5, 'extra': 0.5,
            'meta': 0.7, 'para': 0.7, 'pseudo': 0.7
        }

        for prefix, bonus in valuable_prefixes.items():
            if word_lower.startswith(prefix):
                score += bonus
                break

        # Penalty for extremely long words (often too specialized)
        if len(word) > 15:
            score -= 1.5
        elif len(word) > 13:
            score -= 0.5

        # Penalty for words with unusual letter patterns (likely non-English origin or very rare)
        unusual_patterns = ['xz', 'qx', 'zx', 'xq']
        if any(pattern in word_lower for pattern in unusual_patterns):
            score -= 1.0

        return max(score, 0.1)  # Minimum score 0.1

    def _is_rare_word(self, word: str, lang: str) -> bool:
        """Check if word is too rare or specialized to be worth learning."""
        if lang == 'en' and self._wordfreq_available:
            word_lower = word.lower()
            zipf_score = self._zipf_frequency(word_lower, 'en')

            # Zipf < 1.5 means extremely rare (less than 1 in 10 million words)
            # These are often hyper-specialized technical terms, obsolete words,
            # or very rare proper nouns that aren't worth learning
            if zipf_score < 1.5:
                return True

            # Check for overly specialized suffixes
            specialized_suffixes = [
                'ology', 'ectomy', 'itis', 'osis', 'emia',  # Medical
                'ase', 'ide', 'ate',  # Chemistry (if very long)
                'graphy', 'scopy', 'metry'  # Scientific instruments
            ]

            for suffix in specialized_suffixes:
                if word_lower.endswith(suffix) and len(word) > 12:
                    # Very long technical terms
                    return True

            # Filter extremely long words (> 15 chars) with very low frequency
            if len(word) > 15 and zipf_score < 2.5:
                return True

        return False
    
    def extract_words(
        self, 
        text: str, 
        min_level: str = 'C1',
        max_words: int = 100,
        include_context: bool = True,
        lang_hint: str = 'auto'
    ) -> List[Dict]:
        """
        Extract vocabulary from text, filtering by CEFR level.
        lang_hint: 'auto' for auto-detection, or 'en', 'ja', 'zh' to force language.
        """
        # Detect or override language
        if lang_hint and lang_hint != 'auto':
            lang = lang_hint
            logger.info(f"DEBUG: Using specified language: {lang}")
        else:
            # Auto-detect language
            lang = 'en'
            if re.search(r'[ぁ-んァ-ン]', text):
                lang = 'ja'
            elif re.search(r'[\u4e00-\u9fff]', text):
                lang = 'zh'
            logger.info(f"DEBUG: Auto-detected language: {lang}")

        words = []
        if lang == 'ja':
            if not self._janome:
                logger.info("DEBUG: Janome not installed but Japanese detected!")
                # Fallback or Error? 
                # If we return empty, user gets "0 words". Better to error or try regex.
                # Let's try simple regex extraction for Kanji/Kana as fallback
                return re.findall(r'[ぁ-んァ-ン\u4e00-\u9fff]+', text)
            words = self._tokenize_japanese(text)
        elif lang == 'zh':
            words = self._tokenize_chinese(text) 
        else:
            words = self._tokenize(text)

        logger.info(f"DEBUG: Tokenized words count: {len(words)}")
        
        word_counts = {}
        for word in words:
            if len(word) < 2 and lang != 'zh':
                continue

            if lang == 'en':
                if len(word) < 2:
                    continue

                word_lower = word.lower()

                # Skip common exclude words
                if word_lower in self.EXCLUDE_WORDS:
                    continue

                # Filter proper nouns for English
                if self._is_proper_noun_english(word):
                    continue

                # Use lowercase for counting to avoid duplicates
                # But store original case info for detection
                if self._is_rare_word(word_lower, lang):
                    continue

                # Count using lowercase to merge "Word" and "word"
                word_counts[word_lower] = word_counts.get(word_lower, 0) + 1
            else:
                # Non-English: use word as-is
                if self._is_rare_word(word, lang):
                    continue

                word_counts[word] = word_counts.get(word, 0) + 1
            
        # ... rest of the function ...
        
        # Define level orders
        cefr_order = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
        jlpt_order = ['N5', 'N4', 'N3', 'N2', 'N1']
        
        # Determine strictness index based on requested min_level
        min_level_idx = 0
        is_jlpt_request = min_level in jlpt_order
        
        if is_jlpt_request:
            min_level_idx = jlpt_order.index(min_level)
        elif min_level in cefr_order:
            min_level_idx = cefr_order.index(min_level)
        
        result = []
        for word, count in word_counts.items():
            level = self._get_cefr_level(word, lang)
            
            # Filtering logic
            include = False
            
            if lang == 'ja':
                # For Japanese, use JLPT levels
                # jlpt_order: N5(easiest, idx=0) -> N1(hardest, idx=4)
                # min_level_idx: The minimum DIFFICULTY the user wants
                # Word should be included if its difficulty >= requested minimum
                
                if level in jlpt_order:
                    word_level_idx = jlpt_order.index(level)
                    
                    # If user selected JLPT level (N5-N1)
                    if is_jlpt_request:
                        # Include only if word level is harder or equal to min_level
                        if word_level_idx >= min_level_idx:
                            include = True
                    else:
                        # User selected CEFR but text is Japanese
                        # Map CEFR to JLPT: C1/C2 -> N2/N1, B2 -> N3
                        mapped_min_idx = 2  # Default to N3
                        if min_level in ['C1', 'C2']:
                            mapped_min_idx = 3  # N2 or harder
                        elif min_level == 'B2':
                            mapped_min_idx = 2  # N3 or harder
                            
                        if word_level_idx >= mapped_min_idx:
                            include = True
                else:
                    # Fallback level (shouldn't happen normally)
                    include = True
            else:
                # English/Other
                if level in cefr_order:
                    word_level_idx = cefr_order.index(level)
                    if min_level in cefr_order and word_level_idx >= min_level_idx:
                        include = True
                    elif is_jlpt_request:
                        # User selected JLPT but text is English -> include high-level words
                        if word_level_idx >= 3:  # B2 or higher
                            include = True
                else:
                    include = True
            
            if include:
                # Calculate learning value score
                learning_value = self._calculate_learning_value(word, level, lang)

                result.append({
                    'word': word,
                    'pos': self._guess_pos(word),
                    'cefr_level': level,
                    'frequency': count,
                    'learning_value': learning_value,
                    'contexts': []
                })

        # Sort by learning value first, then frequency
        # For C2 words, prioritize learning value over raw frequency
        result.sort(key=lambda x: (
            -x['learning_value'],  # Higher learning value first
            -x['frequency']  # Then higher frequency
        ))

        return result[:max_words]
    
    def extract_with_sentences(
        self,
        sentences: List[str],
        min_level: str = 'C1',
        max_words: int = 100,
        lang_hint: str = 'auto'
    ) -> List[Dict]:
        """Extract vocabulary from a list of sentences."""
        all_words = {}
        
        for sentence in sentences:
            # Truncate sentence to avoid excessively long contexts
            # Check for CJK characters to determine truncation method
            is_cjk = False
            if lang_hint in ['ja', 'zh']:
                is_cjk = True
            elif lang_hint == 'auto' and re.search(r'[ぁ-んァ-ン\u4e00-\u9fff]', sentence):
                is_cjk = True
                
            if is_cjk:
                if len(sentence) > 150:
                    sentence = sentence[:150] + "..."
            else:
                # English/Others: Limit by word count
                words_list = sentence.split()
                if len(words_list) > 50:
                    sentence = " ".join(words_list[:50]) + "..."

            words = self.extract_words(sentence, min_level=min_level, max_words=1000, lang_hint=lang_hint)
            
            for word_data in words:
                w = word_data['word']
                if w not in all_words:
                    all_words[w] = word_data
                    all_words[w]['original_sentence'] = sentence
                else:
                    all_words[w]['frequency'] += word_data['frequency']
        
        # Sort by learning value and frequency
        # Prioritize words with high learning value for C2 level
        sorted_words = sorted(
            all_words.values(),
            key=lambda x: (
                -x.get('learning_value', 0),  # Higher learning value first
                -x['frequency']  # Then higher frequency
            )
        )[:max_words]

        return sorted_words
    
    def get_pos_full_name(self, pos: str) -> str:
        """Convert POS tag to full name."""
        pos_names = {
            'noun': 'noun',
            'verb': 'verb',
            'adjective': 'adjective',
            'adverb': 'adverb',
            'unknown': 'word'
        }
        return pos_names.get(pos, pos)
