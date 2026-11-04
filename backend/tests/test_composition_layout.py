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
    INSIDE_ROWS,
    MASTHEAD_ROWS,
    SECTION_BAND_ROWS,
    SHARED_LABEL_ROWS,
    STRIP_ROWS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    geometry_from_layout,
    item_text,
    place,
    solve,
)
from app.composition.page_contract import (
    BODY_PX,
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    BRIEF_ROWS_MAX,
    BRIEF_SOURCE_ROWS,
    EDITION_PAGES_MAX,
    ROLE_TYPE_PX,
)
from app.composition.typography import TypeSpec, lines_of

SPEC = TypeSpec()
GEO = geometry_from_layout({})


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


def test_the_layout_s_margins_decide_how_much_type_a_page_holds() -> None:
    """Compose reads the page from the layout, so the reader's margins move the type.

    The save path refuses a margin outside the printable band; inside it, a wider
    margin prints fewer rows on the same paper, which is what a reader asking for
    a calmer page is asking for.
    """
    tight = geometry_from_layout({"type": {"page": "a4"}})
    wide = geometry_from_layout(
        {
            "type": {
                "page": "a4",
                "margin_mm": {"top": 40, "right": 40, "bottom": 40, "left": 40},
            }
        }
    )
    assert wide.content_width_px < tight.content_width_px
    assert wide.rows_per_page(SPEC.leading_px) < tight.rows_per_page(SPEC.leading_px)


def test_a_layout_asking_for_nothing_printable_still_composes() -> None:
    """A stored layout must never make composing fail, so a bad size falls back."""
    geometry = geometry_from_layout(
        {
            "type": {
                "page": "tabloid",
                "margin_mm": {"top": 0, "right": 0, "bottom": 0, "left": 0},
            }
        }
    )
    assert geometry.page == "a4"
    assert geometry.rows_per_page(SPEC.leading_px) > 0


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
    # The empty front section still says so (ADR-0047): its one-line note takes
    # the row just under the masthead, and the first story starts below it.
    assert [note.section_key for note in plan.notes] == ["front"]
    # Two sections means the paper prints an index row under the nameplate, so
    # the note and the first story sit one row lower than on a one-section paper.
    assert plan.notes[0].row == MASTHEAD_ROWS + INSIDE_ROWS
    assert only.row == MASTHEAD_ROWS + INSIDE_ROWS + 1


def test_an_index_row_is_charged_when_the_paper_names_two_sections() -> None:
    """The index line costs one row of the paper's first page.

    It is charged before the solve, because the number of sections is known up
    front and a row taken afterwards would shift every page below it — the map
    would be wrong on the only day it is printed (ADR-0047). A paper with one
    section pays nothing: an index of one entry is noise.
    """
    blocks = [_block("lead", _item(80), _item(80))]
    single = place(
        sections=[_section("front", blocks)],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12]],
    )
    double = place(
        sections=[_section("front", blocks), _section("quiet", [], pages=1)],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], []],
    )
    assert single.placements[0].row == MASTHEAD_ROWS
    assert double.placements[0].row == MASTHEAD_ROWS + INSIDE_ROWS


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
    # No band on the paper's first page (no masthead here either). The brief
    # block opens with its label, in the two rows above its cell, in its own
    # columns: the wide block beside it starts at row 0.
    assert wide.row == 0
    assert narrow.row == SHARED_LABEL_ROWS
    assert narrow.display.get("label") == "In Brief"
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


# --- Brief furniture (docs/page-contract.md §4, §6) -------------------------


def test_a_brief_charges_a_row_for_its_source_line() -> None:
    """A brief prints its source on the row beneath its body, and the renderer
    stores that line with the placement instead of measuring a second rule."""
    sourced = BlockItem(item_version_id=uuid.uuid4(), text=_text(20), source="Spy Nation")
    plain = BlockItem(item_version_id=uuid.uuid4(), text=_text(20))
    with_source = _place_one([_block("lead", _item(40)), _block("brief", sourced)], [8, 4])
    without = _place_one([_block("lead", _item(40)), _block("brief", plain)], [8, 4])
    brief = dict(with_source.placements[1].display).get("brief")
    assert isinstance(brief, dict)
    assert brief.get("source") == "Spy Nation"
    assert with_source.placements[1].row_span == without.placements[1].row_span + 1


