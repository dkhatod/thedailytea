"""The perceptual critic: the eye that reads a page's cells (r10, the owner's r9 audit).

The owner read the r9 pages frame by frame and named shapes the judge could not see: a cell
with a hole in it (pp. 7, 9, 11-13), two bands in a row whose still swaps sides (the
checkerboard), a three-frame exhibit that read as three competing stills, and facing pages
that both carried a picture set (pp. 7-8, 9-10). This module proves the four readings on
hand-built pages, then walks the live day's own paper and finds the pages the owner named.

The readings are **stated**, not failed: the failing reading was measured and rejected on the
corpus (it collapsed fullstory 13 -> 11 pages, live 16 -> 12; `evidence/r10-lane4/handoff.md`),
so `score` charges them as its last keys and the pass share stays the composer's floor.

The live day's red proof is a measurement, not a pin: at the r9 tree the reader named pp. 7, 9,
11 and 13 as checkerboards and pp. 6-13 as cells with holes
(`evidence/r10-lane4/result-before.json`), and the sibling grammar lanes are already deleting
those shapes, so a live pin would fail on a better paper.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import Primitive
from app.curated.critic.piece import COMPOUND_STEMS, blocks_of, entry_of
from app.curated.critic.rhythm import CELL_HOLE_PX, COUNTER_CODE, score, spreads_of
from tests.test_curated_critic_fixture import page, picture, plan_of, rule, text
from tests.test_curated_rhythm import FRAME, _prose


def _cell(
    group: str,
    x: int,
    *,
    picture_at: int | None = None,
    title: str = "A cell's line",
    ink: tuple[int, int] = (107, 40),
    foot: int = 378,
) -> list[Primitive]:
    """One cell: its still (if any), its words, and the rule the band draws at `foot`."""
    out: list[Primitive] = []
    if picture_at is not None:
        out.append(
            picture(x, picture_at, 306, 204).model_copy(
                update={"item_id": group, "picture_item_id": group, "group_id": group}
            )
        )
    out.append(text(x, ink[0], 306, ink[1], words=title, item_id=group, group_id=group))
    out.append(rule(x, foot, 306, group_id=group))
    return out


def _two_cells(left: list[Primitive], right: list[Primitive]) -> list[Primitive]:
    return [*left, *right]


# --- the cell's own hole ---------------------------------------------------------------


def test_a_short_cell_over_its_bands_foot_rule_is_a_hole() -> None:
    """A row's shorter cell gets the band's foot rule, and the air above it is the hole.

    The left cell's words reach the band foot; the right cell stops at 147, and the band's
    rule at 378 leaves 231 px of dead air inside one cell. That is the r9 shape the owner
    read as a hole, and the measure names the cell's own numbers.
    """
    page_one = page(
        1,
        _two_cells(
            _cell("rundown:desk:news:left", 74, picture_at=107, ink=(317, 40), foot=378),
            _cell("rundown:desk:news:right", 414, ink=(107, 40), foot=378),
        ),
    )
    spread = spreads_of(plan_of([page_one]), frame=FRAME)[0]
    row = next(one for one in spread.readings if one.code == "rhythm.cell_hole")
    assert row.page == 1
    assert row.params == {
        "cells": 1,
        "gap_px": 378 + 1 - 147,
        "allowed_px": CELL_HOLE_PX,
    }
    assert row.finding.kind == "limit", "a reading is a structured reason, never prose"
    assert "rhythm.cell_hole" not in spread.codes, "the search keeps its pass share"


def test_a_cell_that_reaches_its_foot_rule_is_not_a_hole() -> None:
    """The same row with the short cell's words one step under the band's rule: no hole."""
    page_one = page(
        1,
        _two_cells(
            _cell("rundown:desk:news:left", 74, picture_at=107, ink=(317, 40), foot=378),
            _cell("rundown:desk:news:right", 414, ink=(318, 40), foot=378),
        ),
    )
    spread = spreads_of(plan_of([page_one]), frame=FRAME)[0]
    assert not [one for one in spread.readings if one.code == "rhythm.cell_hole"]


# --- the checkerboard ------------------------------------------------------------------


def _band(foot: int, *, still_left: bool) -> list[Primitive]:
    """Two cells on one foot, with the still on the side the caller names."""
    left = _cell(f"rundown:desk:news:l{foot}", 74, picture_at=107 if still_left else None)
    right = _cell(f"rundown:desk:news:r{foot}", 414, picture_at=107 if not still_left else None)
    return _two_cells(left, right)


def test_two_bands_that_swap_the_stilled_side_are_a_checkerboard() -> None:
    """`(tile, row)` then `(row, tile)`: the eye traces a diagonal, not two rows."""
    page_one = page(1, [*_band(378, still_left=True), *_band(662, still_left=False)])
    spread = spreads_of(plan_of([page_one]), frame=FRAME)[0]
    row = next(one for one in spread.readings if one.code == "rhythm.checkerboard")
    assert row.params == {"pairs": 1, "bands": 2}
    assert "rhythm.checkerboard" not in spread.codes


def test_a_band_that_keeps_its_stilled_side_is_not_a_checkerboard() -> None:
    """Two bands with the still on the left both times are a column, not a zig-zag."""
    page_one = page(1, [*_band(378, still_left=True), *_band(662, still_left=True)])
    spread = spreads_of(plan_of([page_one]), frame=FRAME)[0]
    assert not [one for one in spread.readings if one.code == "rhythm.checkerboard"]


# --- the compound visual mass ----------------------------------------------------------


def _frame(item_id: str, x: int, y: int, *, stem: str = "exhibit", plate: str = "plate-1") -> list:
    """One frame of a compound container: its own story, its own picture, its plate's group."""
    return [
        picture(x, y, 306, 204).model_copy(
            update={
                "item_id": item_id,
                "picture_item_id": item_id,
                "group_id": f"{stem}:{plate}:{item_id}",
            }
        )
    ]


