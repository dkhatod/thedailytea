"""The quiet cover's fold: the phone's own type step and the day's honest tenants.

A quiet day spends no contents page: the cover is the whole front matter. On a narrow frame
the lead gets its own type step (the style's `cover-quiet-phone`), never the a4 display step;
under the lead the fold names the day's single active desk with its page, the shared quiet
sentence, and the minutes. The words come from the plan's desks, never from this module.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.style import Frame, Style

from ..desks import desk_page
from ..keyed import Keyed
from .covers import CoverLayout
from .desk_contents import quiet

#: The width under which a frame is narrow (the owner's 400 px rule, as `_head` reads it).
NARROW_FRAME_PX = 400

#: The phone's own quiet lead block: the style's `cover-quiet-phone` type step, not the a4
#: display step. A 78 px display title in a 342 px measure was the "horrible" pair (Luna,
#: r9); the owner ruled the phone gets its own step.
QUIET_PHONE_BLOCK = "cover-quiet-phone"


def quiet_block(style: Style, layout: CoverLayout, frame: Frame) -> str | None:
    """The phone's quiet lead block, or None to use the layout's own."""
    if (
        layout.name == "quiet"
        and frame.width_px < NARROW_FRAME_PX
        and QUIET_PHONE_BLOCK in style.blocks
    ):
        return QUIET_PHONE_BLOCK
    return None


def quiet_index(plan: EditorialPlan, pages: Mapping[str, int]) -> Keyed:
    """The quiet fold's one index row: each active desk, its held count and its page.

    The count reads `desk.<id>.held` and carries that key (ADR §1): the cover's fold is a
    furniture line, so its figures are the ledger's, never a list length. Only desks that
    print are numbered; minutes have one owner elsewhere, so no budget is printed here.
    """
    # The cover is page one; the index points into the body, so a page-1 assignment (the
    # lead the cover already prints) is not the desk's index page.
    body_pages = {item_id: page for item_id, page in pages.items() if page > 1}
    cells: list[str] = []
    numbers: list[LedgerNumber] = []
    for desk in plan.desks:
        if quiet(desk):
            continue
        held_key = plan.ledger.numbers.get(f"desk.{desk.desk_id}.held") if plan.ledger else None
        held = int(held_key.value) if held_key is not None else len(desk.item_ids)
        if held_key is not None:
            numbers.append(held_key)
        page = desk_page(desk, body_pages)
        if page is None:
            continue
        cell = f"{len(cells) + 1} {desk.name} {held}" + (f" · page {page}" if page else "")
        cells.append(cell)
    return Keyed(" · ".join(cells), tuple(numbers))
