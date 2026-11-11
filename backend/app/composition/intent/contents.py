"""What an edition says it is: what leads, what is inside, and what it could not carry.

The research's seven-question page has one gap the paper still has: **navigation** (TASK-DK0340).
A reader holding the paper cannot see what is in it — the briefs page that might have told them
exists only when a story was held, which is the case it does not cover. This module writes the
record an index sheet reads, and it writes it from the **finished pages**: every number comes from
the page row's own `number`, so inserting or removing a page moves the listings with it and no row
can name a page the artifact does not print. That is the `relocated` discipline — resolve against
the finished artifact, never against a counter incremented while building it.

**Three keys on every row** (`item`, `title`, `page`), with `None` where the fact does not exist:
a held story has no page, and saying so is the honest record. Nothing here is inferred from a
position in a list, and nothing is invented for an edition that printed one piece.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

__all__ = ["attach", "contents_for"]


def contents_for(pages: Sequence[Mapping[str, Any]], contract: Any) -> dict[str, Any]:
    """The edition's own contents: its lead, the pieces inside it, and what it held back.

    `pages` is the surface as the plan will draw it — this is called **after** the sheets are
    assembled, which is what makes each listing's page number the page the reader will turn to.
    A piece is listed once, on the page it opens: the first page whose `segment` names it.
    """
    inside: list[dict[str, Any]] = []
    seen: set[tuple[str, Any]] = set()
    for row in pages:
        if not row.get("regions"):
            continue
        segment = row.get("segment") or {}
        title = str(segment.get("title") or "")
        if not title:
            continue
        marker = (title, segment.get("start"))
        if marker in seen:
            continue
        seen.add(marker)
        inside.append(
            {
                "item": row.get("item"),
                "title": title,
                "page": int(row["number"]),
                "kind": segment.get("kind"),
            }
        )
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


def attach(pages: list[Mapping[str, Any]], contract: Any) -> dict[str, Any]:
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
