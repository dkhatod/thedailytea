"""The contract for a scored place to cut a reading body.

The builder states these breaks on `ItemFacts.breaks`; the editor, the flow and the
critic read the same contract. The scoring rules live here because every layer may
state a legal cut from a body without reaching the facts layer (ADR-0088 amendment
10 §3, amendment 13 §3).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from pydantic import Field

from .common import PROSE_KINDS, CuratedModel, JsonScalar
from .minutes import MAX_READING_MINUTES, count_words

if TYPE_CHECKING:  # facts imports Break, so the body type is not imported at runtime
    from .facts import BodyBlock


class BreakReason(CuratedModel):
    """One stated reason for a break's score, with the values that made it."""

    code: str
    params: Mapping[str, JsonScalar] = Field(default_factory=dict)


class Break(CuratedModel):
    """A place a preview may end, after a block, with its score and stated reasons."""

    after_block: int
    words_before: int
    minutes_after: int
    score: int
    reasons: tuple[BreakReason, ...] = ()


def divider_block_problem(block: Any) -> str | None:
    """The reason a body block breaks the divider rule, or None when it keeps it."""
    if block.kind == "divider":
        content = (
            block.text,
            block.items,
            block.by,
            block.level,
            block.picture,
            block.header,
            block.rows,
        )
        if any(value not in (None, "", []) for value in content):
            return "a divider carries no content"
    elif block.divider_copies is not None:
        return "only a divider states how many marks it replaced"
    return None


#: A cut must leave enough of a thought behind it to have ended one.
MIN_WORDS_BEFORE = 60
#: A change of subject outranks a fixed ordinal: the measured owner endings prefer it
#: (8/10 articles), while the old ordinal 2-4 bonus opposed their marks (3/7).
SCORE_TOPIC_SHIFT = 200
#: Scores are in thousandths of a point, so a later style weight can nudge one without
#: losing the ordering the rules state.
SCORE_BEFORE_SUBHEAD = 200
#: The author's own section break outranks every editorial preference (owner, 23 November).
SCORE_AUTHOR_DIVIDER = 1000
SCORE_ENDS_THOUGHT = 250
SCORE_ENDS_DASH = -200
SCORE_ENDS_ELLIPSIS = -300
SCORE_OPEN_QUOTE = -250
SCORE_HANGS_OPEN = -150
#: The blocks a preview must not stop in front of: material the source hung off the
#: paragraph it just ended, which the reader would then never reach.
HANGS_OPEN_KINDS = frozenset({"list", "code", "quote"})

#: Markers that close a sentence or a quotation, and so belong to the mark before them.
_CLOSING = frozenset("\"'\u201d\u2019\u00bb)]}\u2026")
_ELLIPSIS = frozenset("\u2026")
_THOUGHT_STOPS = frozenset(".!?")
_DASHES = frozenset("-\u2013\u2014")


def block_words(
    kind: str,
    text: str | None,
    items: Iterable[str] | None,
    extra_texts: Iterable[str] = (),
) -> int:
    """The words of one body block: its text, items, and compound payload.

    `extra_texts` is a compound kind's header/rows/caption words (a table's
    cells), counted exactly once alongside text/items.
    """
    if kind not in PROSE_KINDS:
        return 0
    return count_words(text, list(items) if items else None, *extra_texts)


#: Bounded identity memo: the settle and the cut trace ask the same immutable body for its
#: breaks on every pass (measured 625 calls over 39 settles in one issue). The key names the
#: body object and every parameter the rule reads; the body itself is held so an id cannot
#: be recycled under a hit, and the map clears at the limit so nothing grows unbounded.
_BREAKS: dict[tuple[object, ...], tuple[object, tuple[Break, ...]]] = {}
_BREAKS_MAX = 2048


def state_breaks(
    blocks: Sequence[BodyBlock],
    *,
    words_per_minute: int,
    source_id: str = "",
    topic_shift_min: float = 0.02,
) -> tuple[Break, ...]:
    """Every legal break in a body, in body order, each with its score and reasons.

    A body with no legal break returns `()`, which is the flow's cue to refuse the slot
    rather than print a truncated opening. Ties keep body order, so the caller that wants
    the best break in a range takes the first of the maximum.
    """
    if words_per_minute <= 0:
        raise ValueError("words_per_minute must be positive")
    key: tuple[object, ...] = (id(blocks), words_per_minute, source_id, topic_shift_min)
    hit = _BREAKS.get(key)
    if hit is not None and hit[0] is blocks:
        return hit[1]
    words = [
        block_words(block.kind, block.text, block.items, block.extra_word_texts())
        for block in blocks
    ]
    total = sum(words)
    found: list[Break] = []
    before = 0
    for index, block in enumerate(blocks):
        before += words[index]
        if block.kind != "paragraph" or not words[index]:
            continue
        if not _is_legal(index, blocks, words, before, total - before):
            continue
        score, reasons = _score(
            index,
            block.text,
            blocks,
            words,
            source_id=source_id,
            topic_shift_min=topic_shift_min,
        )
        found.append(
            Break(
                after_block=index,
                words_before=before,
                minutes_after=_minutes(total - before, words_per_minute),
                score=score,
                reasons=reasons,
            )
        )
    out = tuple(found)
    if len(_BREAKS) >= _BREAKS_MAX:
        _BREAKS.clear()
    _BREAKS[key] = (blocks, out)
    return out


