"""Text the harness turns into data or filenames: a comma-separated flag, and a slug."""

from __future__ import annotations

import re


def csv(text: str | None) -> list[str]:
    """A comma-separated flag value as a stripped list ('a, b' -> ['a', 'b'])."""
    return [item.strip() for item in text.split(",") if item.strip()] if text else []


def slug(text: str, words: int, default: str) -> str:
    """A filename fragment from the first few words of a title or a rule."""
    return re.sub(r"[^a-z0-9-]", "", "-".join(text.lower().split()[:words])) or default
