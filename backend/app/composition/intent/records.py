"""The three records a segmentation is made of: a piece, a seam, and an exclusion.

They are their own module because two passes build them: `segments.py` finds the boundaries and
partitions the payload, and `furniture.py` gives each block of a closing run its disposition.
A record is data with no rule in it, so the rule that made one is named in its `Reason`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.composition.intent.terms import Reason


def block_text(block: Mapping[str, Any]) -> str:
    """The block's own words: `text`, and nothing else. An alt is a name for a picture."""
    return str(block.get("text") or "")


@dataclass(frozen=True)
class Segment:
    """One run of blocks that belongs to one piece of material."""

    kind: str
    start: int
    end: int
    title: str | None
    evidence: Reason

    @property
    def blocks(self) -> tuple[int, ...]:
        return tuple(range(self.start, self.end))

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "title": self.title,
            "blocks": self.end - self.start,
            "evidence": self.evidence.as_dict(),
        }


@dataclass(frozen=True)
class Gap:
    """A seam the rules cannot establish. The owner is kept; the seam is named.

    Usually a boundary question ("is a new section starting here?"), and also the exclusion
    question a closing run raises about a block inside it ("is this the platform's trailer or the
    item's text?"). Both keep the block where it was and say what could not be decided, so a seam
    is never a silent removal.
    """

    at: int
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"at": self.at, "reason": self.reason.as_dict()}


@dataclass(frozen=True)
class Exclusion:
    """A segment this slice does not print, with the reasons in order.

    `evidence` is the boundary the exclusion belongs to, when there is one: a sponsor banner heads
    an item, a paid run interrupts a piece, a prompt sits inside a closing run. A divider claims no
    boundary — the space it leaves closes up — so its evidence is None rather than a boundary code
    for a seam nobody claimed.
    """

    kind: str
    start: int
    end: int
    reason: Reason
    evidence: Reason | None = None
    #: The item whose body `start`/`end` index. Empty on a one-item edition, where there is only
    #: one body to mean (TASK-DK0291); set as soon as an edition can print several, so a check never
    #: applies one item's exclusion to another item's blocks.
    item: str = ""

    @property
    def evidence_codes(self) -> tuple[str, ...]:
        if self.evidence is None:
            return (self.reason.code,)
        return (self.evidence.code, self.reason.code)

    @property
    def blocks(self) -> tuple[int, ...]:
        return tuple(range(self.start, self.end))

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "blocks": self.end - self.start,
            "codes": list(self.evidence_codes),
            "reason": self.reason.as_dict(),
            "evidence": self.evidence.as_dict() if self.evidence is not None else None,
        }
