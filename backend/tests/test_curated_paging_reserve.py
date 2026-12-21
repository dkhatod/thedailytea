"""A composed last section holds the end panel's room only on its final page."""

from __future__ import annotations

from typing import cast

from app.curated.flow.column_items import gap
from app.curated.flow.crown import CrownedFiller
from app.curated.flow.paging_seam import next_page
from app.curated.flow.plan_assemble import Edition
from app.curated.flow.pour.pour import pour
from app.curated.flow.section_types import Section
from tests.test_curated_compose_page import CUTS, FRAME, STYLE, _filler
from tests.test_curated_pour import box
from tests.test_curated_spine import _filler as _crowned_filler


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


def test_the_final_page_holds_end_panel_room() -> None:
    base = _slacks(26, 0)
    held = _slacks(26, 200)
    assert len(held) == len(base) == 3
    assert held[:-1] == base[:-1]
    assert held[-1] > base[-1]
    assert held[-1] >= 200


def test_a_crowned_last_page_states_one_crown_reason() -> None:
    ids = [f"i{index}" for index in range(5)]
    for reserve_px in (200, 300, 500):
        filler = _crowned_filler(ids, "still_hero", crown={2: ids[0]}, page_number=1)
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
        assert len(poured.crowns) == 1, (reserve_px, poured.crowns)


def test_next_page_restores_crowned_state_after_a_reserve_trial() -> None:
    ids = [f"i{index}" for index in range(5)]
    room = FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px
    baseline = cast(
        CrownedFiller, _crowned_filler(ids, "still_hero", crown={1: ids[0]}, page_number=1)
    )
    expected = baseline.next(room)
    probe = cast(
        CrownedFiller, _crowned_filler(ids, "still_hero", crown={1: ids[0]}, page_number=1)
    )
    assert next_page(probe, room, 500) == expected
    assert probe.crowned == baseline.crowned
    assert probe.companions == baseline.companions


def test_a_non_composed_last_section_reserves_only_its_last_page() -> None:
    items = (
        box(400, item_id="a", group_id="body:0"),
        gap(12),
        box(400, item_id="a", group_id="body:0"),
        gap(12),
        box(400, item_id="a", group_id="body:0"),
        gap(12),
        box(400, item_id="a", group_id="body:0"),
        box(200, item_id="b", group_id="body:1"),
    )
    section = Section(name="article", section_id="article", items=items)

    def run(reserve_px: int):
        return pour(
            (section,),
            style=STYLE,
            frame=FRAME,
            cuts=CUTS,
            edition=Edition(edition_id="probe", section="article", item_id="x"),
            offset=1,
            reserve_px=reserve_px,
        )

    base = run(0)
    held = run(200)
    assert len(base.pages) == len(held.pages) == 2
    assert _slack(held.pages[0]) == _slack(base.pages[0])
    assert held.pages[0].fit == base.pages[0].fit