def test_three_frames_of_one_exhibit_are_one_visual_mass() -> None:
    """The frames name their own stories; the reader sees one plate, so the judge does too."""
    primitives = [
        *_frame("frame-1", 74, 107),
        *_frame("frame-2", 414, 107),
        *_frame("frame-3", 414, 315),
    ]
    blocks = blocks_of(page(1, primitives))
    assert len(blocks) == 1, "a three-frame plate is one piece, never three competing stills"
    plate = blocks[0]
    assert plate.group_id == "exhibit:plate-1"
    assert plate.kind == "tile"
    assert plate.picture_px == 3 * 306 * 204, "the plate's still mass is its frames added"
    assert plate.item_id is None, "a plate is not one story, whatever its frames name"


def test_two_exhibits_on_a_page_are_two_masses() -> None:
    """The container id decides the mass: two plates are two pieces."""
    primitives = [
        *_frame("a", 74, 107, plate="one"),
        *_frame("b", 74, 400, plate="two"),
    ]
    assert len(blocks_of(page(1, primitives))) == 2


def test_the_published_convention_is_the_three_stems_the_siblings_compose_into() -> None:
    """The swarm convention: `exhibit:`, `strip:` and `plate:` name one container, two segments."""
    for stem in COMPOUND_STEMS:
        frame = _frame("a", 74, 107, stem=stem)[0]
        blocks = blocks_of(page(1, [frame]))
        assert blocks[0].group_id == f"{stem}:plate-1"


def test_a_compound_plate_is_the_spread_s_entry_when_its_mass_is_largest() -> None:
    """Three frames under a single 306x204 hero still are the entry: the plate is one mass."""
    plate = [
        *_frame("a", 74, 107),
        *_frame("b", 74, 400),
        *_frame("c", 74, 700),
    ]
    hero = [
        picture(414, 107, 306, 204).model_copy(
            update={"item_id": "hero", "picture_item_id": "hero", "group_id": "rundown:desk:news:h"}
        )
    ]
    blocks = blocks_of(page(1, [*plate, *hero]))
    plate_block = next(one for one in blocks if one.group_id == "exhibit:plate-1")
    assert plate_block.picture_px > next(one.picture_px for one in blocks if one.item_id == "hero")
    assert entry_of(blocks) is plate_block


def test_a_plate_is_one_block_in_the_run() -> None:
    """Three exhibit frames are one tile in reading order, so they never make a run of three."""
    primitives = [
        *_frame("f1", 74, 107),
        *_frame("f2", 414, 107),
        *_frame("f3", 414, 315),
        *_cell("rundown:desk:news:tile", 74, picture_at=700, ink=(908, 40), foot=1000),
    ]
    page_one = page(1, primitives, section="exhibit")
    page_two = page(2, _prose("lead-1", 74, 107, 24, w=646), section="exhibit")
    spread = spreads_of(plan_of([page_one, page_two]))[0]
    assert "rhythm.run" not in spread.codes


# --- the counterpoint across the gutter ------------------------------------------------


def _still_page(n: int, count: int) -> list[Primitive]:
    """A page carrying `count` stills, each its own story."""
    return [
        picture(74 + (index % 2) * 340, 107 + (index // 2) * 300, 306, 204).model_copy(
            update={
                "item_id": f"still-{n}-{index}",
                "picture_item_id": f"still-{n}-{index}",
                "group_id": f"rundown:desk:news:still-{n}-{index}",
            }
        )
        for index in range(count)
    ]


def test_two_facing_pages_of_stills_are_a_counterpoint() -> None:
    """pp. 7-8 and 9-10 of the r9 day: both pages carry a picture set, so neither is light."""
    plan = plan_of(
        [
            page(1, _still_page(1, 2), section="news"),
            page(2, _still_page(2, 2), section="news"),
        ]
    )
    spread = spreads_of(plan, frame=FRAME)[0]
    assert spread.counterpoint
    row = next(one for one in spread.stated if one.code == COUNTER_CODE)
    assert row.params == {"stills": 4, "least": 2, "most": 2, "wanted": 2}
    assert score(plan, FRAME)[6] == -1.0, "the judge charges the share as its last key"


def test_one_light_facing_page_is_not_a_counterpoint() -> None:
    """The pair the search should be able to reach: one page of stills, one page of words."""
    plan = plan_of(
        [
            page(1, _still_page(1, 2), section="news"),
            page(2, _prose("lead-1", 74, 107, 24, w=646), section="news"),
        ]
    )
    assert not spreads_of(plan, frame=FRAME)[0].counterpoint
    assert score(plan, FRAME)[6] == 0.0


def test_a_spread_with_one_still_a_page_is_not_a_counterpoint() -> None:
    """Two stills in all is a page with a picture and a page with a picture, not two sets."""
    plan = plan_of(
        [
            page(1, _still_page(1, 1), section="news"),
            page(2, _still_page(2, 1), section="news"),
        ]
    )
    assert not spreads_of(plan, frame=FRAME)[0].counterpoint