def test_a_story_does_not_print_a_source_line() -> None:
    sourced = BlockItem(item_version_id=uuid.uuid4(), text=_text(40), source="Spy Nation")
    plan = _place_one([_block("lead", sourced)], [12])
    assert "brief" not in dict(plan.placements[0].display)


def test_the_brief_role_prints_at_the_thirteen_pixel_step() -> None:
    """Rail briefs set at the ladder's 13 px step, visibly smaller than the
    lead body they tease (docs/in-brief-rail-design.md). The move is the rail
    only: the lead's body keeps the 17 px step, pinned to BODY_PX."""
    assert ROLE_TYPE_PX["brief"] == 13
    assert ROLE_TYPE_PX["rail"] == 13
    assert BODY_PX == 17
    assert ROLE_TYPE_PX["lead"] == 38 and ROLE_TYPE_PX["story"] == 22


def test_the_brief_body_clips_at_four_lines() -> None:
    """An entry packs by content: four body lines at 13 px carry the visual
    mass the mockup's two-three lines of 11.5 px carry, and the bound
    recomputes from the constants."""
    assert BRIEF_BODY_LINES == 4
    assert BRIEF_ROWS_MAX == BRIEF_HEADLINE_LINES + BRIEF_BODY_LINES + BRIEF_SOURCE_ROWS + 1


def test_the_brief_body_is_clipped_in_the_italic_face() -> None:
    """The renderer draws the rail body in Source Serif italic, so the clip
    the composer charges must be the clip the italic face prints. This copy
    wraps to three roman lines and two italic lines at the rail's four-column
    measure; the placement must agree with the italic one."""
    geometry = PageGeometry()
    copy = "the states come for openai this is a column about ai my fiance works at"
    size = ROLE_TYPE_PX["brief"]
    roman = TypeSpec(size_px=size, column_px=geometry.span_px(4))
    italic = TypeSpec(size_px=size, column_px=geometry.span_px(4), italic=True)
    assert lines_of(copy, roman) != lines_of(copy, italic)
    brief = BlockItem(
        item_version_id=uuid.uuid4(),
        text=copy,
        blocks=({"kind": "paragraph", "text": copy},),
        source="Spy Nation",
    )
    plan = _place_one([_block("lead", _item(40)), _block("brief", brief)], [8, 4])
    display = dict(plan.placements[1].display).get("brief")
    assert isinstance(display, dict)
    assert display.get("body_lines") == lines_of(copy, italic)


def test_a_short_brief_charges_fewer_rows_than_a_clipped_brief() -> None:
    """Entries pack by content: the composer charges the rows a brief prints,
    not a cell sized to the maximum (docs/in-brief-rail-design.md)."""
    short_copy = "a very short brief"
    long_copy = _text(120)
    short = BlockItem(
        item_version_id=uuid.uuid4(),
        text=short_copy,
        blocks=({"kind": "paragraph", "text": short_copy},),
    )
    long = BlockItem(
        item_version_id=uuid.uuid4(),
        text=long_copy,
        blocks=({"kind": "paragraph", "text": long_copy},),
    )
    plan = _place_one([_block("lead", _item(40)), _block("brief", short, long)], [8, 4])
    short_rows, long_rows = (p.row_span for p in plan.placements[1:])
    assert short_rows < long_rows
    assert long_rows <= BRIEF_ROWS_MAX


