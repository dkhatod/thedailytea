"""Choose and deduplicate the source summary and deck."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from app.curated.contracts.facts import BodyBlock, BodyEditKind

from .body import comparable_words
from .body_chrome import crumb_suffix, named_logo_line, page_chrome, polluted
from .body_text import honest_deck
from .chrome_vocab import POINTER_LABELS
from .clean import chrome_kind, promotion_kind, prose
from .words import block_words

_PROSE = frozenset({"paragraph", "heading", "quote", "code"})

#: A leading label is the feed's furniture, never the publisher's sentence.
DECK_LABEL = re.compile(r"^\s*(?:TL;DR|Summary|Abstract)\s*[:—\-]\s*", re.IGNORECASE)


DeckEdits = tuple[tuple[BodyEditKind, str], ...]


def _breadcrumb_deck(text: str, blocks: Sequence[BodyBlock]) -> bool:
    """A two-part repo breadcrumb repeated by the body is page furniture.

    The summary alone is a shape; the matching list in the source's own body is the
    independent fact. A two-word editorial deck has no such list and stays.
    """
    parts = text.split()
    if len(parts) != 2:
        return False
    wanted = [part.casefold() for part in parts]
    for block in blocks:
        if block.kind == "image":
            continue
        if block.kind == "list":
            return [one.casefold() for one in block.items[:2]] == wanted
        return False
    return False


def deck_with_edits(
    summary: str,
    blocks: list[BodyBlock],
    *,
    names: tuple[str, ...] = (),
    title: str = "",
) -> tuple[str | None, DeckEdits]:
    """The source's summary as a deck, and each piece of frame removed from it.

    A summary that is the page's frame is no summary: on live 2026-11-16 a feed handed
    "<title> - Ars Technica Skip to content Ars Technica home Sections Forum Subscribe
    Search" as its description, and the paper printed it as the italic deck. A masthead
    the source itself names or a tail of navigation crumbs is frame too, and every drop
    is a recorded edit.
    """
    text = " ".join(prose(summary).split())
    if not text:
        return None, ()
    label = DECK_LABEL.match(text)
    label_edit: DeckEdits = ()
    if label:
        label_edit = (("chrome", text[: label.end()]),)
        text = text[label.end() :]
    if (
        page_chrome(text)
        or polluted(text)
        or named_logo_line(text, names=names)
        or chrome_kind(text) is not None
        or promotion_kind(text) is not None
        or _breadcrumb_deck(text, blocks)
    ):
        # The same structural furniture tests `brief` uses on a row: a summary that is
        # only a channel plug or a control cannot become a short entry's one sentence.
        return None, label_edit or (("chrome", text),)
    tail = crumb_suffix(text)
    if tail:
        trimmed = text[: text.rfind(tail)].rstrip(" \t\u2014\u2013-|")
        if not trimmed:
            return None, label_edit or (("chrome", text),)
        return trimmed, (*label_edit, ("chrome", tail))
    # The deck says something the headline and the first paragraph do not (M2, 30 Nov): a
    # deck that repeats the title, or opens the body, is the same words twice on one page.
    honest = honest_deck(text, title=title, first_paragraph=_opening(blocks))
    if honest is None:
        # A summary refused as a standfirst was never printed, so nothing was removed from
        # the page: only a label the source wrapped it in is a removal (M2, 30 Nov 2026).
        return None, label_edit
    return honest, label_edit


def deck(summary: str, blocks: list[BodyBlock]) -> str | None:
    """The source's summary as a deck (the builder reads `deck_with_edits`)."""
    return deck_with_edits(summary, blocks)[0]


