"""The pictures this run cannot serve, refused the way ingest refuses a file it could not fetch.

A page states a photograph from facts measured long ago; a *run* — a rehearsal that shoots the
night offline, a probe, an export — may have no file behind one of those addresses. The reader
then draws the loader's dashed `NO PICTURE` box in the frame's place, and a reader reads that as
*broken* (ADR-0121: if nothing fits, change the layout, never force material).

So the run states what it cannot serve, and this module turns that statement into the one fact the
engine already obeys: a picture the picture desk refuses (`PictureRefusal`, here `missing_file`,
the code ingest writes when a file was not there). Every negotiation that already answers a refused
picture then answers this one — the cover takes `type-only` (`covers.json`), a plate or a column
picture drops out and the words take the measure, a board refuses a cell with no picture — and none
of them needs to learn about a cache.

Two things this module will not do. It never invents a picture, a grey box or a caption that
pretends: a withdrawn picture keeps its measured facts and gains a refusal, so nothing about it
becomes printable content. And it decides nothing about a picture that was *already* refused: that
absence has its own cause, recorded by the picture desk, and a run's capability is not a second
reason for it.

The reason a withdrawal states is `material.picture.absent {item, url}` — the material's own kind
of reason, naming the item and the address — once per item, so the colophon can say why the page
it printed is text-led.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

from .common import Reason
from .facts import ItemFacts, Picture
from .picture_facts import with_refusal
from .renditions import identity

#: The refusal a run's own capability states: the same code ingest writes for a file it could not
#: fetch, so the page needs no second vocabulary for "absent".
ABSENT = "missing_file"

#: The one reason a withdrawal states.
ABSENT_REASON = "material.picture.absent"


def stem(url: str | None) -> str:
    """The identity of one photograph across the widths its host serves it at (`renditions`)."""
    return identity(url)


@dataclass(frozen=True)
class Withdrawal:
    """One run's pool, with the pictures it cannot serve refused, and why it says so."""

    items: dict[str, ItemFacts] = field(default_factory=dict)
    reasons: tuple[Reason, ...] = ()

    def __len__(self) -> int:
        return len(self.reasons)


def withdraw(items: Mapping[str, ItemFacts], cannot_serve: Collection[str]) -> Withdrawal:
    """The pool with every picture whose file this run cannot serve refused as `missing_file`.

    `cannot_serve` holds addresses, in any of the widths their hosts serve (`stem` is the
    comparison, so a page's `w_431` and a source's `w_1456` are one picture). An empty collection
    is the ordinary case — a run with every file it needs — and returns the pool untouched, so a
    pictured paper is the paper it was.
    """
    wanted = {stem(url) for url in cannot_serve if url}
    if not wanted:
        return Withdrawal(items=dict(items))
    kept: dict[str, ItemFacts] = {}
    reasons: list[Reason] = []
    for item_id, item in items.items():
        picture, named = _refused(item.picture, wanted), None
        if picture is not item.picture:
            named = (item.picture.url if item.picture is not None else None) or None
        body = []
        for block in item.body:
            inner = _refused(block.picture, wanted)
            if inner is block.picture:
                body.append(block)
                continue
            body.append(block.model_copy(update={"picture": inner}))
            named = named or (block.picture.url if block.picture is not None else None)
        if named is None:
            kept[item_id] = item
            continue
        kept[item_id] = item.model_copy(update={"picture": picture, "body": body})
        reasons.append(
            Reason(kind="material", code=ABSENT_REASON, params={"item": item_id, "url": named})
        )
    return Withdrawal(items=kept, reasons=tuple(reasons))


def _refused(picture: Picture | None, wanted: set[str]) -> Picture | None:
    """The picture, refused as absent, when this run cannot serve its file and nobody else has.

    A picture the picture desk already refused keeps its own cause: a headshot is still a headshot
    on a run whose cache is cold, and a run's capability is not a second reason for the same
    absence. `None` (an item with no picture at all) is not a withdrawal either.
    """
    if picture is None or stem(picture.url) not in wanted:
        return picture
    if picture.facts.affordance.refusal is not None:
        return picture
    return picture.model_copy(update={"facts": with_refusal(picture.facts, ABSENT)})


__all__ = ["ABSENT", "ABSENT_REASON", "Withdrawal", "stem", "withdraw"]
