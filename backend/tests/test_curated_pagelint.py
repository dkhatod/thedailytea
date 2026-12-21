"""The page lint: the faults the owner named fail a gate before any eye sees a PNG.

Owner decision 13 (23 November): known page faults — intersecting text boxes, an empty
grid cell, a closing field past a limit, text under 4.5:1, more than one page number —
fail the lane's gate. The rules live in the critic, and `app.curated.probes.pagelint` is the
one command a lane runs before it shoots a sheet. Each test here is the falsifier for
one class: a plan that must fire, and a plan that must not.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import Page
from app.curated.critic import check
from app.curated.critic.contrast import text_contrast
from app.curated.critic.fill import closing_fields
from app.curated.critic.rules.space import furniture
from tests.test_curated_critic_fixture import (
    COLS,
    FRAME,
    LEFT,
    STYLE,
    TOP,
    page,
    palette_of,
    plenty,
    text,
    world_of,
)

#: The style's own one-sixth law (§8): the most empty page a fill may leave, in px.
LIMIT_PX = STYLE.fit.slack_max_px

#: The printer's mark that closes an edition (§7.6): the sign, not prose.
MARK = "- 30 -"


def close_page(
    n: int,
    *,
    body_bottom: int,
    mark_y: int = 1074,
    folio: bool = False,
    air: bool = False,
) -> Page:
    """One page that closes the edition: a last row, the mark, and its folio on request."""
    primitives = [
        text(LEFT, body_bottom - 24, w=646, words="the last row of the paper"),
        text(LEFT + 306, mark_y, w=30, h=20, role="credit", words=MARK),
    ]
    if folio:
        primitives += [
            text(LEFT, 1090, w=161, h=15, role="folio", words="THE DAILY TEA", size=15),
            text(LEFT + 161, 1090, w=161, h=15, role="folio", words=str(n), size=15),
            text(LEFT + 322, 1090, w=161, h=15, role="folio", words="WEEKEND", size=15),
        ]
    return page(n, primitives, air=air)


# --- the closing field: a page's deliberate air has a limit -------------------------


def test_a_field_past_the_limit_fires() -> None:
    """The brief's F4: half the page empty between the list and the close is a fault."""
    world = world_of([plenty(1), close_page(2, body_bottom=500)])
    rows = closing_fields(world.context)
    assert [row.code for row in rows] == ["fill.field_over_limit"]
    assert rows[0].page == 2
    assert rows[0].params["field_px"] > LIMIT_PX
    assert rows[0].params["limit_px"] == LIMIT_PX


def test_a_small_closing_field_passes() -> None:
    """A close that stands one breath above the last row is the designed ending."""
    world = world_of([plenty(1), close_page(2, body_bottom=mark_close_under(MARK_Y))])
    assert closing_fields(world.context) == []


def test_a_back_cover_may_breathe() -> None:
    """Page kit §7.6: the end panel may take a page of its own and breathe like the cover."""
    world = world_of([plenty(1), close_page(2, body_bottom=500, air=True)])
    assert closing_fields(world.context) == []


#: Where the mark stands on a page that ends full: the foot's own air, not a field.
MARK_Y = 1074


def mark_close_under(mark_y: int) -> int:
    """The body bottom that leaves a field inside the limit, under a mark at `mark_y`."""
    return mark_y - 72 - 24


# --- one page, one number -----------------------------------------------------------


def test_a_folio_and_the_mark_on_one_page_fire() -> None:
    """The brief's F3: '- 30 -' beside a folio that prints the page number is two numbers."""
    world = world_of([plenty(1), close_page(2, body_bottom=1074 - 120, folio=True)])
    rows = furniture(world.context)
    assert "furniture.two_numbers" in [row.code for row in rows]


def test_the_mark_alone_prints_one_number() -> None:
    """A close with no folio breaks no rule: the mark is the page's one number."""
    world = world_of([plenty(1), close_page(2, body_bottom=1074 - 120)])
    codes = [row.code for row in furniture(world.context)]
    assert "furniture.two_numbers" not in codes


def test_a_body_folio_without_the_mark_prints_one_number() -> None:
    """Every body page prints the house folio; only the close adds a second number."""
    body = page(
        1,
        [
            text(LEFT, TOP, w=646, words="a row"),
            text(LEFT, 1090, w=161, h=15, role="folio", words="THE DAILY TEA", size=15),
            text(LEFT + 161, 1090, w=161, h=15, role="folio", words="1", size=15),
            text(LEFT + 322, 1090, w=161, h=15, role="folio", words="WEEKEND", size=15),
        ],
    )
    world = world_of([body])
    codes = [row.code for row in furniture(world.context)]
    assert "furniture.two_numbers" not in codes


