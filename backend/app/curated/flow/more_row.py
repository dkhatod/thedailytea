"""One row of the back page: an item's own words, its minutes, and the reason it is here."""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .column_items import printed_length
from .keyed import Keyed
from .more_cuts import CutRow
from .more_cuts import reason as cut_reason
from .more_entries import MoreEntry


def row(
    plan: EditorialPlan,
    item: ItemFacts,
    *,
    item_id: str,
    desk_id: str,
    rank: int,
    why: str,
    source: str,
    style: Style | None,
    cut: CutRow | None = None,
    cut_numbers: Mapping[str, LedgerNumber] | None = None,
) -> MoreEntry:
    """One row, with the one reason that put it on the page."""
    length = (
        printed_length(style, plan, item, short=True, cut_numbers=cut_numbers)
        if style is not None
        else Keyed("")
    )
    if cut is not None:
        return _entry(item_id, desk_id, item, source, length, cut_reason(cut))
    reason = Reason(
        kind="editor",
        code="more.to_more",
        params={
            "item": item_id,
            "desk": desk_id,
            "source": source or item.source_id,
            "source_id": item.source_id,
            "rank": rank,
            "why": why,
        },
    )
    return _entry(item_id, desk_id, item, source, length, reason)


def _entry(
    item_id: str,
    desk_id: str,
    item: ItemFacts,
    source: str,
    length: Keyed,
    reason: Reason,
) -> MoreEntry:
    return MoreEntry(
        item_id=item_id,
        desk_id=desk_id,
        source_id=item.source_id,
        title=item.title,
        source=source,
        length=length,
        reason=reason,
    )


__all__ = ["row"]
