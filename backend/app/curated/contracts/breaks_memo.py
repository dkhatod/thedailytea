"""The legal breaks of one body, memoised by the body object and every parameter read.

Split out of `contracts/breaks.py` (which sat at its recorded budget) so the scanner and the
bounded identity memo stay one small module; `breaks.py` imports `state_breaks` back, so every
caller and test that reads it there is unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from .breaks import Break, _is_legal, _minutes, _score, block_words

if TYPE_CHECKING:
    from .facts import BodyBlock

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
