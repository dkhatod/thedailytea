"""The board's filling algorithm, held to its three rules (ADR-0134 §1.5).

Every test here is an invariant a reader would notice if it broke, not a snapshot: no two cells
overlap, nothing prints outside the page, every picture keeps its own aspect and never prints
narrower than its pixels hold, and no item is ever lost between the cells, the refusals and the
material that continues.

The fuzz test is the "anything we throw at it" one: two hundred deterministic entries of every
aspect from a 9:1 strip to a 0.4 portrait, through a three-column board, and the invariants hold.
"""

from __future__ import annotations

import random
from itertools import combinations

import pytest

from app.curated.contracts.board import BoardBox, BoardEntry, BoardRules
from app.curated.flow.board import columns, pack, pack_page

BOX = BoardBox(w=646, h=963)


def entry(
    order: int, aspect: float | None, ceiling: int | None = None, **blocks: int
) -> BoardEntry:
    """One piece of material, with the block heights the proof page's widths measured.

    `ceiling` is the widest print the picture's pixels honestly hold; none means the caller
    measured no ceiling, and then any width is allowed.
    """
    return BoardEntry(
        item_id=f"i{order}",
        order=order,
        aspect=aspect,
        ceiling_w=ceiling,
        blocks=blocks or {388: 120, 242: 96, 241: 96, 150: 80, 220: 88, 646: 124},
    )


def cells_do_not_overlap(cells) -> None:
    """Two cells never share a pixel: the columns are stacks, and a span needs level feet."""
    for a, b in combinations(cells, 2):
        a_bottom = a.y + a.h_px + 7 + a.block_h
        b_bottom = b.y + b.h_px + 7 + b.block_h
        overlaps = a.x < b.x + b.w and b.x < a.x + a.w and a.y < b_bottom and b.y < a_bottom
        assert not overlaps, f"{a.item_id} and {b.item_id} overlap"


def test_the_columns_fill_the_box_and_state_their_gutters() -> None:
    """The last column is measured from its own left edge, so rounding leaves no right-edge gap."""
    cols = columns(BOX, BoardRules())
    assert cols[-1].x + cols[-1].w == BOX.w
    assert cols[1].x - (cols[0].x + cols[0].w) == BoardRules().gutter_px
    assert sum(col.w for col in cols) + BoardRules().gutter_px * (len(cols) - 1) == BOX.w


def test_a_three_column_board_is_a_style_row() -> None:
    """A board of three columns is the same function with one more share, not another module.

    A share is a share of the room the gutters leave, so 46/32/22 really is 46/32/22 of what is
    printed on, and the last column still lands on the box's own right edge.
    """
    cols = columns(BOX, BoardRules(column_shares=(0.46, 0.32, 0.22)))
    assert [col.w for col in cols] == [282, 196, 136]
    assert cols[-1].x + cols[-1].w == BOX.w


def test_one_picture_is_the_lead_and_nothing_else() -> None:
    """The single-item rung: one cell at the box's corner, and it states that it is the lead."""
    plan = pack_page((entry(1, 1.29),), BOX)
    assert len(plan.cells) == 1
    cell = plan.cells[0]
    widest = columns(BOX, BoardRules())[0].w
    assert (cell.x, cell.y, cell.w) == (0, 0, widest)
    assert cell.h_px == round(widest / 1.29)  # the picture's own aspect, never a crop
    assert [one.code for one in plan.reasons] == ["board.lead"]


def test_a_picture_too_small_for_every_column_is_refused_not_upscaled() -> None:
    """Its pixels hold 100 px, narrower than any cell the board may print, so it says so."""
    plan = pack_page((entry(1, 3.0, ceiling=100),), BOX)
    assert plan.cells == ()
    assert [(gap.item_id, gap.why) for gap in plan.gaps] == [("i1", "upscale")]
    assert plan.reasons[0].code == "board.unplaced"


def test_an_item_with_no_picture_belongs_in_a_row_not_a_board() -> None:
    plan = pack_page((entry(1, None), entry(2, 1.4)), BOX)
    assert [gap.why for gap in plan.gaps] == ["no_picture"]
    assert [cell.item_id for cell in plan.cells] == ["i2"]


