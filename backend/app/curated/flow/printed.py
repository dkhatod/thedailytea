"""One paper-wide authority for the ids a printed page really carries."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.curated.contracts.editorial import EditorialPlan

from .placements import Placement as Placement
from .placements import placements as placements
from .placements import printed_order as printed_order


@dataclass(frozen=True)
class PrintedIds:
    """The ids the paper will print, from real emitted material, never intent."""

    ids: frozenset[str]

    def includes(self, item_id: str) -> bool:
        return item_id in self.ids

    def adding(self, item_ids: Sequence[str]) -> PrintedIds:
        return PrintedIds(self.ids | frozenset(item_ids))

    @classmethod
    def of_sections(
        cls, sections: Sequence[object], plan: EditorialPlan | None = None
    ) -> PrintedIds:
        """Ids a section already owns: its head, rows, composed filler and pairings.

        This is the authority while the paper is being built, before pages exist. A
        feature or a pairing is placed by the pour later, so the plan states it here.
        """
        found: set[str] = set()
        if plan is not None:
            found.update(feature.item_id for feature in plan.features)
            found.update(item_id for pair in plan.pairings for item_id in pair.item_ids)
        for section in sections:
            for part in getattr(section, "head", ()):
                item_id = getattr(part, "item_id", None)
                if item_id:
                    found.add(item_id)
            for item in getattr(section, "items", ()):
                item_id = getattr(item, "item_id", None)
                if item_id:
                    found.add(item_id)
            pages = getattr(section, "pages", None)
            for item_id in getattr(pages, "ids", ()) or ():
                found.add(item_id)
        return cls(frozenset(found))

    @classmethod
    def of_pages(cls, pages: Sequence[Any]) -> PrintedIds:
        """Ids the composed pages really carry; an index page is not an extra print."""
        return cls(frozenset(printed_order(pages)))