def dedeck_with_edits(
    blocks: list[BodyBlock], deck_text: str | None
) -> tuple[list[BodyBlock], DeckEdits]:
    """The body without the deck's own first block, and the edit that removed it.

    A source hands its summary as the deck and opens the copy with the same words, so
    printing both says it twice. The first block can be a paragraph, heading, quote, code
    or list: the paper compares words, not the block kind the extractor happened to emit.
    A whole repeated non-paragraph block goes with a `chrome` edit, because a heading or
    quote printed twice is a changed body. A paragraph that repeats the deck keeps the
    older no-loss behaviour: whether it goes whole or keeps its remainder, the deck prints
    the same words and no edit is recorded.
    """
    if not deck_text or not blocks:
        return blocks, ()
    wanted = comparable_words(deck_text).split()
    # A lead picture can sit before the copy. It prints as a picture, not as the first
    # words, so it must not hide the paragraph that repeats the deck.
    position = _first_text_index(blocks)
    if position is None or not wanted:
        return blocks, ()
    first = blocks[position]
    without = blocks[:position] + blocks[position + 1 :]
    if first.kind == "paragraph":
        said = comparable_words(first.text).split()
        if said == wanted:
            return without, ()
        if len(said) < len(wanted):
            return (without, ()) if said == wanted[: len(said)] else (blocks, ())
        if said[: len(wanted)] != wanted:
            said_text, wanted_text = " ".join(said), " ".join(wanted)
            if not wanted_text or not said_text.startswith(wanted_text) or said_text == wanted_text:
                return blocks, ()
            rest = _after_prefix(first.text, wanted_text)
            if not rest or page_chrome(rest) or promotion_kind(rest) is not None:
                return without, ()
            remainder = BodyBlock(
                kind="paragraph", text=rest, words=block_words("paragraph", rest, [])
            )
            return [*blocks[:position], remainder, *blocks[position + 1 :]], ()
        rest = _after_words(first.text, len(wanted))
        if not rest or page_chrome(rest) or promotion_kind(rest) is not None:
            # What is left after the deck is the page's own line ("… share it in our newsletter"):
            # the deck prints the words, and the plug does not.
            return without, ()
        remainder = BodyBlock(kind="paragraph", text=rest, words=block_words("paragraph", rest, []))
        return [*blocks[:position], remainder, *blocks[position + 1 :]], ()
    other = first.text if first.text is not None else " ".join(first.items)
    if comparable_words(other).split() == wanted:
        return without, (("chrome", other),)
    return blocks, ()


def _first_text_index(blocks: list[BodyBlock]) -> int | None:
    """The place of the first block that prints words, ignoring pictures and blanks."""
    for index, block in enumerate(blocks):
        if block.kind in _PROSE and block.text.strip():
            return index
        if block.kind == "list" and block.items:
            return index
    return None


def dedeck(blocks: list[BodyBlock], deck_text: str | None) -> list[BodyBlock]:
    """The body with the deck's opening words removed (the builder reads the edits)."""
    return dedeck_with_edits(blocks, deck_text)[0]


def _after_prefix(text: str, wanted: str) -> str:
    """The text after the words covering a comparable prefix.

    A source summary clipped at a character limit can end mid-word ("platform, an") while
    the copy carries the full word ("platform, and"). Comparing comparable words alone calls
    those different; comparing the comparable text finds the copy opens the deck and skips
    the whole word the clipped deck ended inside.
    """
    words = text.split()
    seen = ""
    consumed = len(words)
    for index, word in enumerate(words):
        seen = f"{seen} {comparable_words(word)}".strip()
        if len(seen) >= len(wanted):
            consumed = index + 1
            break
    return " ".join(words[consumed:]).lstrip(" \t,;:-\u2013\u2014|")


def _after_words(text: str, count: int) -> str:
    """The text after its first `count` words as a reader counts them, or "" when none left."""
    seen = 0
    for index, word in enumerate(text.split()):
        seen += len(comparable_words(word).split())
        if seen >= count:
            return " ".join(text.split()[index + 1 :]).lstrip(" \t,;:-\u2013\u2014|")
    return ""


BRIEF_MAX_CHARS = 160


BRIEF_MIN_WORDS = 5


BRIEF_PARAGRAPHS = 3


#: The one list of the words a page puts before its link to the rest of the story. It is
#: declared beside the rest of the page's vocabulary (`chrome_vocab`), because the
#: paragraph cut reads it too; a brief trims a trailing one and prints no more.
BRIEF_LABELS: tuple[str, ...] = POINTER_LABELS


