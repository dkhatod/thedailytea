"""Render structured reasons with the product's words, never with dev codes.

The vocabulary has one home: backend/app/curated/styles/magazine/words.json. This
module reads that mapping; it does not carry a second copy of any sentence.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_DEV_VALUE = re.compile(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b")
_LEFT_BRACE = re.compile(r"\{[a-z_]+\}")


def _entry(words: Mapping[str, Any], key: str) -> str | None:
    value = words.get("reason_text", {}).get(key)
    if isinstance(value, dict) and isinstance(value.get("says"), str):
        return value["says"]
    if isinstance(value, str):
        return value
    return None


def value_words(value: object, words: Mapping[str, Any]) -> str | None:
    """A param value in reader words, or None when it would leak a dev token."""
    text = str(value)
    if _UUID.search(text):
        return None
    if text in words.get("reason_text", {}):
        return _entry(words, text)
    if _DEV_VALUE.search(text):
        return None
    return text


def render(code: str, params: Mapping[str, object], words: Mapping[str, Any]) -> str | None:
    """One product sentence, or None when a code or param has no public wording."""
    template = _entry(words, code)
    if template is None:
        return None
    sentence = template
    for name, value in params.items():
        placeholder = "{" + str(name) + "}"
        if placeholder not in sentence:
            continue
        replacement = value_words(value, words)
        if replacement is None:
            return None
        sentence = sentence.replace(placeholder, replacement)
    if _LEFT_BRACE.search(sentence) or _UUID.search(sentence) or _DEV_VALUE.search(sentence):
        return None
    return sentence


def has_words(code: str, words: Mapping[str, Any]) -> bool:
    """Whether a code has a product sentence at all."""
    return _entry(words, code) is not None
