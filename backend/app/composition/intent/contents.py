"""What an edition says it is: what leads, what is inside, and what it could not carry.

The research's seven-question page has one gap the paper still has: **navigation** (TASK-DK0340).
A reader holding the paper cannot see what is in it — the briefs page that might have told them
exists only when a story was held, which is the case it does not cover. This module writes the
record an index sheet reads, and it writes it from the **finished pages**: every number comes from
the page row's own `number`, so inserting or removing a page moves the listings with it and no row
can name a page the artifact does not print. That is the `relocated` discipline — resolve against
the finished artifact, never against a counter incremented while building it.

**The traversal is over the rows the sheets draw, and over their regions.** A page can open a
second story at its foot (`placement.opening_join`): on `mixed-day` A4, page 3 prints item-01's
title under item-00's continuation, so the page's own `segment` names item-00 while the *region*
that opens item-01 is on the same sheet. Reading the page's segment listed the piece one page late
— every folio after the first was +1, and two opening pages were missing entirely — so the index
reads each page's regions: the region whose `blocks.title` is not empty, whose `item` is that item,
and on the sheet whose `number` the reader will turn to (`TASK-DK0347`).

**Three keys on every row** (`item`, `title`, `page`), with `None` where the fact does not exist:
a held story has no page, and saying so is the honest record. Nothing here is inferred from a
position in a list, and nothing is invented for an edition that printed one piece.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

__all__ = ["attach", "contents_for", "index_sheet"]


def _openings(pages: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every sheet that **opens** a piece, read from the regions the sheets draw.

    A sheet's own `segment` is the identity of the item it is numbered for, and a shared sheet
    carries a second story's opening as a **region** (`placement.opening_join`): so the opening is
    the region whose `item` is that story, whose `blocks.title` is not empty, and which sits on a
    content sheet. The first such region per item wins — a piece opens once — and each listing's
    `page` is the sheet's own `number`, never a counter (`TASK-DK0347`).
    """
    from app.composition.intent.contract import EDITION_PAGES

    # The kind a listing prints is the item's own segment kind, read from the **first** sheet of
    # that item: a piece's later sheets carry their own sections' kinds, and a dictionary that let
    # the last one win named the lead a section.
    kinds: dict[str, Any] = {}
    for row in pages:
        if row.get("segment"):
            kinds.setdefault(str(row.get("item")), (row.get("segment") or {}).get("kind"))
    inside: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in pages:
        if str(row.get("role")) in EDITION_PAGES:
            # The index sheet lists the paper and the close says what it could not carry: neither
            # is a piece a reader turns to, so neither lists itself (`TASK-DK0347`).
            continue
        for region in row.get("regions") or ():
            item = str(region.get("item") or "")
            title = str((region.get("blocks") or {}).get("title") or "")
            if not item or not title or item in seen:
                continue
            seen.add(item)
            inside.append(
                {
                    "item": region.get("item"),
                    "title": title,
                    "page": int(row["number"]),
                    "kind": kinds.get(item),
                }
            )
    return inside


def contents_for(pages: Sequence[Mapping[str, Any]], contract: Any) -> dict[str, Any]:
    """The edition's own contents: its lead, the pieces inside it, and what it held back.

    `pages` is the surface as the plan will draw it — this is called **after** the sheets are
    assembled, which is what makes each listing's page number the page the reader will turn to,
    and what makes a shared sheet's second opening land on the sheet that prints it.
    """
    inside = _openings(pages)
    held = [
        {
            "item": str(row.item),
            "title": str(row.title or ""),
            # It did not print, and the record says so rather than borrowing a page number.
            "page": None,
            "reason": row.reason.as_dict(),
        }
        for row in getattr(contract, "held", ())
    ]
    # The rows this line needs, and what it will actually show: the sheet draws the line inside the
    # span the plan reserved, so the count has to be the plan's and not the sheet's (`TASK-DK0351`).
    from app.composition.inside_line import INSIDE_ENTRIES_PER_ROW, inside_line_rows

    capacity = INSIDE_ENTRIES_PER_ROW * inside_line_rows(len(inside))
    showed = inside[:capacity] if inside else []
    return {
        "lead": inside[0] if inside else None,
        "inside": inside,
        "rows": inside_line_rows(len(inside)),
        "showing": len(showed),
        "more": len(inside) - len(showed),
        "held": held,
        "sheets": len(pages),
        "content_sheets": sum(1 for row in pages if row.get("regions")),
    }


def index_sheet(row: dict[str, Any]) -> dict[str, Any]:
    """The index sheet's row, as the plan draws it: no region, no ink, and a record to come.

    A sheet that states the edition prints no story, so it has no region and no measured ink — and
    `regions` is an empty list rather than a missing key, because every consumer of a page reads
    it. The `index` record is filled by `attach` once every sheet is numbered: a page that lists
    pages cannot know their numbers before they have them (`TASK-DK0340`). One author for the shape,
    here beside the record that fills it.
    """
    return {
        **row,
        "index": None,
        "regions": [],
        "used_px": 0.0,
        "overflow_px": 0.0,
        "fits": True,
    }


def attach(pages: list[dict[str, Any]], contract: Any) -> dict[str, Any]:
    """Resolve the record and put it on the sheet that draws it: one author, one call.

    Called after every sheet exists, so the listings name the pages the reader will turn to. The
    index **sheet** states the record; the record is what makes the sheet honest, and a caller that
    had to assign it would be a second place the two could drift (TASK-DK0340).
    """
    record = contents_for(pages, contract)
    for row in pages:
        if row.get("role") == "index":
            row["index"] = record
    return record
