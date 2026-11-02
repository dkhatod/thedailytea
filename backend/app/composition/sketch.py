"""Sample supply for the preview's *sketch* question (ADR-0047 §3).

A section's `pages` is an allowance, not a promise, so a reader with three
stories and an allowance of ten pages cannot see the shape they are designing
(ADR-0047 §3). The sketch answers it the only way this codebase allows: the
*composer* composes it. Placeholder text drawn by the pane would be a second
renderer that drifts from the sheet the press prints (RULE-006), so instead the
pool is enlarged before selection runs. Every cap, page budget, look and measure
stays the real one; only the supply is pretend, and nothing is written
(`ComposeService.plan` writes nothing).

A copy keeps its source, its type and the *structure* of its payload — the same
body block kinds, the same picture aspect — and rewrites only the words. That is
what makes the drawing trustworthy: the rows a sketch sheet reserves are the rows
the press would reserve for text of that length. A copy takes a fresh item id and
a fresh canonical URL, which keeps it clear of the claim check, the duplicate
check and the seen set.

All of it is deterministic: the same pool and the same round draw the same
sketch, which is what lets the preview cache an answer per (mode, draft) and lets
a screenshot test compare pixels.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any

from app.repositories.editions import PoolCandidate

# Enough candidates to meet every allowance a layout may ask for — a ten-page
# section of stories can want about eighty — with slack for caps that cut by
# rank.
# Bounded, so a huge real pool is not doubled for nothing.
SKETCH_TARGET = 120

# Headline and paragraph lengths, cycled by copy so a sketch is not forty copies
# of one story: a two-word slug, a five-word label, a full headline. Measures
# come from these lengths, so they must vary like real copy does.
HEADLINE_WORDS = (3, 6, 9, 5, 12, 7, 4, 8)
PARAGRAPH_WORDS = (38, 74, 55, 96, 22, 63, 118, 47)

# The body block kinds that carry the text a sheet measures. Mirrors
# `app.composition.measure`, which owns the rule; a block it cannot measure is
# kept as-is here too.
_TEXT_BLOCKS = frozenset({"paragraph", "heading", "quote", "code"})

# Plausible newspaper words. Not stored, not searched: they exist to be measured.
_WORDS = (
    "council",
    "review",
    "harbour",
    "council",
    "budget",
    "vote",
    "committee",
    "school",
    "bridge",
    "market",
    "hospital",
    "transit",
    "library",
    "garden",
    "report",
    "plan",
    "delay",
    "grant",
    "survey",
    "hearing",
    "union",
    "port",
    "river",
    "museum",
    "theatre",
    "stadium",
    "clinic",
    "shelter",
    "farm",
    "district",
    "measure",
    "proposal",
    "debate",
    "record",
    "winter",
    "harvest",
)


def sketch_pool(pool: list[PoolCandidate], *, target: int = SKETCH_TARGET) -> list[PoolCandidate]:
    """The reader's own items, copied and reworded until `target` is met.

    The originals come first and are returned unchanged, so a section that can
    already fill itself prints its own stories before any copy appears. Copies
    then cycle through the pool, so a one-source paper repeats A, B, C, A, B, C
    with different words, rather than block-duplicating one item.
    """
    if not pool:
        return []
    out = list(pool)
    round_ = 2
    while len(out) < target:
        for cand in pool:
            if len(out) >= target:
                break
            out.append(_copy(cand, round_))
        round_ += 1
    return out


def _copy(cand: PoolCandidate, round_: int) -> PoolCandidate:
    ref = cand.ref
    # Deterministic ids: the same pool draws the same sketch twice.
    seed = uuid.uuid5(uuid.NAMESPACE_URL, f"sketch:{round_}:{ref.item_id}")
    url = ref.canonical_url
    if url is not None:
        url = f"{url}?sketch={round_}"
    index = round_ - 2
    title = _headline(seed, index)
    return PoolCandidate(
        ref=replace(
            ref,
            item_id=seed,
            item_version_id=uuid.uuid5(seed, "version"),
            canonical_url=url,
        ),
        source_id=cand.source_id,
        title=title,
        url=cand.url,
        payload=_reworded(cand.payload, seed, index),
        item_type=cand.item_type,
    )


def _headline(seed: uuid.UUID, index: int) -> str:
    count = HEADLINE_WORDS[index % len(HEADLINE_WORDS)]
    words = _words_between(seed, count)
    return words[0].upper() + words[1:] if words else "Sample story"


def _reworded(payload: dict[str, Any], seed: uuid.UUID, index: int) -> dict[str, Any]:
    """The same payload, block for block, with new words in every text block."""
    body = payload.get("body")
    if not isinstance(body, list):
        return payload
    out: list[Any] = []
    text_at = 0
    for block in body:
        if not isinstance(block, dict):
            out.append(block)
            continue
        kind = block.get("kind")
        if kind == "list" and isinstance(block.get("items"), list):
            out.append(
                {
                    **block,
                    "items": [
                        _sentence(uuid.uuid5(seed, f"item{text_at}:{at}"), 6)
                        for at in range(len(block["items"]))
                    ],
                }
            )
        elif kind in _TEXT_BLOCKS and isinstance(block.get("text"), str):
            words = PARAGRAPH_WORDS[(index + text_at) % len(PARAGRAPH_WORDS)]
            if kind == "heading":
                words = HEADLINE_WORDS[(index + text_at) % len(HEADLINE_WORDS)]
            out.append({**block, "text": _sentence(uuid.uuid5(seed, f"block{text_at}"), words)})
        else:
            # Pictures, embeds, anything else: kept as-is, so the rows they
            # reserve are the rows the real item reserved.
            out.append(block)
        text_at += 1
    return {**payload, "body": out}


def _words_between(seed: uuid.UUID, count: int) -> str:
    return " ".join(_word(uuid.uuid5(seed, f"w{at}")) for at in range(count))


def _sentence(seed: uuid.UUID, count: int) -> str:
    words = [_word(uuid.uuid5(seed, f"w{at}")) for at in range(max(1, count))]
    return " ".join(words).capitalize() + "."


def _word(seed: uuid.UUID) -> str:
    return _WORDS[seed.int % len(_WORDS)]
