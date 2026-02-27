"""Language detection helpers for vocabulary entries."""

import re
from typing import Optional


def is_japanese(text: str) -> bool:
    return bool(re.search(r'[ぁ-んァ-ン一-鿿]', text))


def is_chinese(text: str) -> bool:
    has_hanzi = bool(re.search(r'[一-鿿]', text))
    has_kana = bool(re.search(r'[ぁ-んァ-ン]', text))
    return has_hanzi and not has_kana


def is_english(text: str) -> bool:
    return bool(re.match(r'^[a-zA-Z\s\-]+$', text))


def detect_language(text: str) -> Optional[str]:
    if is_japanese(text):
        return "ja"
    if is_chinese(text):
        return "zh"
    if is_english(text):
        return "en"
    return None
