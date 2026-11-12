"""What a sheet that prints no region says it spends (TASK-DK0357).

A page with regions states its height in `used_px`: the sum of the blocks it sets. The **index** and
the **close** print no region — they set a listing, a counts line, and the links to what the edition
held — and they stated `used_px: 0.0`. So nothing could charge them: 54px and 101px of drawn rows
were accounted for nowhere, and the only number near them, `reserve_px`, is the **role's** furniture
budget. Reading a budget as content charged a 54px sheet 243.3px, and a plan that charges the wrong
number is a plan a critic cannot argue with.

Two rules keep this honest:

* **the sum is stated, not the number.** `sheet_px` names every part and `used_px` is their sum, so
  the height can be audited line by line and cannot drift from what it describes.
* **the head is the reserve's.** `index` and `close` are in `furniture.HEAD_ALWAYS`, so
  `furniture.reserve` prices the headline before its words exist. A part named for the head would be
  a second author for the same pixels; `reserve_px + used_px` is the sheet's ink, the sum a reading
  page states.

Each row costs one line of the page's own stated unit (`row_px`): the same unit a reading page's
blocks are charged in. A sheet that prints no row keeps `used_px: 0.0` and states no parts - a
number for nothing is a charge for nothing.
"""

from __future__ import annotations

from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.briefs import briefs_height, briefs_that_fit

__all__ = ["SHEET_PARTS", "charge_close", "charge_index", "charge_rows"]

#: The parts the sheet's own height is the sum of. **`reserve_px` is deliberately absent** - it is
#: the role's furniture budget, and a sheet that added it to its content would charge the same
#: pixels twice. So is the headline: the reserve holds it (`furniture.HEAD_ALWAYS`).
SHEET_PARTS: Final[tuple[str, ...]] = (
    "entries_px",
    "counts_px",
    "links_px",
    "briefs_px",
)


def charge_rows(
    row: dict[str, Any],
    *,
    room: float,
    entries: int = 0,
    counts: int = 0,
    links: int = 0,
) -> None:
    """State the parts, their sum, and what the sum does to the page's room.

    One author for the three, so the page's `used_px`, the parts it is the sum of, and its
    `overflow_px`/`fits` cannot disagree. `room` is `furniture.capacity_for(box, role)`: the page's
    own capacity after its furniture, exactly what a page with regions is held to.
    """
    if entries + counts + links <= 0 and not row.get("briefs_px"):
        return
    line = float(row.get("row_px") or 0.0)
    row["sheet_px"] = {
        "entries_px": round(entries * line, 1),
        "counts_px": round(counts * line, 1),
        "links_px": round(links * line, 1),
        "briefs_px": round(float(row.get("briefs_px") or 0.0), 1),
    }
    row["used_px"] = round(sum(row["sheet_px"][name] for name in SHEET_PARTS), 1)
    row["overflow_px"] = round(max(0.0, row["used_px"] - room), 1)
    row["fits"] = row["overflow_px"] <= 0.0


def charge_index(row: dict[str, Any], *, room: float) -> None:
    """The index sheet: one line per story inside the edition, and one per story it held.

    Read from the record the finished sheets filled (`contents.attach`), because the rows it prints
    are the listings those sheets resolved - so the charge cannot name a listing the sheet does not
    draw. A held story is a line too: the index says what is *not* in the edition.
    """
    record = row.get("index") or {}
    charge_rows(
        row,
        room=room,
        entries=len(record.get("inside") or ()) + len(record.get("held") or ()),
    )


def charge_close(row: dict[str, Any], *, box: Any) -> None:
    """The close sheet: its doors, the line that counts the edition, one line per held story.

    The door cap prices the doors against the room the **ledger leaves**, not against the whole
    role budget: three doors at 220px and six ledger lines are 847.5px of a 722.7px close, so a page
    that kept its doors by forgetting its ledger was a page drawn past its box. A door it cannot
    hold is stated in `briefs_capped` - never a held story on the floor, because `list` still names
    every one of them.
    """

    room = furniture.capacity_for(box, str(row["role"]))
    counts = 1 if row.get("counts") else 0
    links = len(row.get("archive") or ()) + len(row.get("list") or ())
    doors = row.get("briefs") or []
    kept = briefs_that_fit(box, doors, room - (counts + links) * float(row["row_px"]))
    if len(kept) != len(doors):
        row["briefs"] = kept
        row["briefs_capped"] = [brief["item"] for brief in doors[len(kept) :]]
    briefs_px = briefs_height(box, kept)
    if briefs_px:
        row["briefs_px"] = briefs_px
    charge_rows(row, room=room, counts=counts, links=links)
