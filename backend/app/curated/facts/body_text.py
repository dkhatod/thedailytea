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

from app.curated.contracts.title_key import title_key

from .body_chrome import SENTENCE_END, page_chrome

#: Bracketed numeric references are the source's footnote apparatus, not its prose.
#: `[sic]` and other words in brackets stay: only a number, or a list of them, goes.
CITATION_MARK = re.compile(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]")
#: A footnote digit welded to a lower-case word ("Pump1"). Hyphens, underscores and
#: decimal points identify technical names (GPT-2, Q4_K_M, 1.5°C), so they stay.
FOOTNOTE_DIGIT = re.compile(r"(?<=[a-z])\d\b")

#: The characters that make a run of text an address, a path or a code token. A digit inside one
#: is part of it, never a welded footnote: `/api/v1/openapi.json` is not `api/v` and a footnote
#: `1`, and losing it prints a URL the reader cannot follow (FX5, measured on the five days:
#: 170 tokens across 53 737 paragraphs).
ADDRESS_MARKS = frozenset("/\\=_:@#&~%+<>\"'")

#: A dotted extension, the other way a token says it is a file or a host (`schema.json`).
ADDRESS_TAIL = re.compile(r"\.[A-Za-z]{2,}\b")

#: A version or a decimal (`Qwen3.8-27B`, `v1.2`, `1.5°C`): the digit before the point is part of
#: the number, and the rule that strips a welded footnote ate it too (found on 28 Nov's page 3 at
#: 100 %: the subhead printed `Qwen.8-27B` for `Qwen3.8-27B`).
VERSION = re.compile(r"\d\.\d")


def strip_citations(text: str) -> str:
    """The prose without numeric reference marks or welded footnote digits."""
    cleaned = CITATION_MARK.sub("", text)
    return "".join(_without_footnotes(one) for one in re.split(r"(\s+)", cleaned))


def _without_footnotes(token: str) -> str:
    """One token without its welded footnote digit, unless the token is an address."""
    if not token or token.isspace() or _address(token):
        return token
    return FOOTNOTE_DIGIT.sub("", token)


def _address(token: str) -> bool:
    """Whether a token is an address, a path, a code token or a version rather than a word."""
    if any(mark in token for mark in ADDRESS_MARKS):
        return True
    if ADDRESS_TAIL.search(token) is not None:
        return True
    return VERSION.search(token) is not None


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


#: A summary the source sets as its own first paragraph is a label, not the story's start.
SUMMARY_LABEL = re.compile(
    r"^\s*(?:TL;DR|TLDR|Summary|Abstract|In brief|The short version)\b", re.I
)

#: The first paragraph a reader meets: prose, not a name, a nav line or a one-word label.
STORY_START_MIN_PROSE_WORDS = 20


def _head_chrome(text: str) -> bool:
    """Whether a block at the head of a body is the page's chrome rather than its story."""
    flat = " ".join(text.split())
    if not flat or SUMMARY_LABEL.match(flat):
        return True
    # A username, a standfirst label, a nav word: no story opens in fewer words than this.
    if len(flat.split()) < STORY_START_MIN_PROSE_WORDS:
        return True
    return page_chrome(flat)


def legal_start(blocks: Sequence[Any]) -> int:
    """First paragraph of the story: after a newsletter's signed preamble, past its chrome.

    Three readings, in order: a dash-led sign-off ends the publisher's frame, the chrome a
    page leaves at the head of a body (a username list, a `TL;DR:` summary, a nav word) is
    not the story, and the story starts at the first real paragraph after both. Without a
    sign-off the body is the story from its first real paragraph (M2, ruling 30 Nov 2026).
    """
    signoff = next(
        (
            index
            for index, block in enumerate(blocks)
            if _signoff(str(getattr(block, "text", "") or ""))
        ),
        None,
    )
    for index, block in enumerate(blocks):
        if signoff is not None and index <= signoff:
            continue
        text = str(getattr(block, "text", "") or "")
        kind = str(getattr(block, "kind", "paragraph") or "paragraph")
        if kind not in ("paragraph", "list"):
            continue
        if _head_chrome(text):
            continue
        return index
    return 0


# --- the deck a main may print -----------------------------------------------------

#: A deck is a standfirst, not a scene-setting sentence or a label. What it says decides,
#: never how long it is: "Paris Revisited" is a two-word deck and "Cost and access barriers
#: are pushing people to modified use." is ten, and a length floor refused both while the
#: junk patterns below already catch the sentences it was meant to catch.
DECK_LABEL = re.compile(r"^\s*(?:TL;DR|Summary|Abstract|In brief)\s*[:\u2014\u2013-]\s*", re.I)
JUNK_DECK = re.compile(r"^(?:This isn|It isn|Mach \d|\S+ is here\.|Here is )", re.I)
DEck_ECHO_WORDS = 8


def honest_deck(deck: str | None, *, title: str = "", first_paragraph: str = "") -> str | None:
    """The deck a main may print, or None when the source only offered a label, a junk
    sentence, the title again or the body's own first paragraph (M2, ruling 30 Nov 2026).

    A deck is a standfirst: it says something the headline and the first paragraph do not.
    A label ("TL;DR:") is the source's chrome, the title is already set above it, and a deck
    that opens the body is a duplicate the reader meets twice.
    """
    if not deck:
        return None
    cleaned = DECK_LABEL.sub("", " ".join(deck.split()))
    if not cleaned:
        return None
    if JUNK_DECK.match(cleaned) or cleaned.endswith(" is here."):
        return None
    if title and title_key(cleaned) == title_key(title):
        return None
    if first_paragraph:
        opening = " ".join(first_paragraph.split()[:DEck_ECHO_WORDS]).casefold()
        if opening and cleaned.casefold().startswith(opening):
            return None
    return cleaned
