"""A composed last section holds the end panel's room only on its final page."""

from __future__ import annotations

from app.curated.flow.plan_assemble import Edition
from app.curated.flow.pour.pour import pour
from app.curated.flow.section_types import Section
from tests.test_curated_compose_page import CUTS, FRAME, STYLE, _filler


def _slack(page) -> int:
    deepest = max(
        (
            part.y_px + part.h_px
            for part in page.primitives
            if part.role != "folio" and part.y_px >= FRAME.margin_top_px
        ),
        default=FRAME.margin_top_px,
    )
    return max(FRAME.height_px - FRAME.margin_bottom_px - deepest, 0)


def _slacks(count: int, reserve_px: int) -> list[int]:
    filler = _filler([f"i{index}" for index in range(count)])
    section = Section(
        name="desk",
        section_id="desk",
        items=(),
        width_px=FRAME.content_px,
        pages=filler,
    )
    poured = pour(
        (section,),
        style=STYLE,
        frame=FRAME,
        cuts=CUTS,
        edition=Edition(edition_id="probe", section="article", item_id="x"),
        offset=1,
        reserve_px=reserve_px,
    )
    return [_slack(page) for page in poured.pages if page.role == "body"]


def test_only_the_last_page_of_the_last_section_reserves_the_end_panel() -> None:
    base = _slacks(16, 0)
    held = _slacks(16, 200)
    assert len(base) > 1
    assert len(held) == len(base)
    assert held[:-1] == base[:-1]
    assert _slacks(5, 200) == _slacks(5, 0)