def test_the_pull_quote_stays_at_the_body_step() -> None:
    """The brief role moves to 13 px; a pull-quote must not follow it. The
    quote prints at the body step, pinned to BODY_PX, not the brief key. This
    copy is one line at 13 px and two at 17 px across the eight-span measure:
    if the quote had paid the brief key, the placement would sit one column-
    line short per column (here, two rows). The block's own furniture (the
    lead's kicker) rides on top and is measured the same way both arms of the
    assertion compute it, so it cancels out of the comparison."""
    quote = "the market moved and the brief ran and the rail packed by content so"
    geometry = PageGeometry()
    wide = geometry.span_px(8)
    at_body = lines_of(quote, TypeSpec(size_px=BODY_PX, column_px=wide))
    at_brief_key = lines_of(quote, TypeSpec(size_px=13, column_px=wide))
    assert at_body != at_brief_key
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text=quote,
        blocks=({"kind": "quote", "text": quote},),
    )
    quote_block = Block(key="story", items=(item,), style="story")
    plan = _place_one([_block("lead", _item(10)), quote_block], [12, 8])
    # The quote spans every column, so its lines occupy whole rows plus the
    # row its rule and margin take: charged at the body step, not the brief
    # key, which would have saved it a row.
    assert plan.placements[1].row_span == at_body + 1


def test_the_first_brief_of_a_block_prints_the_block_label() -> None:
    """A brief block opens with its two-row label, in the rows the composer
    reserved above its first placement, in the block's own columns."""
    plan = _place_one(
        [_block("lead", _item(40)), _block("brief", _item(20), _item(20))],
        [8, 4],
        masthead=True,
    )
    first, second = plan.placements[1], plan.placements[2]
    assert dict(first.display).get("label") == "In Brief"
    assert "label" not in dict(second.display)
    # The label sits above the first cell, and the second cell stacks below
    # the first one, label included: no cell overlaps the label's rows.
    assert first.row == MASTHEAD_ROWS + SHARED_LABEL_ROWS
    assert second.row == first.row + first.row_span


def test_the_block_label_yields_to_the_section_band() -> None:
    """A section's opening page is named by its band; the first brief there
    does not print a duplicate label."""
    plan = place(
        sections=[
            # 420 words fill A1 below the nameplate, so the brief section
            # opens its own page, whose band names it.
            _section("front", [_block("lead", _item(420))], pages=None),
            _section("briefs", [_block("rail", _item(20), _item(20))]),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], [4]],
        masthead=True,
    )
    rail = [p for p in plan.placements if p.block_key == "rail"]
    assert rail
    first = rail[0]
    assert first.page == "B1"
    assert first.row == SECTION_BAND_ROWS
    assert "label" not in dict(first.display)


def test_the_block_label_yields_to_the_shared_label() -> None:
    """A section that starts below another on the same sheet is named by its
    shared label; its first brief does not print a second one."""
    plan = place(
        sections=[
            _section("front", [_block("lead", _item(10))], pages=1),
            _section("briefs", [_block("rail", _item(10))], pages=1),
        ],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[12], [4]],
        masthead=False,
    )
    rail = [p for p in plan.placements if p.block_key == "rail"]
    assert rail
    first = rail[0]
    assert first.page == "A1"
    assert "label" not in dict(first.display)
    # It still stacks below the shared label the section opens with.
    lead = next(p for p in plan.placements if p.block_key == "lead")
    assert first.row == lead.row + lead.row_span + SHARED_LABEL_ROWS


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


def test_a_declared_page_count_is_a_budget_not_a_floor() -> None:
    # `pages` is a cap the section honours (ADR-0033; composer-design §9). Thirty
    # stories and one page: the section prints one page, keeps the story it opens
    # with, and cuts the rest for space by name.
    blocks = [_block("lead", *[_item(40) for _ in range(30)])]
    plan = _place_one(blocks, [12], pages=1)
    assert len({p.page for p in plan.placements}) == 1
    assert plan.dropped, "the stories that did not fit are cut, not printed"
    assert plan.placements[0].item_version_id not in plan.dropped
    assert all(
        cut.params.get("reason") == "budget"
        for cut in plan.cuts
        if cut.item_version_id in plan.dropped
    )
    assert all(p.display.get("truncated") is None for p in plan.placements)


