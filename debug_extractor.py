import sys
import os

# Create a dummy WordExtractor to test logic without full dependencies
class WordExtractorTest:
    def __init__(self):
        self.EXCLUDE_WORDS = {'the', 'a', 'is'} # Minimal set

    def _guess_pos(self, word): return 'noun'
    def _is_rare_word(self, word, lang): return False
    
    def _get_cefr_level(self, word: str, lang: str = 'en') -> str:
        length = len(word)
        if length <= 3: return 'A1'
        if length <= 4: return 'A2'
        if length <= 6: return 'B1'
        if length <= 8: return 'B2'
        if length <= 10: return 'C1'
        return 'C1' # Current implementation

    def extract_words(self, text, min_level='C1', max_words=100, lang_hint='auto'):
        words = text.split()
        lang = 'en'
        cefr_order = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
        
        # Min level idx
        if min_level in cefr_order:
            min_level_idx = cefr_order.index(min_level)
        else:
            print(f"Warning: min_level {min_level} not in order")
            min_level_idx = 0

        result = []
        for word in words:
            level = self._get_cefr_level(word, lang)
            include = False
            
            if level in cefr_order:
                word_level_idx = cefr_order.index(level)
                if min_level in cefr_order and word_level_idx >= min_level_idx:
                    include = True
            
            if include:
                result.append({'word': word, 'level': level})
                
        return result

extractor = WordExtractorTest()
text = "The quick brown fox jumps over the lazy dog approximately incomprehensible"
# "approximately" is 13 chars -> C1
# "incomprehensible" is 16 chars -> C1

print("--- Testing C1 Filter ---")
c1_res = extractor.extract_words(text, min_level='C1')
print(f"C1 Result: {[w['word'] + '(' + w['level'] + ')' for w in c1_res]}")

print("\n--- Testing C2 Filter ---")
c2_res = extractor.extract_words(text, min_level='C2')
print(f"C2 Result: {[w['word'] + '(' + w['level'] + ')' for w in c2_res]}")
