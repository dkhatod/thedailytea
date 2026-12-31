"""A column that ends well above its neighbour is its own page-end hole.

A short last row or picture in one column of an exhibit or rundown page leaves a column-high
blank under it while the page's deepest ink sits near the foot: the page is not a trailing
hole, so the band ladder never saw that column. This module measures the column gap and
offers the same From More band for that column's room, never twice for one page.
"""

from __future__ import annotations

from app.curated.contracts.edition_shape import EditionShape
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame

from ..band_rows import plan_more_rows, printed_elsewhere
from ..page_end_band import KICKER_AIR_PX
from .page_end_hole import Hole, _is_ground, desk_items


def column_holes(
    paper: PagePlan,
    plan: EditorialPlan,
    frame: Frame,
    foot: int,
    existing: set[int],
    shape: EditionShape,
) -> dict[int, tuple[Hole, tuple[int, int, int]]]:
    """Each body page's bottom column hole and the column room the band may fill."""
    del shape
    width_total = frame.width_px - frame.margin_left_px - frame.margin_right_px
    already_printed = set(printed_elsewhere(paper.pages))
    found: dict[int, tuple[Hole, tuple[int, int, int]]] = {}
    for page in paper.pages:
        if (
            page.role != "body"
            or page.n in existing
            or page.air
            or page.section in BACK_MATTER_SECTIONS
            or not page.desk
        ):
            continue
        ink = [
            one
            for one in page.primitives
            if one.role not in ("folio", "masthead") and not _is_ground(one)
        ]
        if not ink:
            continue
        cols: list[tuple[int, int, int]] = []
        x0 = frame.margin_left_px
        for w in frame.columns_px:
            x1 = x0 + w
            bottoms = [
                one.y_px + one.h_px for one in ink if one.x_px < x1 and one.x_px + one.w_px > x0
            ]
            cols.append((x0, w, max(bottoms, default=frame.margin_top_px)))
            x0 = x1 + frame.gutter_px
        if len(cols) < 2:
            continue
        max_bottom = max(b for _x, _w, b in cols)
        for left, w, bottom in cols:
            if max_bottom - bottom < 120 or (foot - bottom) / max(1, foot) < 0.30:
                continue
            column_top = int(bottom + 12)
            px = foot - column_top - KICKER_AIR_PX
            area = w / max(1, width_total)
            share = (px / max(1, foot)) * area
            offers = desk_items(plan.desks, page.desk) | {
                item for desk, item in plan_more_rows(plan) if desk == page.desk
            }
            hole: Hole = {
                "story": "",
                "owner": f"desk:{page.desk}",
                "offers": (offers - already_printed) or None,
                "picture": any(one.type == "picture" for one in page.primitives),
                "top": int(bottom),
                "share": share,
                "coda": [],
                "own": [],
            }
            found[page.n] = (hole, (left, w, column_top))
            break
    return found