# --- an empty grid cell is a fault the judge already states ------------------------


def test_a_grid_row_one_cell_short_fires() -> None:
    """The judge's eighth check, wired into the rule set: a row prints every column."""
    row_one = [
        text(COLS[0], TOP, w=306, h=100, words="left cell"),
        text(COLS[1], TOP, w=306, h=100, words="right cell"),
    ]
    row_two = [text(COLS[0], TOP + 120, w=306, h=100, words="left cell again")]
    cells = [
        one.model_copy(update={"item_id": f"c{index}"})
        for index, one in enumerate((*row_one, *row_two))
    ]
    world = world_of([page(1, cells), plenty(2)])
    codes = [row.code for row in check(world.plan, world.editorial, world.facts, world.style)]
    assert "rhythm.empty_cell" in codes


# --- text under the floor: the gate's class has a live falsifier --------------------


def test_a_word_under_the_floor_fires() -> None:
    """No corpus page earns this row today, so the class is proved by a planted one."""
    gold = palette_of(paper="#f2eee4", accent="#e0b26a")
    below = page(1, [text(LEFT, TOP, w=646, tone="accent", size=15, words="gold on cream")])
    world = world_of([below], palette=gold)
    rows = text_contrast(world.context)
    assert rows and rows[0].code == "text_contrast.below_floor"
    assert rows[0].params["ratio"] < 4.5


# --- the gate itself: one command, every fault named --------------------------------


def test_the_gate_names_each_page_it_fails() -> None:
    """The gate prints day, frame, page and params for every lint row, and fails."""
    from app.curated.probes import pagelint

    world = world_of(
        [
            page(
                1, [text(LEFT, TOP, w=306, words="over"), text(LEFT, TOP + 4, w=306, words="lap")]
            ),
            close_page(2, body_bottom=500, folio=True),
        ]
    )
    rows = check(world.plan, world.editorial, world.facts, world.style)
    lines = pagelint.lint_rows(rows, day="probe", frame=FRAME.frame_id)
    assert any("overlap.two_boxes" in line and "p1" in line for line in lines)
    assert any("furniture.two_numbers" in line and "p2" in line for line in lines)
    assert any("fill.field_over_limit" in line for line in lines)
    assert pagelint.failed(lines) is True


# --- the ratchet: debt is recorded, a new or increased finding fails ---------------


KNOWN = "[pagelint] live-2026-11-16 a4 p48 overlap.two_boxes by=20 bx=646 x=74 y=143"
KEY = "live-2026-11-16|a4|p48|overlap.two_boxes"


def test_a_known_row_passes_the_ratchet() -> None:
    """The recorded debt is visible, but it cannot block a lane that did not add it."""
    from app.curated.probes import pagelint

    code, out = pagelint.verdict([KNOWN, KNOWN], {KEY: 2})
    assert code == 0
    assert any("2 known fault" in line for line in out)


def test_a_new_or_increased_row_fails_the_ratchet() -> None:
    """A fault no baseline records, or more of a recorded fault, is a regression."""
    from app.curated.probes import pagelint

    code, out = pagelint.verdict([KNOWN, KNOWN, KNOWN], {KEY: 2})
    assert code == 1
    assert any("NEW" in line and "3 > 2" in line for line in out)
    code, out = pagelint.verdict([KNOWN, "[pagelint] probe a4 p1 rhythm.empty_cell"], {KEY: 2})
    assert code == 1
    assert any("NEW" in line and "rhythm.empty_cell" in line for line in out)


def test_a_fixed_row_tells_the_lane_to_shrink_the_baseline() -> None:
    """Fewer findings are a win, but the debt file must follow the fix."""
    from app.curated.probes import pagelint

    code, out = pagelint.verdict([KNOWN], {KEY: 2})
    assert code == 0
    assert any("FIXED" in line and "1 < 2" in line for line in out)
    assert any("--write-baseline" in line for line in out)


def test_strict_keeps_the_fail_at_head_behaviour(tmp_path) -> None:
    """A new page can still demand zero findings instead of the ratchet's debt."""
    from app.curated.probes import pagelint

    code, out = pagelint.verdict([KNOWN], {KEY: 2}, strict=True)
    assert code == 1
    assert not out


def test_the_baseline_file_counts_a_day_frame_page_and_code(tmp_path) -> None:
    """The debt key drops params: two overlaps on one page are two rows of one key."""
    from app.curated.probes import pagelint

    other = KNOWN.replace("y=143", "y=172")
    path = tmp_path / "baseline.json"
    pagelint.write_baseline([KNOWN, other, KNOWN.replace("p48", "p49")], path)
    assert pagelint.read_baseline(path) == {KEY: 2, KEY.replace("p48", "p49"): 1}
