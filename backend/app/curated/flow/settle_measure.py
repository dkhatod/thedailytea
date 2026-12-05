"""The settled paper's measurements: the numbers both settle moves ask a printed page.

The ratchet (`compose_settle`) and the ending ladder (`settle_ends`) move different
caps, but they measure the same printed page with the same numbers: how many pages
a body's own paragraphs occupy, how its desk caps them, how full its last page is,
and how many minutes of reading it asks for. This module is that shared vocabulary,
so the two movers cannot drift from what the page prints.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style


def _desk_page_cap(plan: EditorialPlan, style: Style, item_id: str) -> int | None:
    """The pages the item's desk allows one reading piece, or None for no cap.

    The desk owns how long its stories may run (`DeskRecord.page_cap`), so a new desk, or a
    reader who opens one, states a number and no compose line names it (rulings D128/D131).
    """
    reason = plan.desk_reasons.get(item_id)
    desk_id = str(reason.params.get("desk", "")) if reason is not None else ""
    row = style.desk_row(desk_id) if desk_id else None
    return row.page_cap if row is not None else None


def _body_pages(paper: PagePlan, item_id: str) -> int:
    """The pages one body's own paragraphs print on: a continuation is still that story."""
    return len(
        {
            page.n
            for page in paper.pages
            for primitive in page.primitives
            if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
        }
    )


def _over_cap(plan: EditorialPlan, style: Style, paper: PagePlan) -> tuple[str, ...]:
    """Bodies printing more pages than their desk allows one story on this frame.

    The cap is counted on the printed plan, never estimated from words: the print frame is the
    one the edition counts its pages on (rulings D128/D134), and this is the only frame whose
    settle decides the words.
    """
    return tuple(
        item_id
        for item_id in paper.printed_bodies
        if (cap := _desk_page_cap(plan, style, item_id)) is not None
        and _body_pages(paper, item_id) > cap
    )


def _fill_share(paper: PagePlan, style: Style, item_id: str) -> float:
    """How much of its page a body's last page fills: the number the fill ladder measures."""
    body = paper.printed_bodies.get(item_id)
    page = _last_body_page(paper, item_id)
    frame = (
        next((one for one in style.frames if one.frame_id == body.frame_id), None) if body else None
    )
    if page is None or frame is None:
        return 0.0
    return _fill(page, frame, item_id)


def _lines_share(style: Style, frame_id: str, depth: str = "") -> float:
    """The shape's `section_end_lines`, as a share of this frame's working height (D149/D151)."""
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None:
        return 0.05
    working = max(1, frame.height_px - frame.margin_top_px - frame.margin_bottom_px)
    lines = style.pages.shape(depth).section_end_lines
    return lines * frame.line_px / working


def _over_patience(plan: EditorialPlan, style: Style, bodies: Mapping[str, Any]) -> tuple[str, ...]:
    """Bodies whose printed reading asks for more time than the house allows one story.

    The continuation allowance is the reader's patience, and patience is time (ruling D32,
    1 December 2026). It used to count pages, so the same allowance bought an A4 sheet and a
    third of one on the phone, and a main's own cut changed from frame to frame. Measured
    here in minutes of the words a body prints, so one story costs the same wherever it lands.
    """
    ceiling = style.body_cut.continuation_max_minutes * style.words_per_minute
    return tuple(
        feature.item_id
        for feature in plan.features
        if feature.item_id in bodies and bodies[feature.item_id].body_words > ceiling
    )



def _last_body_page(paper: PagePlan, item_id: str) -> Any:
    """The last page that prints one cut's body."""
    found = None
    for page in paper.pages:
        if any(
            primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
            for primitive in page.primitives
        ):
            found = page
    return found


def _fill(page: Any, frame: Any, item_id: str | None = None) -> float:
    """The share of the working area a page's bodies reach, measured as the loop measures it.

    `item_id` measures only that piece's own ink (`body:` and `pull:` primitives), which is
    the number the art-direction loop's `main_fill` row checks: a page that also carries
    another story's body would otherwise read as full while the main's own page stands short.
    """
    top = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    bottom = max(
        (
            primitive.y_px + primitive.h_px
            for primitive in page.primitives
            if (primitive.group_id or "").startswith(("body:", "pull:"))
            and (item_id is None or primitive.item_id == item_id)
        ),
        default=top,
    )
    return (bottom - top) / max(1, foot - top)
