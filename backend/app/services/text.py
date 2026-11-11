"""Text a reader will see, made fit to compare.

A page and a selector both produce text with runs of whitespace, and two values
that a reader would call the same have to compare as the same. One rule, one
place: everything that trims or squeezes text for the recipe surfaces uses this.
"""

from __future__ import annotations

import re

_SPACE = re.compile(r"\s+")


def squeeze(value: str | None) -> str:
    """One line of text, with every run of whitespace collapsed to one space."""
    if not value:
        return ""
    return _SPACE.sub(" ", value).strip()
