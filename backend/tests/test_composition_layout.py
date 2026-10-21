"""The layout solve: blocks, sizes, rows, pages (docs/composer-design.md §4, §5).

**Written before the implementation** (TDD, TASK-DK0018).

The solve is a pure function of (sections with their items, page geometry, type
spec). These tests pin the grid rules that a page must obey and the objective
that picks one arrangement over another. They do not need a database: the slow
compose test proves the rows survive Postgres.
"""

from __future__ import annotations

import uuid

import pytest

from app.composition.layout import (
    MASTHEAD_ROWS,
    SHARED_LABEL_ROWS,
    STRIP_ROWS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    item_text,
    place,
    solve,
)
from app.composition.typography import TypeSpec

SPEC = TypeSpec()


def _text(words: int) -> str:
    return " ".join(["word"] * words)


def _item(words: int = 20, version: uuid.UUID | None = None) -> BlockItem:
    return BlockItem(item_version_id=version or uuid.uuid4(), text=_text(words))


def _block(key: str, *items: BlockItem) -> Block:
    return Block(key=key, items=tuple(items))


def _section(key: str, blocks: list[Block], pages: int | None = 1) -> Section:
    return Section(key=key, pages=pages, blocks=tuple(blocks))


def _place_one(
    blocks: list[Block],
    spans: list[int],
    *,
    pages: int | None = 1,
    geometry: PageGeometry | None = None,
    masthead: bool = False,
):  # type: ignore[no-untyped-def]
    """Place a single section with an explicit span pattern."""
    return place(
        sections=[_section("front", blocks, pages)],
        geometry=geometry or PageGeometry(),
        type_spec=SPEC,
        spans=[spans],
        masthead=masthead,
    )


# --- Page geometry ---------------------------------------------------------


def test_the_grid_is_twelve_columns_wide() -> None:
    geometry = PageGeometry()
    assert geometry.columns == 12
    assert geometry.span_px(12) == geometry.content_width_px
    assert 0 < geometry.span_px(3) < geometry.span_px(6) < geometry.span_px(12)


def test_letter_is_shorter_than_a4() -> None:
    assert PageGeometry(page="letter").content_height_px < (
        PageGeometry(page="a4").content_height_px
    )


def test_an_unknown_page_size_is_rejected() -> None:
    with pytest.raises(ValueError):
        PageGeometry(page="tabloid")


def test_a_page_holds_content_height_over_leading() -> None:
    geometry = PageGeometry()
    assert geometry.rows_per_page(SPEC.leading_px) == (
        geometry.content_height_px // SPEC.leading_px
    )


def test_the_masthead_takes_rows_from_the_first_page_only() -> None:
    geometry = PageGeometry()
    assert geometry.page_rows(SPEC.leading_px, masthead=True) == (
        geometry.rows_per_page(SPEC.leading_px) - MASTHEAD_ROWS
    )


def test_a_row_is_a_page_row_so_the_masthead_owns_the_top() -> None:
    """`row` counts from the paper's top edge, not the usable area.

    The masthead is drawn in the first rows of the page it sits on but is not a
    placement, so a block whose row were 0 would print on top of the nameplate.
    The database has to say where a block prints; otherwise every renderer has
    to know MASTHEAD_ROWS and the two can drift.
    """
    geometry = PageGeometry()
    plan = _place_one([_block("lead", _item(80), _item(80))], [12], pages=None, masthead=True)
    first, last = plan.placements[0], plan.placements[-1]
    assert first.page == "A1"
    # The paper's first page carries the nameplate, and no section band: the
    # nameplate already names the paper (docs/page-contract.md §7).
    assert first.row == MASTHEAD_ROWS
    assert last.row + last.row_span <= geometry.rows_per_page(SPEC.leading_px)


def test_the_masthead_band_follows_the_page_the_paper_starts_on() -> None:
    # An empty front section prints nothing, so the paper's first placement is
    # the first page, and the masthead is drawn there.
    plan = place(
        sections=[
            _section("front", [], pages=1),
            _section("more", [_block("all", _item(10))]),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[], [12]],
        masthead=True,
    )
    only = plan.placements[0]
    assert only.page == "A1"
    assert only.row == MASTHEAD_ROWS


# --- Blocks and bands ------------------------------------------------------


