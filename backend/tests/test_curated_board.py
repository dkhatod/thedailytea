"""The board's filling, held to its three rules and to its one promise: it is exact.

A band is a contiguous run of pictures scaled so the run and its gutters **exactly fill the
measure**, so a band cannot have a horizontal gap anywhere: its height is found, not chosen. The
only decision is where the bands end, and `_search` solves that exactly for the style's cost.

The tests below are invariants a reader would notice, and one proof of optimality: for a small
case the tests enumerate **every** partition and assert the page the engine printed is the cheapest
of them. A greedy row-filler fails that test; this is the difference between a board that looks
arranged and one that is.
"""

from __future__ import annotations

import random
from itertools import combinations

import pytest

from app.curated.contracts.board import (
    BoardBox,
    BoardCell,
    BoardEntry,
    BoardInsets,
    BoardPlan,
    BoardRules,
)
from app.curated.flow.settle.pack_board import band_height, band_widths, pack, pack_page

BOX = BoardBox(w=646, h=963)
#: The block heights a caller measures for the widths a 646 px measure produces.
BLOCKS = {120: 84, 150: 92, 200: 104, 250: 112, 300: 120, 400: 126, 500: 130, 600: 132, 646: 134}


def entry(order: int, aspect: float | None, ceiling: int | None = None) -> BoardEntry:
    """One piece of material: its picture's own frame, its print ceiling, and its words' cost."""
    return BoardEntry(
        item_id=f"i{order}",
        order=order,
        aspect=aspect,
        ceiling_w=ceiling,
        blocks=dict(BLOCKS),
    )


def band_runs(plan: BoardPlan) -> list[tuple[BoardCell, ...]]:
    """The cells of each band, in band order."""
    return [tuple(cell for cell in plan.cells if cell.band == band.index) for band in plan.bands]


def test_a_band_s_fill_is_solved_not_guessed() -> None:
    """`H = (W - (k-1)g) / Σa`, and the widths at that H sum back to W with their gutters."""
    rules = BoardRules()
    height = band_height(1.29 + 1.22, measure=BOX.w, gutter=rules.gutter_px, cells=2)
    assert height == round((646 - 16) / 2.51)
    widths = band_widths((1.29, 1.22), measure=BOX.w, gutter=rules.gutter_px, height=height)
    assert sum(widths) + rules.gutter_px == BOX.w


def test_every_band_exactly_fills_the_measure() -> None:
    """The board's promise: sum of a band's widths and gutters is the measure, to the pixel."""
    entries = tuple(
        entry(index + 1, aspect) for index, aspect in enumerate([1.29, 1.22, 1.36, 0.66])
    )
    plan = pack_page(entries, BOX)
    assert plan.bands
    for run in band_runs(plan):
        assert sum(cell.w for cell in run) + BoardRules().gutter_px * (len(run) - 1) == BOX.w


def test_a_band_is_one_height_and_one_line() -> None:
    """Every picture in a band shares its top and its height: that is what makes it a band."""
    entries = tuple(entry(index + 1, aspect) for index, aspect in enumerate([1.29, 1.22, 1.36]))
    plan = pack_page(entries, BOX)
    for run in band_runs(plan):
        assert len({cell.y for cell in run}) == 1
        assert len({cell.h_px for cell in run}) == 1


def test_a_picture_keeps_its_own_aspect_and_is_never_upscaled() -> None:
    """The cell's box is its frame at the band's height; and no width passes the ceiling."""
    entries = (
        entry(1, 1.29, ceiling=400),
        entry(2, 1.22, ceiling=306),
        entry(3, 1.36, ceiling=280),
    )
    plan = pack_page(entries, BOX)
    assert plan.cells
    by_id = {one.item_id: one for one in entries}
    for cell in plan.cells:
        source = by_id[cell.item_id]
        assert source.aspect is not None
        assert abs(cell.w - round(cell.h_px * source.aspect)) <= 2
        assert source.ceiling_w is None or cell.w <= source.ceiling_w
        assert cell.w >= BoardRules().min_cell_w


def test_a_picture_whose_pixels_hold_nothing_readable_is_refused_once() -> None:
    """100 px can never hold a readable cell, so the board says why once and prints the rest."""
    plan = pack_page((entry(1, 1.4, ceiling=100), entry(2, 1.4)), BOX)
    assert [(gap.item_id, gap.why) for gap in plan.gaps] == [("i1", "upscale")]
    assert [cell.item_id for cell in plan.cells] == ["i2"]


