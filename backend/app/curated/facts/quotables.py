"""The article's own quotations, as pull-quote candidates (owner decision 23b).

Facts state the candidates and choose nothing. Every candidate is a verbatim, contiguous run
of the article's own words, 12 to 36 words long, and it carries the body block it came from
and the words that stand before that block. A span the article does not hold is not a
candidate, so a caller can never print a sentence the source never wrote.

The window is the page's own measure: a pull-quote sets at the display face in a column of
the A4 frame, where three lines is about 12 words and six lines about 36.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.curated.contracts.editorial import QUOTE_MAX_WORDS, QUOTE_MIN_WORDS
from app.curated.contracts.facts import BodyBlock, ItemFacts

#: A sentence ends at terminal punctuation, then an optional closing mark, then space.
_SENTENCE = re.compile(r"(?<=[.!?\u201d\"'])\s+")
#: A direct quotation inside a paragraph: the source's own opening and closing marks.
_QUOTED = re.compile(r"[\u201c\"]([^\u201c\u201d\"]{12,})[\u201d\"]")


@dataclass(frozen=True)
class Quotable:
    """One verbatim span of an article's own words, and where in the body it came from."""

    index: int
    """The body block the span comes from."""
    at_words: int
    """How many of the article's own body words stand before that block."""
    text: str
    words: int
    by: str = ""
    """The article's stated attribution for the span, empty when it states none."""
    block_kind: str = "quote"
    """The body block the span came from: `quote` when the author set it as one."""


def quotables(item: ItemFacts) -> tuple[Quotable, ...]:
    """Every pull-quote candidate the article holds, in reading order.

    A `quote` block is the author's own quotation and is taken whole when it fits the window.
    A longer one gives its opening sentence-run inside the window, because a pull-quote takes
    the words as the source set them and never edits a sentence to fit. A paragraph gives each
    direct quotation it holds, without its marks: the paper sets the words, not the quoting.
    """
    found: list[Quotable] = []
    before = 0
    for index, block in enumerate(item.body):
        words = _words(block)
        for text in _candidates(block):
            found.append(
                Quotable(
                    index=index,
                    at_words=before,
                    text=text,
                    words=len(text.split()),
                    by=block.by or "",
                    block_kind=block.kind,
                )
            )
        before += words
    return tuple(found)


def _candidates(block: BodyBlock) -> list[str]:
    """The spans of one block inside the pull-quote window, verbatim, in reading order."""
    if block.kind == "quote":
        text = (block.text or "").strip()
        if not text:
            return []
        if _in_window(text):
            return [text]
        opening = _opening_run(text)
        return [opening] if opening else []
    if block.kind != "paragraph":
        return []
    spans: list[str] = []
    for match in _QUOTED.finditer(block.text or ""):
        quoted = match.group(1).strip()
        span = quoted if _in_window(quoted) else _opening_run(quoted)
        # A pull-quote stands alone on the page, so it must begin a sentence. A source may
        # open a quotation mid-clause (`...injured in one, "are at heightened risk"`): that
        # span is the source's words, and it cannot be set where a reader meets it alone.
        if span and _in_window(span) and _stands_alone(span):
            spans.append(span)
    return spans


def _stands_alone(text: str) -> bool:
    """Whether a span can be read as a sentence of its own: it opens on a capital."""
    first = text[:1]
    return first.isupper() or first in "\u201c\"'—"


def _opening_run(text: str) -> str:
    """The longest run of whole sentences from the start that fits the window, or "".

    From the start, because a pull-quote that begins in the middle of a quotation can say the
    opposite of what the speaker said. Whole sentences, because a pull-quote that stops inside
    one is the paper editing the source.
    """
    joined = ""
    for sentence in (one for one in _SENTENCE.split(text) if one.strip()):
        candidate = f"{joined} {sentence}".strip() if joined else sentence
        if len(candidate.split()) > QUOTE_MAX_WORDS:
            break
        joined = candidate
    return joined if joined and _in_window(joined) else ""


def _in_window(text: str) -> bool:
    return QUOTE_MIN_WORDS <= len(text.split()) <= QUOTE_MAX_WORDS


def _words(block: BodyBlock) -> int:
    """The words a block sets, as facts state or count them."""
    if block.words is not None:
        return block.words
    return len(block.text.split() if block.text else "")
