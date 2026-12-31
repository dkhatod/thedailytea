"""Integrate the single-column story balancer with the page-end hole records.

page_end.fill_last_page owns the hole ladder; page_balance owns the measured re-pour. This
module is the seam: it protects pages already claimed by a band, side picture or own picture,
asks the balancer, and refreshes a closing page's coda after its words moved.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style

from .page_balance import balance_story_pages
from .page_end_field import _coda_parts
from .page_end_hole import Hole


def balance_fill_pages(
    paper: PagePlan,
    frame: Frame,
    style: Style,
    holes: Mapping[int, Hole],
    choices: Mapping[int, object],
    sides: Mapping[int, object],
    room: Mapping[int, object],
) -> tuple[PagePlan, list[Reason]]:
    """Re-pour single-column stories on unprotected pages and refresh their closing holes."""
    protected = (
        set(choices)
        | set(sides)
        | set(room)
        | {number for number, hole in holes.items() if hole["own"]}
    )
    paper, reasons = balance_story_pages(paper, frame, style, protected)
    if not reasons:
        return paper, reasons
    for page in paper.pages:
        closing = holes.get(page.n)
        if closing is None or page.n in protected or not closing["story"]:
            continue
        story = str(closing["story"])
        ended = next(
            (one for one in page.primitives if one.end_mark is not None and one.item_id == story),
            None,
        )
        if ended is None:
            continue
        closing["top"] = int(ended.y_px + ended.h_px)
        closing["coda"] = _coda_parts(
            style,
            paper.printed_bodies[story],
            ended.x_px,
            ended.y_px + ended.h_px + 10,
            ended.w_px,
        )
    return paper, reasons