def test_items_stack_down_their_block() -> None:
    plan = _place_one([_block("lead", _item(80), _item(80))], [12])
    first, second = plan.placements
    assert (first.col, second.col) == (0, 0)
    assert first.col_span == second.col_span == 12
    assert second.row == first.row + first.row_span


def test_two_blocks_can_share_a_band() -> None:
    plan = _place_one([_block("lead", _item(40)), _block("brief", _item(20))], [8, 4])
    wide, narrow = plan.placements
    # No band on the paper's first page (no masthead here either): row 0.
    assert wide.row == narrow.row == 0
    assert (wide.col, wide.col_span) == (0, 8)
    assert (narrow.col, narrow.col_span) == (8, 4)


def test_a_section_that_shares_a_sheet_prints_its_label() -> None:
    plan = place(
        sections=[
            _section("front", [_block("lead", _item(10))], pages=1),
            _section("more", [_block("all", _item(10))], pages=1),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], [12]],
        masthead=False,
    )
    first, second = plan.placements
    # The second section starts below the first, under its two-row label
    # (ADR-0018); it does not get a band on a sheet it did not open.
    assert second.page == first.page
    assert second.row == first.row + first.row_span + SHARED_LABEL_ROWS


def test_a_third_block_wraps_below_the_band() -> None:
    plan = _place_one(
        [_block("lead", _item(40)), _block("brief", _item(20)), _block("more", _item(20))],
        [8, 4, 8],
    )
    wide, narrow, third = plan.placements
    assert third.col == 0
    assert third.row == max(wide.row + wide.row_span, narrow.row + narrow.row_span)


def test_a_block_never_starts_outside_the_grid() -> None:
    plan = _place_one([_block("a", _item()), _block("b", _item())], [8, 8])
    for placement in plan.placements:
        assert placement.col >= 0
        assert placement.col + placement.col_span <= 12


def test_no_placement_leaves_the_page() -> None:
    blocks = [_block(f"b{i}", _item(60), _item(60)) for i in range(6)]
    plan = _place_one(blocks, [12] * 6, pages=None, masthead=True)
    rows = PageGeometry().rows_per_page(SPEC.leading_px)
    for placement in plan.placements:
        assert placement.row >= 0
        assert placement.row + placement.row_span <= rows
        # The nameplate is not a placement, so nothing may sit in it.
        if placement.page == "A1":
            assert placement.row >= MASTHEAD_ROWS


def test_an_item_that_cannot_fit_a_page_is_reported_not_placed() -> None:
    huge = _item(20_000)
    plan = _place_one([_block("lead", huge)], [12], pages=None)
    assert plan.placements == ()
    assert plan.dropped == (huge.item_version_id,)


def test_an_empty_block_places_nothing() -> None:
    plan = _place_one([_block("lead"), _block("brief", _item())], [12, 12])
    assert [p.block_key for p in plan.placements] == ["brief"]


# --- Pages -----------------------------------------------------------------


def test_a_section_starts_below_the_previous_one_on_the_same_sheet() -> None:
    # A sheet is a sheet: two short sections share A1 instead of leaving a hole
    # under the first (ADR-0018). The second keeps the sheet's letter.
    plan = place(
        sections=[
            _section("front", [_block("lead", _item())]),
            _section("wire", [_block("all", _item())]),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], [12]],
    )
    assert [p.page for p in plan.placements] == ["A1", "A1"]
    assert plan.page_count == 1
    front, wire = plan.placements
    assert wire.row > front.row


def test_a_section_that_needs_a_new_page_takes_its_own_letter() -> None:
    plan = place(
        sections=[
            # 360 words fills the front page's 29 usable rows, so the next
            # section has no room and takes a sheet of its own.
            _section("front", [_block("lead", _item(360))], pages=None),
            _section("wire", [_block("all", _item(40))]),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], [12]],
    )
    assert [p.page for p in plan.placements] == ["A1", "B1"]
    assert plan.page_count == 2


def test_a_declared_page_count_is_a_floor_not_a_ceiling() -> None:
    # A section finishes its stories (ADR-0019): `pages` is a floor, so a
    # section that declares one page prints as many as its lead needs, and the
    # lead is not marked as cut.
    blocks = [_block("lead", *[_item(40) for _ in range(30)])]
    plan = _place_one(blocks, [12], pages=1)
    assert plan.page_count > 2
    assert all(p.display.get("truncated") is None for p in plan.placements)