def test_an_item_with_no_picture_belongs_in_a_row_not_a_board() -> None:
    plan = pack_page((entry(1, None), entry(2, 1.4)), BOX)
    assert [gap.why for gap in plan.gaps] == ["no_picture"]


def test_the_page_the_engine_prints_is_the_cheapest_of_every_partition() -> None:
    """Exactness: enumerate every way to cut six pictures into bands and check the price.

    A greedy filler that closes a band as soon as the measure is covered cannot pass this: the
    cheapest page here needs a band that a greedy walk would already have closed.
    """
    aspects = [1.9, 0.66, 0.8, 1.02, 1.6, 2.4]
    entries = tuple(entry(index + 1, aspect) for index, aspect in enumerate(aspects))
    rules = BoardRules()
    plan = pack_page(entries, BOX, rules)

    def price(partition: tuple[tuple[int, ...], ...]) -> float:
        """The same cost the engine charges, computed from the outside."""
        used = 0.0
        total = 0.0
        for band_index, run in enumerate(partition):
            the_aspects = tuple(aspects[index] for index in run)
            height = band_height(
                sum(the_aspects), measure=BOX.w, gutter=rules.gutter_px, cells=len(run)
            )
            widths = band_widths(the_aspects, measure=BOX.w, gutter=rules.gutter_px, height=height)
            blocks = [
                entries[index].block_h(width) for index, width in zip(run, widths, strict=True)
            ]
            target = rules.band_targets[band_index % len(rules.band_targets)]
            miss = abs(height - target) / target
            spread = (max(blocks) - min(blocks)) / target
            total += miss**rules.deviation_power * len(run) + rules.evenness_weight * spread
            used += height + rules.block_gap_px + max(blocks) + rules.band_gap_px
            if used - rules.band_gap_px > BOX.h:
                return float("inf")  # a partition the page cannot hold is no candidate
        return total + rules.fill_weight * max(0, BOX.h - (used - rules.band_gap_px)) / BOX.h

    def partitions(remaining: tuple[int, ...]) -> list[tuple[tuple[int, ...], ...]]:
        if not remaining:
            return [()]
        out: list[tuple[tuple[int, ...], ...]] = []
        for size in range(1, min(len(remaining), rules.max_band_cells) + 1):
            head, tail = remaining[:size], remaining[size:]
            for one in partitions(tail):
                out.append((head, *one))
        return out

    # A page may stop before the material does: everything from that point continues on the next
    # page, so every prefix partition is a candidate, not only the whole list.
    candidates = [one for stop in range(len(aspects) + 1) for one in partitions(tuple(range(stop)))]
    best = min(price(one) for one in candidates)
    assert plan.cost == pytest.approx(best, abs=1e-6)


def test_the_page_fills_or_says_how_much_air_it_left() -> None:
    """No band of the material that is left fills the measure, so the page states its air."""
    entries = tuple(entry(index + 1, aspect) for index, aspect in enumerate([1.9, 0.66, 0.8, 1.02]))
    plan = pack_page(entries, BOX)
    air = [one for one in plan.reasons if one.code == "board.air"]
    assert air, "a board that ends on air must say so"
    assert air[0].params["bottom_px"] == plan.bottom_px
    assert plan.bottom_px + int(air[0].params["px"]) == BOX.h  # type: ignore[call-overload]


def test_the_rhythm_is_a_parameter_and_moves_the_band_boundaries() -> None:
    """Change only the row: the bands cut somewhere else, and nothing in the engine moves."""
    entries = tuple(entry(index + 1, 1.1 + index * 0.12) for index in range(8))
    flat = pack_page(entries, BOX, BoardRules(band_targets=(200,)))
    falling = pack_page(entries, BOX, BoardRules(band_targets=(320, 150)))
    assert [(band.cells, band.height_px) for band in flat.bands] != [
        (band.cells, band.height_px) for band in falling.bands
    ]


def test_material_that_does_not_fit_continues_in_its_own_order_and_is_never_lost() -> None:
    """Forty pictures: every id appears once, and a page never prints one out of its order."""
    entries = tuple(entry(index + 1, 1.1) for index in range(40))
    pages = pack(entries, BOX)
    assert len(pages) > 1
    accounted: list[str] = []
    for page in pages:
        accounted.extend(cell.item_id for cell in page.cells)
        accounted.extend(gap.item_id for gap in page.gaps)
    accounted.extend(pages[-1].rest)
    assert sorted(accounted) == sorted(one.item_id for one in entries)
    printed = [cell.item_id for page in pages for cell in page.cells]
    assert printed == sorted(printed, key=lambda name: int(name[1:]))


