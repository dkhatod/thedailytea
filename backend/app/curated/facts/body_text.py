"""The main article's clean start and citation-free prose.

The reader's first paragraph and the words that reach it: a newsletter's signed preamble is
not the story, a source's footnote marks are not its prose, and a bracketed word (`[sic]`) is.
These are readings of text, not of a page's furniture, so they live apart from
`facts.body_chrome`'s chrome detection and the main-article code calls them by name.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from .body_chrome import SENTENCE_END, page_chrome

#: Bracketed numeric references are the source's footnote apparatus, not its prose.
#: `[sic]` and other words in brackets stay: only a number, or a list of them, goes.
CITATION_MARK = re.compile(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]")
#: A footnote digit welded to a lower-case word ("Pump1"). Hyphens, underscores and
#: decimal points identify technical names (GPT-2, Q4_K_M, 1.5°C), so they stay.
FOOTNOTE_DIGIT = re.compile(r"(?<=[a-z])\d\b")


def strip_citations(text: str) -> str:
    """The prose without numeric reference marks or welded footnote digits."""
    cleaned = CITATION_MARK.sub("", text)
    return FOOTNOTE_DIGIT.sub("", cleaned)


SIGNOFF_DASHES = ("\u2014", "\u2013")  # em dash, en dash
SIGNOFF_MAX_WORDS = 6
STORY_START_MIN_WORDS = 40


def _signoff(text: str) -> bool:
    """A short dash-led signature: the newsletter's "— Jonah & Erin"."""
    flat = " ".join(text.split())
    return (
        flat.startswith(SIGNOFF_DASHES)
        and 1 < len(flat.split()) <= SIGNOFF_MAX_WORDS
        and not flat.rstrip().endswith(SENTENCE_END)
    )


def legal_start(blocks: Sequence[Any]) -> int:
    """First paragraph of the story after a newsletter's signed preamble.

    A sign-off is the independent fact: without one, paragraph zero is the story, however
    short. After one, the next substantial paragraph (40 words or more) is the start; the
    promo and gift-link lines between are the publisher's frame, not the reader's article.
    """
    signed = False
    for index, block in enumerate(blocks):
        text = str(getattr(block, "text", "") or "")
        if not signed:
            signed = _signoff(text)
            continue
        if len(text.split()) < STORY_START_MIN_WORDS or page_chrome(text):
            continue
        return index
    return 0
