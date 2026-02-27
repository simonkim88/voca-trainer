"""Tests for Word Extractor and CEFR/JLPT classification."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from services.word_extractor import WordExtractor


class TestCEFRClassification:
    """Tests for English CEFR level classification."""

    def setup_method(self):
        self.extractor = WordExtractor()

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_common_words_are_low_level(self):
        """Very common words should be A1 or A2."""
        for word in ['the', 'have', 'good', 'make', 'time']:
            level = self.extractor._get_cefr_level(word, 'en')
            assert level in ('A1', 'A2'), f"{word} should be A1/A2, got {level}"

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_intermediate_words(self):
        """Intermediate words should be B1 or B2."""
        for word in ['strategy', 'comprehensive', 'establish']:
            level = self.extractor._get_cefr_level(word, 'en')
            assert level in ('B1', 'B2'), f"{word} should be B1/B2, got {level}"

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_advanced_words(self):
        """Rare/academic words should be C1 or C2."""
        for word in ['ubiquitous', 'juxtaposition', 'sesquipedalian']:
            level = self.extractor._get_cefr_level(word, 'en')
            assert level in ('C1', 'C2'), f"{word} should be C1/C2, got {level}"

    def test_fallback_without_wordfreq(self):
        """Length-based fallback should still return valid levels."""
        extractor = WordExtractor()
        extractor._wordfreq_available = False
        level = extractor._get_cefr_level('hi', 'en')
        assert level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')


class TestJLPTClassification:
    """Tests for Japanese JLPT level classification."""

    def setup_method(self):
        self.extractor = WordExtractor()

    def test_pure_hiragana_is_n5(self):
        """Pure hiragana words should be N5."""
        assert self.extractor._get_cefr_level('ありがとう', 'ja') == 'N5'

    def test_pure_katakana_is_n5(self):
        """Pure katakana words should be N5."""
        assert self.extractor._get_cefr_level('コーヒー', 'ja') == 'N5'

    def test_single_kanji_is_n4(self):
        """Single kanji should be N4."""
        assert self.extractor._get_cefr_level('人', 'ja') == 'N4'

    def test_two_kanji_compound(self):
        """Two kanji compound should be N3."""
        assert self.extractor._get_cefr_level('勉強', 'ja') == 'N3'

    def test_long_kanji_compound(self):
        """Long kanji compound (4+ chars) should be N1."""
        assert self.extractor._get_cefr_level('国際連合', 'ja') == 'N1'

    def test_mixed_kanji_kana(self):
        """Mixed kanji+kana should be N3-N4."""
        level = self.extractor._get_cefr_level('食べる', 'ja')
        assert level in ('N3', 'N4')


class TestChineseClassification:
    """Tests for Chinese HSK level classification."""

    def setup_method(self):
        self.extractor = WordExtractor()

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_common_chinese_is_low_level(self):
        """Very common Chinese words should be A1/A2."""
        level = self.extractor._get_cefr_level('好', 'zh')
        assert level in ('A1', 'A2'), f"好 should be A1/A2, got {level}"

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_rare_chinese_is_higher_than_common(self):
        """Less common Chinese words should get higher CEFR levels than very common ones."""
        level_common = self.extractor._get_cefr_level('好', 'zh')
        level_less_common = self.extractor._get_cefr_level('哲学', 'zh')
        levels_order = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
        assert levels_order.index(level_less_common) >= levels_order.index(level_common), \
            f"哲学 ({level_less_common}) should be >= 好 ({level_common})"

    def test_fallback_single_char(self):
        """Single character fallback should be A1."""
        extractor = WordExtractor()
        extractor._wordfreq_available = False
        assert extractor._get_cefr_level('人', 'zh') == 'A1'

    def test_fallback_two_char(self):
        """Two character fallback should be B1."""
        extractor = WordExtractor()
        extractor._wordfreq_available = False
        assert extractor._get_cefr_level('学习', 'zh') == 'B1'


class TestStopwordFiltering:
    """Tests for English stopword exclusion."""

    def setup_method(self):
        self.extractor = WordExtractor()

    def test_stopwords_excluded(self):
        """Common stopwords should be in EXCLUDE_WORDS."""
        stopwords = ['the', 'a', 'is', 'are', 'was', 'to', 'of', 'in', 'for', 'and']
        for w in stopwords:
            assert w in self.extractor.EXCLUDE_WORDS, f"{w} should be excluded"

    def test_content_words_not_excluded(self):
        """Content words should NOT be in EXCLUDE_WORDS."""
        content_words = ['paradigm', 'ubiquitous', 'eloquent', 'algorithm']
        for w in content_words:
            assert w not in self.extractor.EXCLUDE_WORDS, f"{w} should not be excluded"


class TestFrequencyRank:
    """Tests for word frequency rank calculation."""

    def setup_method(self):
        self.extractor = WordExtractor()

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_common_english_ranks_low(self):
        """Common English words should have low rank numbers."""
        rank = self.extractor._get_word_frequency_rank('the', 'en')
        assert rank < 100

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_rare_english_ranks_high(self):
        """Rare English words should have high rank numbers."""
        rank = self.extractor._get_word_frequency_rank('sesquipedalian', 'en')
        assert rank > 10000

    @pytest.mark.skipif(
        not WordExtractor()._wordfreq_available,
        reason="wordfreq not installed"
    )
    def test_chinese_rank_not_fixed(self):
        """Chinese words should have varied ranks, not fixed 3000."""
        rank_common = self.extractor._get_word_frequency_rank('的', 'zh')
        rank_rare = self.extractor._get_word_frequency_rank('哲学', 'zh')
        assert rank_common != rank_rare, "Chinese ranks should vary"
        assert rank_common < rank_rare, "Common word should have lower rank"
