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
        content = (block.text, block.items, block.by, block.level, block.picture)
        if any(value not in (None, "", []) for value in content):
            return "a divider carries no content"
    elif block.divider_copies is not None:
        return "only a divider states how many marks it replaced"
    return None


#: A cut must leave enough of a thought behind it to have ended one.
MIN_WORDS_BEFORE = 60
#: The paragraph ordinals a magazine prefers to break after (ADR-0088 amendment 10 §3).
PREFERRED_ORDINAL_FIRST = 2
PREFERRED_ORDINAL_LAST = 4
#: Scores are in thousandths of a point, so a later style weight can nudge one without
#: losing the ordering the rules state.
SCORE_PREFERRED_ORDINAL = 300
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


def block_words(kind: str, text: str | None, items: Iterable[str] | None) -> int:
    """The words of one body block: its text, or a list's items, or nothing."""
    if kind not in PROSE_KINDS:
        return 0
    return count_words(text, list(items) if items else None)


def state_breaks(
    blocks: Sequence[BodyBlock], *, words_per_minute: int, source_id: str = ""
) -> tuple[Break, ...]:
    """Every legal break in a body, in body order, each with its score and reasons.

    A body with no legal break returns `()`, which is the flow's cue to refuse the slot
    rather than print a truncated opening. Ties keep body order, so the caller that wants
    the best break in a range takes the first of the maximum.
    """
    if words_per_minute <= 0:
        raise ValueError("words_per_minute must be positive")
    words = [block_words(block.kind, block.text, block.items) for block in blocks]
    total = sum(words)
    found: list[Break] = []
    before = 0
    ordinal = 0
    for index, block in enumerate(blocks):
        before += words[index]
        if block.kind != "paragraph" or not words[index]:
            continue
        ordinal += 1
        if not _is_legal(index, blocks, words, before, total - before):
            continue
        score, reasons = _score(index, ordinal, block.text, blocks, words, source_id=source_id)
        found.append(
            Break(
                after_block=index,
                words_before=before,
                minutes_after=_minutes(total - before, words_per_minute),
                score=score,
                reasons=reasons,
            )
        )
    return tuple(found)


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
    ordinal: int,
    text: str,
    blocks: Sequence[BodyBlock],
    words: Sequence[int],
    *,
    source_id: str = "",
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
    if PREFERRED_ORDINAL_FIRST <= ordinal <= PREFERRED_ORDINAL_LAST:
        score += SCORE_PREFERRED_ORDINAL
        reasons.append(BreakReason(code="paragraph_ordinal", params={"ordinal": ordinal}))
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
