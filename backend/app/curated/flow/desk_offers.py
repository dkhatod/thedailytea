"""What a desk's night offers the chooser, in typed facts and the desk's own order.

ADR-0121 item 1: the material offers. A candidate's `needs` are predicates over these same typed
facts, so the offer and the ask are one vocabulary and nothing is measured twice. `directed`
answers whether the night names a form direction for the desk's letterhead; a plate needs one.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.style import Style


@dataclass(frozen=True)
class Offers:
    """What the night holds for one desk: the material every candidate is asked about.

    ADR-0121 item 1: the material offers. A candidate's `needs` are predicates over these
    same typed facts, so the offer and the ask are one vocabulary and nothing is measured
    twice. `items` is the desk's own count — the band ADR-0114 §3 counts, in the desk's own
    order, which is also the order a form deals its tape in.
    """

    desk: str = ""
    items: tuple[ItemFacts, ...] = field(default_factory=tuple)
    entries: tuple[Entry, ...] = field(default_factory=tuple)
    directed: bool = True
    """Whether the night names a form direction for this desk (a plate needs one)."""

    @property
    def count(self) -> int:
        """How many items the desk holds: a count band's own number."""
        return len(self.items)

    @property
    def pictures(self) -> int:
        """How many of those items state a picture at all, of any size."""
        return sum(1 for one in self.items if one.picture is not None)


def offers_of(
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style | None = None,
    *,
    directed: bool = True,
) -> Offers:
    """The material one desk offers tonight, in the desk's own order."""
    items = tuple(facts[one] for one in desk.item_ids if one in facts)
    entries = tuple(entry for item in items for entry in item.entries)
    return Offers(desk=desk.desk_id, items=items, entries=entries, directed=directed)