def brief(summary: str, title: str, blocks: list[BodyBlock]) -> str | None:
    """The one line a briefing row prints, or `None` when the source offers nothing honest.

    A desk page prints a row as title, one line, source (the sections paper). The line is
    the source's own summary when it states one, and the body's first real paragraph
    otherwise — never the page's furniture, never the title again, and never a wrapper's
    "Continue reading". It is **cut, not written**: the longest whole sentence within
    `BRIEF_MAX_CHARS`, or a word boundary and an ellipsis.
    """
    for candidate in (summary, *_paragraphs(blocks)):
        line = _brief_line(candidate, title)
        if line is not None:
            return line
    return None


def _brief_line(candidate: str, title: str) -> str | None:
    """One candidate as a printable line, or `None` when it is empty, chrome, or the title."""
    flat = " ".join(prose(candidate).split())
    flat = _without_labels(flat)
    flat = _without_title(flat, title)
    if not flat or polluted(flat):
        return None
    if chrome_kind(flat) is not None or promotion_kind(flat) is not None or page_chrome(flat):
        return None
    if len(flat.split()) < BRIEF_MIN_WORDS:
        return None
    return _cut(flat)


def _without_title(text: str, title: str) -> str:
    """The text with the title taken off its front: a row prints the title once, above it.

    Sources repeat their own headline in the summary (a Substack description, a Hacker News
    entry), and the row would then print it twice.
    """
    key = comparable_words(title)
    if not key:
        return text
    comparable = comparable_words(text)
    if not comparable.startswith(key):
        return text
    # Walk the original text until as many words as the title holds have gone by. Words are
    # counted the way `comparable_words` counts them, so an apostrophe does not add one.
    wanted = len(key.split())
    seen = 0
    for index, word in enumerate(text.split()):
        seen += len(comparable_words(word).split())
        if seen >= wanted:
            return _TRIM_START.sub("", " ".join(text.split()[index + 1 :])).strip()
    return ""


_TRIM_START = re.compile(r"^[\s|:\u2013\u2014\-,.;!?]+")


_TRIM_END = re.compile(r"[\s|:\u2013\u2014\-,;]+$")


def _without_labels(text: str) -> str:
    """The text without a wrapper's label at its end ("… Continue reading")."""
    low = text.casefold().rstrip(" .!?\u2026")
    for label in BRIEF_LABELS:
        if low.endswith(label):
            return _TRIM_END.sub("", text[: len(text) - len(label)])
    return text


def _cut(text: str) -> str | None:
    """The text at its last sentence end within the limit, else at a word end with `…`."""
    if len(text) <= BRIEF_MAX_CHARS:
        return text
    window = text[: BRIEF_MAX_CHARS + 1]
    ends = [window.rfind(stop) for stop in (". ", "! ", "? ", "\u2026 ")]
    best = max(ends)
    if best > 0:
        line = text[: best + 1].strip()
        return line or None
    space = text.rfind(" ", 0, BRIEF_MAX_CHARS)
    if space <= 0:
        return None
    return _TRIM_END.sub("", text[:space]) + "\u2026"


def _paragraphs(blocks: list[BodyBlock]) -> list[str]:
    """The body's first real paragraphs, in order: copy, not headings or lists.

    More than one because a page prints its own masthead as the body's first paragraph
    ("The VergeThe Verge logo."): the line a row can print is usually two or three
    paragraphs in, and a source with nothing honest there still gets no line.
    """
    found = [block.text for block in blocks if block.kind == "paragraph" and block.text.strip()]
    return found[:BRIEF_PARAGRAPHS]


def summary_of(payload: Any) -> str:
    """`payload.summary` as a string: the source's own card copy, or nothing."""
    value = payload.get("summary") if isinstance(payload, dict) else None
    return value if isinstance(value, str) else ""


def _opening(blocks: list[BodyBlock]) -> str:
    """The first words the body prints, normalised the way a deck is."""
    for block in blocks:
        if block.kind in _PROSE and block.text.strip():
            return " ".join(block.text.split())
        if block.kind == "list" and block.items:
            return " ".join(" ".join(block.items).split())
    return ""
