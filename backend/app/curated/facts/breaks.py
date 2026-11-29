"""State every honest place to cut a reading article's body, and score it.

A preview is the paper's elastic material: it fills a page with the source's own words, so
the flow must be able to ask a body for a length and take the best cut inside it (ADR-0088
amendment 10 §3).
A break is a paragraph boundary — a fact, never an edit of the text — carrying the words
before it, the minutes a reader has left, a score in milli and the reasons that built the
score, so the flow and the critic can say why this cut is the chosen one.
The never-rules come first and are absolute: a cut only ever falls after a paragraph, never
after a paragraph that ends with a colon, and never before the reader has 60 words.
The preferences then move the score: a break after the second to fourth paragraph, before a
subhead, or after a paragraph that ends a thought is worth more, and one that stops on a dash,
an ellipsis, an open quotation or in front of material the source hung off the paragraph is
worth less.
Every function here reads only the body it is handed, so the same rules judge a stored item
and a hand-made body alike.

A source table reaches this module as a `list` or a `code` block: `BlockKind` has no table
(`contracts.common`), and a quotation is its own `quote` block. An unbalanced double quote at
the end of a paragraph is scored down rather than refused, because extraction mangles
quotation marks and a refusal would strand good bodies; the "never inside a quotation" rule
holds through the block kind.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.breaks import Break, BreakReason
from app.curated.contracts.facts import BodyBlock

from .words import MAX_READING_MINUTES, block_words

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


# `Break` and `BreakReason` are contract models, re-exported so existing callers of
# `facts.breaks` keep one name for them and the builder can state them on `ItemFacts`.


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

    `words.reading_minutes` states the same rule for the house speed, which is a constant
    there; a fact that takes its speed as an argument cannot borrow it.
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