def test_a_dynamic_section_grows_its_own_pages() -> None:
    blocks = [_block("lead", *[_item(40) for _ in range(30)])]
    plan = _place_one(blocks, [12], pages=None)
    pages = {p.page for p in plan.placements}
    assert "A1" in pages
    assert "A2" in pages
    assert plan.dropped == ()
    assert plan.page_count == len(pages)


def test_reading_order_is_page_order() -> None:
    blocks = [_block(f"b{i}", _item(40)) for i in range(5)]
    plan = _place_one(blocks, [12] * 5, pages=None)
    keys = [(p.page, p.row, p.col) for p in plan.placements]
    assert keys == sorted(keys)


def test_every_item_is_placed_at_most_once() -> None:
    blocks = [_block(f"b{i}", _item(40), _item(40)) for i in range(3)]
    plan = _place_one(blocks, [12, 12, 12], pages=None)
    ids = [p.item_version_id for p in plan.placements]
    assert len(ids) == len(set(ids))


# --- The objective ---------------------------------------------------------


def test_the_lead_block_is_the_largest() -> None:
    blocks = [_block("lead", _item(200), _item(200)), _block("brief", _item(20))]
    plan = solve(
        sections=[_section("front", blocks, pages=3)],
        geometry=PageGeometry(),
        type_spec=SPEC,
    )
    area: dict[str, int] = {}
    for placement in plan.placements:
        area[placement.block_key] = area.get(placement.block_key, 0) + (
            placement.row_span * placement.col_span
        )
    assert area["lead"] >= area["brief"]


def test_an_arrangement_that_keeps_more_items_wins() -> None:
    # The 4-column block is narrow enough to run past the page; the full-width
    # stack fits. Losing an item to a prettier arrangement is not allowed.
    # Five briefs: with body text set in three columns the same copy needs a
    # little more height than one wide measure, so six would overflow the page.
    blocks = [_block("lead", _item(60)), _block("brief", *[_item(40) for _ in range(5)])]
    plan = solve(
        sections=[_section("front", blocks)],
        geometry=PageGeometry(),
        type_spec=SPEC,
    )
    assert plan.dropped == ()
    assert len(plan.placements) == 6


def test_the_same_input_solves_to_the_same_page() -> None:
    blocks = [_block("lead", _item(80), _item(40)), _block("brief", _item(30))]
    first = solve(sections=[_section("front", blocks)], geometry=PageGeometry(), type_spec=SPEC)
    second = solve(sections=[_section("front", blocks)], geometry=PageGeometry(), type_spec=SPEC)
    assert first == second


def test_every_block_records_its_lines() -> None:
    plan = _place_one([_block("lead", _item(40))], [12])
    placement = plan.placements[0]
    assert placement.row_span == placement.lines >= 1
    # The placement names the reading unit it was measured as, so the checker
    # and the renderer read the composer's answer instead of re-deriving it.
    # (`role` stays the drawing role the schema allows; the unit is in display.)
    assert placement.display["unit"] == "lead"


# --- Block assignment (what text one item carries) --------------------------


def test_item_text_is_the_source_text_without_images() -> None:
    payload = {
        "body": [
            {"kind": "paragraph", "text": "First paragraph."},
            {"kind": "image", "url": "https://example.test/a.png"},
            {"kind": "list", "items": ["one", "two"]},
            {"kind": "heading", "level": 2, "text": "A heading"},
            {"kind": "code", "text": "x = 1"},
        ]
    }
    text = item_text("The title", payload)
    for part in ("The title", "First paragraph.", "one", "two", "A heading", "x = 1"):
        assert part in text
    assert "a.png" not in text


def test_item_text_never_raises_on_a_thin_payload() -> None:
    assert item_text(None, {}) == ""
    assert item_text("Only a title", {"body": "not-a-list"}) == "Only a title"


def test_filler_rows_are_reserved_in_the_objective() -> None:
    # The bottom strip is the slice-6 filler target; the solve must know it
    # exists so it never treats a 3-6 row gap as a failure.
    assert 3 <= STRIP_ROWS <= 6