def test_the_same_material_and_rules_always_print_the_same_page() -> None:
    entries = tuple(entry(index + 1, 1.0 + index * 0.07) for index in range(9))
    assert pack_page(entries, BOX) == pack_page(entries, BOX)


@pytest.mark.parametrize("ceiling", [None, 300])
def test_anything_we_throw_at_it_holds_every_rule(ceiling: int | None) -> None:
    """Two hundred entries, a 9:1 strip to a 0.4 portrait: every rule holds at once."""
    rng = random.Random(20261203)  # noqa: S311 - a fixed seed, so the page is the same every run
    shapes = [0.4, 0.66, 1.0, 1.33, 1.5, 1.78, 2.4, 4.0, 9.0, None]
    entries = tuple(
        entry(index + 1, aspect=rng.choice(shapes), ceiling=ceiling) for index in range(200)
    )
    rules = BoardRules(band_targets=(280, 200, 170))
    pages = pack(entries, BOX, rules, max_pages=20)
    assert pages
    by_id = {one.item_id: one for one in entries}
    accounted: list[str] = []
    for page in pages:
        for run in band_runs(page):
            assert sum(cell.w for cell in run) + rules.gutter_px * (len(run) - 1) == BOX.w
            assert len({cell.y for cell in run}) == 1
        for cell in page.cells:
            source = by_id[cell.item_id]
            # The width is its frame's, within the pixel the band's fair share can move it.
            assert source.aspect is not None
            assert abs(cell.w - round(cell.h_px * source.aspect)) <= 2
            assert source.ceiling_w is None or cell.w <= source.ceiling_w
            assert cell.w >= rules.min_cell_w
            assert cell.bottom <= BOX.h
        for a, b in combinations(page.cells, 2):
            assert not (
                a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.bottom and b.y < a.bottom
            ), f"{a.item_id} and {b.item_id} overlap"
        accounted.extend(cell.item_id for cell in page.cells)
        accounted.extend(gap.item_id for gap in page.gaps)
    accounted.extend(pages[-1].rest)
    assert sorted(accounted) == sorted(one.item_id for one in entries)


def test_the_board_s_own_margins_and_frames_are_rows_of_the_same_equation() -> None:
    """Space is part of the fill, not a drawing on top of it: insets and frames resize the picture.

    A board inset by 20 px on each side fills 606, not 646, and a framed board is narrower per
    picture by twice the frame. Both bands still fill exactly, which is the rule this proves.
    """
    entries = tuple(entry(index + 1, aspect) for index, aspect in enumerate([1.29, 1.22, 1.36]))
    plain = pack_page(entries, BOX)
    inset = pack_page(
        entries, BOX, BoardRules(margins=BoardInsets(top=24, right=20, bottom=24, left=20))
    )
    framed = pack_page(entries, BOX, BoardRules(border_px=3, border_tone="head"))

    assert inset.cells[0].x == 20
    assert inset.cells[0].y == 24
    for run in band_runs(inset):
        assert sum(cell.w for cell in run) + 16 * (len(run) - 1) == BOX.w - 40

    for run in band_runs(framed):
        assert sum(cell.w for cell in run) + 2 * 3 * len(run) + 16 * (len(run) - 1) == BOX.w
    assert framed.cells[0].frame_px == 3
    assert framed.cells[0].tone == "head"
    assert framed.cells[0].w < plain.cells[0].w  # the frame is paid for out of the picture
    assert framed.cells[0].x == 3  # the frame sits outside the picture, inside the measure


def test_the_two_spacings_move_the_page_and_nothing_else() -> None:
    """The gutters and the band gaps are rows: widen them and the bands thin, the law holds."""
    entries = tuple(entry(index + 1, 1.1) for index in range(8))
    tight = pack_page(entries, BOX, BoardRules(gutter_px=4, band_gap_px=4))
    loose = pack_page(entries, BOX, BoardRules(gutter_px=24, band_gap_px=40))
    assert tight.bands and loose.bands
    assert loose.bands[0].height_px < tight.bands[0].height_px or loose.bands[0].cells < 5
    for page, gutter in ((tight, 4), (loose, 24)):
        for run in band_runs(page):
            assert sum(cell.w for cell in run) + gutter * (len(run) - 1) == BOX.w
    assert [band.foot_px for band in loose.bands][1:] != [band.foot_px for band in tight.bands][1:]
