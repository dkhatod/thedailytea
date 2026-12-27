"""`PoolCandidate` and `PoolRead`: the pool's row and result shapes (split from `editions.py`).

A shape the repository returns and the composer reads; keeping them beside the read keeps
`editions.py` inside its recorded budget. The read itself stays in `editions.py`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.item_ref import ItemRef


@dataclass(frozen=True)
class PoolCandidate:
    """A pool candidate plus the snapshot fields cut rows need."""

    ref: ItemRef
    source_id: uuid.UUID
    title: str | None
    url: str | None
    # The item version's payload. The layout solve measures the text it holds;
    # it is never stored in the edition.
    payload: dict[str, object]
    # why: replay recipe freezes the stored version's content identity · R1 replay
    content_hash: bytes
    content_hash_version: int = 1
    # why: item_type names the item's default look · ADR-0093
    # that builds a candidate by hand (a test of selection) need not name one.
    item_type: str = "article"

    def __post_init__(self) -> None:
        if not isinstance(self.content_hash, bytes) or len(self.content_hash) != 32:
            raise ValueError("a pool candidate content_hash is a 32-byte digest")


@dataclass(frozen=True)
class PoolRead:
    """The pool, and what the paywall gate refused on the way in.

    `candidates` is the **printable** supply: an item whose stored body is not
    the whole post is not in it (docs/composition-engine-decisions.md). The gate lives here,
    not in a selection step: four passes read the pool independently (`select`, the archive
    fill, the hand-back, the sketch), and one forgetting the rule would print half a story.

    `refused` is what the gate turned away, kept for their **counts** only:
    selection scopes them to a section (its feed, its window, the seen set), so
    the preview can say why that section is short. Nothing may place one; they
    are not candidates, and `candidates` is the only supply a placement reads.

    `refused_counts` is the same set tallied by source alias. The edition
    freezes it into its source snapshot, which is an audit fact about the store
    ("this source holds N items the paper will not print"), not a claim about any
    one section.
    """

    candidates: list[PoolCandidate]
    refused: list[PoolCandidate]
    refused_counts: dict[str, dict[str, int]]
