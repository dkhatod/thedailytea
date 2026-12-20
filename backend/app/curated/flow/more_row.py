"""One row of the back page: an item's own words, its minutes, and the reason it is here.

`more_entries` owns which rows the page takes and how many; this module owns what one row is.
The split keeps the collector under its size ceiling and gives the row one home, so a new row
kind (a continuation today) is a branch here, not a longer chooser.

A row states one structured reason, never prose: `more.to_more` with `why` for a leftover,
`more.grouped_source` for a source printed as one keyed line, and `article.cut` for the
continuation of a story this paper cut (ruling D128).
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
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
    count: int | None = None,
    cut: CutRow | None = None,
) -> MoreEntry:
    """One row, with the one reason that put it on the page.

    `count` is set only for a source whose run is printed as one keyed line (decision 45): the
    row still belongs to one real item, so the critic can bind it and no synthetic id enters
    the plan. `cut` is the story's continuation: it states `article.cut` with the minutes
    printed and the minutes in full, whatever else More would have said about it.
    """
    length = printed_length(style, plan, item, short=True) if style is not None else Keyed("")
    if cut is not None:
        return _entry(item_id, desk_id, item, source, length, cut_reason(cut))
    if count is not None:
        words = style.labels.get("more.grouped", "{source} · {count} titles") if style else ""
        title = words.replace("{source}", source).replace("{count}", str(count))
        reason = Reason(
            kind="editor",
            code="more.grouped_source",
            params={
                "item": item_id,
                "desk": desk_id,
                "source": source or item.source_id,
                "count": count,
            },
        )
        return _entry(item_id, desk_id, item, source, length, reason, title=title)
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
    *,
    title: str | None = None,
) -> MoreEntry:
    return MoreEntry(
        item_id=item_id,
        desk_id=desk_id,
        source_id=item.source_id,
        title=item.title if title is None else title,
        source=source,
        length=length,
        reason=reason,
    )


__all__ = ["row"]
