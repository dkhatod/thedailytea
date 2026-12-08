"""The steep's offer pool: one rendition's stills, with spend tracking.
The owner's uniqueness law states the shape: one source still is at most one
placement per rendition, so a spent still is removed from the pool and every
later offer sees a smaller pool. The pool is the state the negotiation runs on;
the negotiation never spends a still it did not take.
Content identity is the dedupe key, never the file name: the mock's E/F defect
was one file shipped under two names (`mo-songs-2.jpg` and
`plate-hero-20min-songs.jpg`, one md5). Two addresses that measure to the same
fingerprint are the same still, and the pool refuses the second by structured
reason so the colophon can say what it removed and why.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import PictureFacts


@dataclass(frozen=True)
class BeatStill:
    """One picture the negotiation may place, with the one measured record."""

    item_id: str
    block_index: int
    url: str
    facts: PictureFacts
    #: The story's salience for this still, in [0, 1]. The ranker owns the
    #: number; the core only spends it.
    salience: float


def content_identity(still: BeatStill) -> object:
    """The still's content identity: the digest of its own bytes, when ingest measured
    one, else the measured fingerprint (size, palette ink, colour).

    One file under two names digests identically, so the pool sees one still, not two —
    the key the mock's E/F defect (one md5, two names) proved missing. The fingerprint
    fallback states its collision mode in GAP-11: two distinct files of the same size and
    ink collide; until ingest carries the digest everywhere, the fingerprint is the key.
    An unmeasured picture cannot be placed (the scene gate refuses it), so its identity
    never decides a spend.
    """
    capacity = still.facts.capacity
    palette = still.facts.palette
    ink = palette.ink if palette is not None else None
    exact = still.facts.content_hash
    if exact is not None:
        return exact
    return ("fingerprint", capacity.px_w, capacity.px_h, ink, still.facts.colour)


@dataclass
class BeatPool:
    """One rendition's stills. `offers` shrinks as the negotiation spends."""

    total: int
    offers: list[BeatStill]
    refusals: list[Reason]

    def __init__(self, stills: list[BeatStill], *, dedupe: bool = True) -> None:
        self.total = len(stills)
        self.offers: list[BeatStill] = []
        self.refusals: list[Reason] = []
        seen: dict[object, BeatStill] = {}
        for still in stills:
            if dedupe:
                identity = content_identity(still)
                first = seen.get(identity)
                if first is not None:
                    self.refusals.append(
                        Reason(
                            kind="layout",
                            code="beat.duplicate_source",
                            params={
                                "item": still.item_id,
                                "block": still.block_index,
                                "first_item": first.item_id,
                                "first_block": first.block_index,
                            },
                        )
                    )
                    continue
                seen[identity] = still
            self.offers.append(still)

    @property
    def spent(self) -> int:
        return self.total - len(self.offers) - len(self.refusals)

    def take(self, still: BeatStill) -> None:
        """Spend one offered still. The pool shrinks; the spend is final."""
        self.offers.remove(still)

    def refuse(self, still: BeatStill) -> None:
        """Remove one offered still the layout will not place, so it offers no later slot.

        A still the head refused for a measured reason (the picture is taller than the
        negotiated share) is spent the same way a placement spends it: the edition's
        uniqueness law is about files on pages, and a refused still prints where the
        author placed it — it may not ride the flow's slot into a second placement.
        """
        if still in self.offers:
            self.offers.remove(still)
