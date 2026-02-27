"""
Test CEFR classification with wordfreq
"""
import sys
sys.path.append('backend')

from services.word_extractor import WordExtractor

extractor = WordExtractor()

# Test words at different CEFR levels
test_words = {
    'A1': ['the', 'have', 'good', 'big'],
    'A2': ['problem', 'example', 'different', 'important'],
    'B1': ['strategy', 'approach', 'context', 'evidence'],
    'B2': ['comprehensive', 'paradigm', 'facilitate', 'arbitrary'],
    'C1': ['juxtaposition', 'nomenclature', 'ubiquitous', 'inherent'],
    'C2': ['sesquipedalian', 'hermeneutics', 'epistemological', 'zeitgeist']
}

print("=" * 60)
print("CEFR Classification Test")
print("=" * 60)

for expected_level, words in test_words.items():
    print(f"\n{expected_level} Level Words:")
    print("-" * 40)
    for word in words:
        detected_level = extractor._get_cefr_level(word, 'en')
        status = "OK" if detected_level == expected_level else f"WRONG (got {detected_level})"
        print(f"  {word:20} → {detected_level:4} {status}")

print("\n" + "=" * 60)
print("\nTesting with sample academic text:")
print("-" * 60)

text = """
The paradigm of contemporary epistemological discourse necessitates
a comprehensive juxtaposition of hermeneutic methodologies and
empirical substantiation. This ubiquitous phenomenon permeates
scholarly endeavors across multifarious disciplines.
"""

words = extractor.extract_words(text, min_level='C1', max_words=20, lang_hint='en')

print(f"\nExtracted C1+ words from text:")
for word_data in words[:10]:
    print(f"  {word_data['word']:20} → {word_data['cefr_level']}")

print("\n" + "=" * 60)