def _minutes(words: int, words_per_minute: int) -> int:
    """Whole minutes to read `words` at a stated speed, rounded up and capped.

    `contracts.minutes.reading_minutes` states the same rule for the house speed; a
    rule that takes its speed as an argument cannot borrow that constant.
    """
    return min(MAX_READING_MINUTES, -(-words // words_per_minute))


def _is_legal(
    index: int,
    blocks: Sequence[BodyBlock],
    words: Sequence[int],
    words_before: int,
    words_after: int,
) -> bool:
    """Whether a cut after this paragraph is allowed at all.

    Three things make it illegal: too little for the reader to have read, a sentence that
    opens onto something the cut would not print, and no later word-bearing PARAGRAPH to
    continue with. A heading or a picture after the paragraph is not enough: the reader
    would meet a heading with no prose under it (ADR amendment 13 §3).
    """
    if words_before < MIN_WORDS_BEFORE or words_after <= 0:
        return False
    if not any(
        later.kind == "paragraph" and count > 0
        for later, count in zip(blocks[index + 1 :], words[index + 1 :], strict=False)
    ):
        return False
    return _last_mark(blocks[index].text or "") != ":"


def _score(
    index: int,
    text: str,
    blocks: Sequence[BodyBlock],
    words: Sequence[int],
    *,
    source_id: str = "",
    topic_shift_min: float = 0.02,
) -> tuple[int, tuple[BreakReason, ...]]:
    """The score of one legal break in milli, and the reasons that produced it."""
    score = 0
    reasons: list[BreakReason] = []
    following_divider = blocks[index + 1] if index + 1 < len(blocks) else None
    if following_divider is not None and following_divider.kind == "divider":
        score += SCORE_AUTHOR_DIVIDER
        reasons.append(
            BreakReason(
                code="author_divider",
                params={
                    "copies": following_divider.divider_copies or 1,
                    "source": source_id,
                },
            )
        )
    shift = _topic_shift(blocks, words, index)
    if shift > topic_shift_min:
        score += SCORE_TOPIC_SHIFT
        reasons.append(
            BreakReason(code="topic_shift", params={"before": round(shift, 3), "after": 0.0})
        )
    following = _next_printed(blocks, words, index)
    if following is not None and following.kind == "heading":
        score += SCORE_BEFORE_SUBHEAD
        reasons.append(BreakReason(code="before_subhead", params={"level": following.level or 1}))
    stop = _last_mark(text)
    trailing = _ends_ellipsis(text)
    if trailing:
        score += SCORE_ENDS_ELLIPSIS
        reasons.append(BreakReason(code="ends_ellipsis"))
    elif stop in _THOUGHT_STOPS:
        score += SCORE_ENDS_THOUGHT
        reasons.append(BreakReason(code="ends_thought", params={"mark": stop}))
    elif stop in _DASHES:
        score += SCORE_ENDS_DASH
        reasons.append(BreakReason(code="ends_dash", params={"mark": stop}))
    unclosed = _unclosed_quotes(text)
    if unclosed:
        score += SCORE_OPEN_QUOTE
        reasons.append(BreakReason(code="open_quote", params={"unclosed": unclosed}))
    if following is not None and following.kind in HANGS_OPEN_KINDS:
        score += SCORE_HANGS_OPEN
        reasons.append(BreakReason(code="hangs_open", params={"kind": following.kind}))
    if not reasons:
        reasons.append(BreakReason(code="plain_boundary"))
    return score, tuple(reasons)


def _topic_shift(blocks: Sequence[BodyBlock], words: Sequence[int], index: int) -> float:
    """How much less this paragraph shares with the next than with the previous one.

    A positive value means the argument turns here: the reader has reached an ending.
    The measure is shared content words only, so it needs no model and no network.
    """
    stop = frozenset(
        {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "of",
            "to",
            "in",
            "on",
            "at",
            "for",
            "from",
            "with",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "this",
            "that",
            "these",
            "those",
            "it",
            "its",
            "as",
            "by",
        }
    )

    def content(text: str) -> frozenset[str]:
        return frozenset(
            word for word in text.casefold().split() if len(word) > 3 and word not in stop
        )

    def overlap(first: str, second: str) -> float:
        left, right = content(first), content(second)
        if not left or not right:
            return 0.0
        return len(left & right) / len(left | right)

    before = ""
    for position in range(index - 1, -1, -1):
        if words[position] and blocks[position].kind == "paragraph":
            before = blocks[position].text or ""
            break
    after = _next_printed(blocks, words, index)
    return overlap(before, blocks[index].text or "") - overlap(
        blocks[index].text or "", after.text or "" if after is not None else ""
    )


def _next_printed(
    blocks: Sequence[BodyBlock], words: Sequence[int], index: int
) -> BodyBlock | None:
    """The next block that prints words, or `None` when the body prints no more.

    A picture between the paragraph and the block after it does not change what comes next:
    the reader turns the page onto the picture and then onto that block either way.
    """
    for block, count in zip(blocks[index + 1 :], words[index + 1 :], strict=False):
        if count:
            return block
    return None


def _before_closers(text: str, closers: frozenset[str]) -> str:
    """A text without the marks at its end that only close something earlier."""
    cut = len(text)
    while cut and text[cut - 1] in closers:
        cut -= 1
    return text[:cut]


def _last_mark(text: str) -> str:
    """The last mark a reader sees, with any closing quotes and brackets after it removed."""
    before = _before_closers(text.rstrip(), _CLOSING)
    return before[-1:] if before else ""


def _ends_ellipsis(text: str) -> bool:
    """Whether the paragraph trails off, with a character ellipsis or three dots."""
    before = _before_closers(text.rstrip(), _CLOSING - _ELLIPSIS)
    return before.endswith(("...", "\u2026"))


def _unclosed_quotes(text: str) -> int:
    """How many double quotations the paragraph leaves open, straight and curly together.

    Single quotes are not counted: an apostrophe and a single quotation mark are the same
    character in extracted text, so counting them would refuse good paragraphs.
    """
    return (text.count('"') % 2) + max(0, text.count("\u201c") - text.count("\u201d"))