def test_a_quiet_section_records_one_note_where_it_would_have_printed() -> None:
    """A section with nothing to print charges no band and no page, but it is not
    silent: it records a one-row note (ADR-0047), at the top of the next section
    that does print — the place it would have stood."""
    sections = [
        _section("front", [_block("lead", _item(120))]),
        _section("books", []),
        _section("latest", [_block("lead", _item(120))]),
    ]
    plan = place(sections=sections, geometry=GEO, type_spec=SPEC, spans=[[12], [], [12]])

    assert [note.section_key for note in plan.notes] == ["books"]
    note = plan.notes[0]
    first_latest = next(one for one in plan.placements if one.section_key == "latest")
    # The note stands above the section that took its place, on that page.
    assert (note.page, note.row) < (first_latest.page, first_latest.row)
    assert note.page == first_latest.page


def test_a_trailing_quiet_section_closes_the_paper_with_its_note() -> None:
    """No section follows, so there is no band to stand at the top of: the note
    closes the paper instead of being dropped."""
    sections = [
        _section("front", [_block("lead", _item(120))]),
        _section("books", []),
    ]
    plan = place(sections=sections, geometry=GEO, type_spec=SPEC, spans=[[12], []])
    assert [note.section_key for note in plan.notes] == ["books"]
    last = plan.placements[-1]
    assert plan.notes[0].page == last.page or plan.notes[0].page > last.page


def test_overflow_cuts_the_extra_stories_by_default() -> None:
    """A section that runs past its allowance sheds the weakest items, and says
    why (ADR-0047 §4: `strict` is what an absent key means)."""
    sections = [_section("front", [_block("lead", *[_item(120) for _ in range(6)])], pages=1)]
    plan = place(sections=sections, geometry=GEO, type_spec=SPEC, spans=[[12]])
    budget_cuts = [cut for cut in plan.cuts if cut.params.get("reason") == "budget"]
    assert budget_cuts, "the paper had no room, so something had to give"
    assert plan.page_count == 1


def test_overflow_continue_prints_the_extra_stories_at_the_back() -> None:
    """`overflow: "continue"` keeps them: they print after the last section, in
    pages the rest of the paper did not use, and nothing is cut for budget."""
    six = [_item(120) for _ in range(6)]
    sections = [_section("front", [_block("lead", *six)], pages=1)]
    strict = place(sections=sections, geometry=GEO, type_spec=SPEC, spans=[[12]])
    continued = place(
        sections=sections, geometry=GEO, type_spec=SPEC, spans=[[12]], overflow=True
    )
    assert not [cut for cut in continued.cuts if cut.params.get("reason") == "budget"]
    assert len(continued.placements) > len(strict.placements)
    assert continued.page_count >= strict.page_count
    # Every row still belongs to the section that selected it.
    assert {placement.section_key for placement in continued.placements} == {"front"}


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


def test_the_ceiling_cuts_the_next_story_when_a_tail_fills_the_last_page() -> None:
    # A story's continuation drains to the edition's page ceiling; the next
    # item in the same block would then need a fresh page. Before the fix that
    # page was the 25th and failed the page contract; now the item is cut and
    # the edition prints exactly the ceiling. (compose ceiling regression)
    #
    # `first` is a normal story: many short paragraphs, so its tail splits and
    # drains page by page (a lone block taller than a page would be dropped
    # whole, not drained). It is long enough that the drain reaches the ceiling.
    first = BlockItem(
        item_version_id=uuid.uuid4(),
        text="x",
        blocks=tuple(
            {"kind": "paragraph", "text": " ".join(["word"] * 100)} for _ in range(200)
        ),
    )
    second = _item(words=200)
    plan = _place_one(
        [_block("story", first, second)],
        [12],
        pages=None,
        masthead=False,
    )
    assert plan.page_count == EDITION_PAGES_MAX
    # The draining story is cut at the ceiling (printed, not dropped); the next
    # item, which had no page left, is the one that is dropped.
    assert second.item_version_id in plan.dropped
    assert first.item_version_id not in plan.dropped