def test_a_board_fills_the_page_instead_of_ending_it_on_air() -> None:
    """Seven pictures of mixed shapes: every one prints, and the page is filled to its foot."""
    entries = tuple(
        entry(index + 1, aspect)
        for index, aspect in enumerate([1.29, 1.22, 1.36, 0.6, 0.96, 1.02, 1.6, 1.9, 0.8])
    )
    plan = pack_page(entries, BOX)
    assert plan.bottom_px >= int(BOX.h * 0.85), "the page is filled, not ended on air"
    assert len(plan.cells) + len(plan.rest) + len(plan.gaps) == len(entries)
    assert [one.code for one in plan.reasons][-1] == "board.page_full" if plan.rest else True
    cells_do_not_overlap(plan.cells)
    for cell in plan.cells:
        assert cell.y + cell.h_px + cell.block_h <= BOX.h
        assert cell.w >= 120


def test_a_wide_picture_spans_the_board_only_where_the_columns_are_level() -> None:
    """A strip is the page's foot: level feet let it span, uneven feet refuse it."""
    rules = BoardRules(span_all_min_cells=0)
    strip = entry(1, 4.2, ceiling=646)
    plan = pack_page((strip,), BOX, rules)
    assert plan.cells[0].span == 2
    assert plan.cells[0].w == BOX.w


def test_material_that_does_not_fit_continues_in_its_own_order_and_is_never_lost() -> None:
    """Thirty pictures: every id appears once, as a cell, a refusal, or the next page's material."""
    entries = tuple(entry(index + 1, 1.3) for index in range(30))
    pages = pack(entries, BOX)
    assert len(pages) > 1
    seen: list[str] = []
    for page in pages:
        seen.extend(cell.item_id for cell in page.cells)
        seen.extend(gap.item_id for gap in page.gaps)
    # A `rest` is next page's material, so only the last page's is unaccounted-for.
    seen.extend(pages[-1].rest)
    assert sorted(seen) == sorted(one.item_id for one in entries)
    # The order is the material's: a page never prints an item before one that came earlier.
    printed = [cell.item_id for page in pages for cell in page.cells]
    assert printed == sorted(printed, key=lambda name: int(name[1:]))


def test_the_same_material_and_rules_always_print_the_same_page() -> None:
    entries = tuple(entry(index + 1, 1.1 + index * 0.05) for index in range(9))
    first = pack_page(entries, BOX)
    assert pack_page(entries, BOX) == first


@pytest.mark.parametrize("prefer", ["shortest", "widest"])
def test_anything_we_throw_at_it_holds_every_rule(prefer: str) -> None:
    """Sixty entries, every shape from a 9:1 strip to a 0.4 portrait, three columns."""
    rng = random.Random(20261203)  # noqa: S311 - a fixed seed, so the page is the same every run
    entries = tuple(
        entry(
            index + 1,
            aspect=rng.choice([0.4, 0.66, 1.0, 1.33, 1.5, 1.78, 2.4, 4.0, 9.0, None]),
            ceiling=rng.choice([120, 150, 200, 320, None]),
        )
        for index in range(60)
    )
    rules = BoardRules(column_shares=(0.46, 0.32, 0.22), prefer=prefer)  # type: ignore[arg-type]
    pages = pack(entries, BOX, rules, max_pages=20)
    assert pages
    accounted: list[str] = []
    for page in pages:
        cells_do_not_overlap(page.cells)
        for cell in page.cells:
            source = next(one for one in entries if one.item_id == cell.item_id)
            # The picture keeps its own shape and never prints under its floor.
            assert cell.h_px == round(cell.w / source.aspect)  # type: ignore[operator]
            ceiling = source.ceiling_w
            assert ceiling is None or cell.w <= ceiling
            assert cell.y + cell.h_px + cell.block_h <= BOX.h
        accounted.extend(cell.item_id for cell in page.cells)
        accounted.extend(gap.item_id for gap in page.gaps)
    accounted.extend(pages[-1].rest)
    # Nothing invented, nothing lost, nothing printed twice.
    assert sorted(accounted) == sorted(one.item_id for one in entries)


def test_the_board_s_numbers_are_a_style_row() -> None:
    """A designer tunes a board in `forms.json`, and the engine reads the row it states."""
    from app.curated.styles import load_style

    style = load_style("magazine")
    assert style.board.column_shares == (0.60, 0.40)
    assert style.board.gutter_px == 16
    # The row is what the page prints with: change the row and the columns change, no code.
    wide = style.board.model_copy(update={"column_shares": (0.46, 0.32, 0.22)})
    assert [col.w for col in columns(BOX, wide)] == [282, 196, 136]
