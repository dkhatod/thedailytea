"""The quiet cover's fold: the phone's own type step and the day's honest tenants.

A quiet day spends no contents page: the cover is the whole front matter. On a narrow frame
the lead gets its own type step (the style's `cover-quiet-phone`), never the a4 display step;
under the lead the fold names the day's single active desk with its page, the shared quiet
sentence, and the minutes. The words come from the plan's desks, never from this module.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.style import Frame, Style

from ..desks import desk_page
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


def quiet_index(plan: EditorialPlan, pages: Mapping[str, int]) -> str:
    """The quiet fold's one index row: each active desk with its page (`Watching 2 · page 3`)."""
    # The cover is page one; the index points into the body, so a page-1 assignment (the
    # lead the cover already prints) is not the desk's index page.
    body_pages = {item_id: page for item_id, page in pages.items() if page > 1}
    cells = []
    for desk in plan.desks:
        if quiet(desk):
            continue
        page = desk_page(desk, body_pages)
        cells.append(f"{desk.name} {len(desk.item_ids)}" + (f" · page {page}" if page else ""))
    return " · ".join(cells)
