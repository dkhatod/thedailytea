"""MVP rankers (docs/composition.md §3).

A ranker **orders** candidates; it does not filter. Filtering lives in the
declarative pipeline. A ranker **must return a reason for every item** — the
contract test (`backend/tests/test_rankers.py`) enforces this for every
registered ranker. Rankers do no I/O: they read their inputs and return.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.composition.pipeline import ItemRef

__all__ = [
    "RankContext",
    "Ranked",
    "Ranker",
    "get_ranker",
    "newest_first",
    "source_priority",
]


@dataclass(frozen=True, slots=True)
class RankContext:
    """What a ranker may read. The clock is the composer's injected clock."""

    section_key: str
    now: datetime
    profile_id: uuid.UUID
    source_priorities: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class Ranked:
    """One ranked candidate. `reasons` must be non-empty ({kind, code, params})."""

    item_version_id: uuid.UUID
    score: float
    reasons: tuple[dict[str, object], ...]


class Ranker(Protocol):
    async def rank(
        self,
        candidates: Sequence[ItemRef],
        ctx: RankContext,
    ) -> list[Ranked]: ...


def _reason(code: str, **params: object) -> dict[str, object]:
    return {"kind": "rule", "code": code, "params": params}


class newest_first:
    """Newest by the window clock (`coalesce(published_at, first_seen_at)`)."""

    async def rank(
        self,
        candidates: Sequence[ItemRef],
        ctx: RankContext,
    ) -> list[Ranked]:
        ordered = sorted(candidates, key=lambda c: c.clock, reverse=True)
        return [
            Ranked(
                item_version_id=c.item_version_id,
                score=0.0,
                reasons=(_reason("rank_newest", section=ctx.section_key),),
            )
            for c in ordered
        ]


class source_priority:
    """Source priority descending, then newest. Unknown aliases rank 1."""

    async def rank(
        self,
        candidates: Sequence[ItemRef],
        ctx: RankContext,
    ) -> list[Ranked]:
        ordered = sorted(
            candidates,
            key=lambda c: (ctx.source_priorities.get(c.source_alias, 1), c.clock),
            reverse=True,
        )
        return [
            Ranked(
                item_version_id=c.item_version_id,
                score=float(ctx.source_priorities.get(c.source_alias, 1)),
                reasons=(_reason("rank_priority", alias=c.source_alias),),
            )
            for c in ordered
        ]


# --- Registry ---------------------------------------------------------------
# The layout's `rank` value maps to a ranker instance. The MVP ships exactly
# these two (docs/composition.md §3); a new ranker is a new entry plus a
# contract test — additive, not a core change.

RANKERS: dict[str, Ranker] = {
    "newest_first": newest_first(),
    "source_priority": source_priority(),
}


def get_ranker(name: str) -> Ranker:
    """Resolve a layout `rank` value. Unknown names are a layout bug: loud."""
    try:
        return RANKERS[name]
    except KeyError:
        raise KeyError(f"unknown ranker: {name!r}") from None
