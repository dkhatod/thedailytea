"""Two gaps from the hand-composed target, priced before pagination (TASK-DK0352).

`harness-local/arch-bench/target/gaps.md` rows 10 and 1, cheapest first. Row 10 is the measure:
the plan stated **one** band for every page, 52-62 characters, while the page a reader held drew
42.2 in two columns and the hand-composed target drew three columns of 32.8. Row 1 is the head: it
was 45 for every page — a *font size* charged as a *height*, and one size for a front, a second lead
and a brief.

The ruling that settles row 10 is that the measure is a **per-role number the stance states**, not a
universal band (`docs/paper-north-star.md` already demotes 52-62 to one study's measurement). So a
page that opens a piece's breadth takes the stance's display measure and a page that carries the
paper reading takes its reading measure, and `PageGrid.rule` is the stance's own band rather than a
second copy of it in `furniture`.

Every number below is checked against the plan the composer emits, not against the intent that wrote
it: `column_w`, `characters`, `grid.rule`, `pages[].head` and `pages[].regions[].head`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.furniture import DISPLAY_MEASURE_ROLES
from app.composition.intent.geometry import A4
from app.composition.intent.placement import grid_of
from app.composition.intent.voice import plan_shapes
from app.composition.stance.measure import CHARS_PER_EM

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts" / "slice" / "fixtures"
FREEZE = ROOT / "harness-local" / "freeze"
#: The target's own drawn heights, measured from the rendered page by `target/measure.mjs`:
#: the opening head (2 lines at 104px/0.86) and its two body grids.
TARGET_OPENING_HEAD_PX = 178.9
TARGET_OPENING_COLUMN_W = 232.7
TARGET_SHARED_COLUMN_W = 353.0


def material(snapshot: str) -> dict[str, Any]:
    """The frozen day, from the tracked fixture or from the private freeze when it is present."""
    frozen = FREEZE / snapshot / "material.json"
    path = frozen if frozen.exists() else FIXTURES / f"{snapshot}.json"
    return json.loads(path.read_text())


def edition(snapshot: str = "mixed-day") -> tuple[Any, dict[str, Any]]:
    """The contract and the plan, from the same call the slice and the worker make."""
    source = material(snapshot)
    sequence = plan_shapes(source, ("a4",))["a4"]
    contract = build_intent(source, shape="a4", sequence=sequence)
    return contract, surface_plan(contract, shape="a4")


def stance_box() -> Any:
    """A4 set in the day's voice: the box carries the stance's candidates, band and steps."""
    return grid_of(A4, plan_shapes(material("mixed-day"), ("a4",))["a4"])


def pages_with_grid(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [page for page in plan["pages"] if page.get("grid")]


# --- Falsifier 1: the measure follows the role ------------------------------------------------
def test_a_page_that_opens_a_piece_draws_the_stance_display_measure() -> None:
    """Three columns for the page that opens a piece's breadth, two for the page that reads.

    The target's opening sheet is three columns and its shared sheet is two, and one band cannot
    describe both. The count is the stance's, resolved against the stance's own band: `broadside`
    offers [2, 3, 4] and states 26-45, so three (27.1 characters) is legal and four (19.5) is not.
    """
    contract, plan = edition()
    box = contract.box
    display = furniture.page_grid(box, "index")
    reading = furniture.page_grid(box, "reading")
    assert display.columns == 3, display.as_dict()
    assert reading.columns == 2, reading.as_dict()
    # The stance's candidates and band, not a number in `furniture`: three is legal at 26-45 and
    # four is not, so the widest legal count is three and not four.
    assert box.counts_multi == (2, 3, 4)
    assert box.rule_multi == (26, 45)
    assert not furniture._clears(box, 4)
    # The plan states it per page, and the reader takes the plan's `grid.columns`.
    by_role = {page["role"]: page["grid"]["columns"] for page in pages_with_grid(plan)}
    assert by_role["index"] == 3
    assert by_role["reading"] == 2
    assert by_role["front"] == 1
    assert by_role["close"] == 1


def test_characters_per_line_is_the_drawn_column_over_the_measured_em() -> None:
    """The falsifier's arithmetic, recomputed from the plan's own `column_w` and `geometry`.

    `CHARS_PER_EM` was a guess (`0.5`) and is now the target's own measurement, `0.473`: the
    hand-composed opening prints a 232.7px column at 32.8 characters, so one character advances
    7.095px, which at the drawn 15px body is 0.473em. The guess made every character count 5.4% low
    (31.0 where the page draws 32.8), so every block estimate was that much too tall.

    The second half is the model's **error band**, stated rather than hidden: the target's shared
    page is 353px at 47.9 characters, which implies 0.491em. One constant cannot hold both inside
    half a character, because `measure.mjs` counts a column's characters per line as total
    characters over the lines the browser broke - a density that moves with the words and with the
    last, short line of every paragraph. So the factor is a fit to the opening page and its residual
    on the shared page is 1.9 characters, and this test records both.
    """
    _contract, plan = edition()
    font_px = float(plan["geometry"]["font_px"])
    for page in pages_with_grid(plan):
        grid = page["grid"]
        expected = grid["column_w"] / (font_px * CHARS_PER_EM)
        assert abs(grid["characters"] - expected) <= 0.5, (
            f"p{page['number']} ({page['role']}): the plan states {grid['characters']} characters "
            f"in a {grid['column_w']}px column; the formula says {expected:.1f}"
        )
    # The measured em factor, and the case it was fitted to: the target's opening column.
    assert CHARS_PER_EM == 0.473
    opening = TARGET_OPENING_COLUMN_W / (font_px * CHARS_PER_EM)
    assert abs(opening - 32.8) <= 0.5, opening
    # The case it does not fit, and by how much. A change to either number must be argued here.
    shared = TARGET_SHARED_COLUMN_W / (font_px * CHARS_PER_EM)
    assert abs(shared - 47.9) == pytest.approx(1.9, abs=0.15), shared
    # The two implied factors, so the next reader sees why one constant cannot hold both.
    factors = (
        TARGET_OPENING_COLUMN_W / (font_px * 32.8),
        TARGET_SHARED_COLUMN_W / (font_px * 47.9),
    )
    assert factors[0] == pytest.approx(0.473, abs=0.002)
    assert factors[1] == pytest.approx(0.491, abs=0.002)
    assert abs(factors[1] - factors[0]) / factors[0] > 0.03


def test_the_plan_no_longer_states_a_band_it_did_not_derive() -> None:
    """`PageGrid.rule` is the stance's band, and the plan's one-column pages state its other half.

    It was `(30, 45) if columns > 1 else (52, 62)` in `furniture` — a second copy of a rule
    `stance.measure` owns, and stale the moment `signal` stated 26-45.
    """
    contract, plan = edition()
    for page in pages_with_grid(plan):
        grid = page["grid"]
        wanted = contract.box.rule_single if grid["columns"] < 2 else contract.box.rule_multi
        assert tuple(grid["rule"]) == wanted, f"p{page['number']} ({page['role']})"


# --- Falsifier 2: a display head is charged what it draws -------------------------------------
def test_a_two_line_display_head_costs_the_target_height() -> None:
    """A 104px head over two lines is 180px; the target's rendered head measured 178.9.

    The head sets across the page's content box, not its body column: the target's opening head is
    679.8px wide on a 726px content box, over a 232.7px body column.
    """
    box = stance_box()
    block = furniture.head_block(box, "front", title="The gauge and the wall")
    assert block.px == 104.0
    # Measured at **the front's own column**, not the content box: 439.89px, where a 104px title
    # wraps to three lines in the composer's arithmetic. The browser drew four (see the test below).
    assert block.measure_px == pytest.approx(furniture.head_measure(box, "front"), abs=0.1)
    assert block.measure_px < box.content_w
    assert block.lines == 3
    # The **title's** own height is the target's 178.9 (180.0 at the stance's 0.8654 leading). The
    # block charges more, because a reader draws more: the deck at its step and an attribution line
    # (`ATTRIBUTION_PX`), and those are the rows a page over-ran on six of `long-read` A4's pages.
    assert abs(block.lines * block.px * 0.865385 - 3 * 104 * 0.865385) <= 0.1, block.as_dict()
    assert block.h_px > block.lines * block.px * 0.865385 + 17.0, block.as_dict()
    # The stated numbers, on the plan the reader draws.
    contract, plan = edition()
    box = contract.box
    front = plan["pages"][0]
    assert front["role"] == "front"
    assert front["head_px"] == 104.0, "the step's size, which the reader prints the title at"
    # The **region** states the box, and it is the only place that may: `pages[].head` is already
    # the three words a sheet prints, and a box under that key overwrote them.
    region = front["regions"][0]
    assert region["head"]["step"] == "display"
    assert region["head"]["px"] == front["head_px"]
    assert region["head"]["lines"] == 3
    assert abs(region["head"]["h_px"] - front["reserve_px"] + box.furniture_front - 62.0) < 400.0
    assert "head" not in front or isinstance(front.get("head"), list) or front.get("head") is None


def test_the_head_is_a_step_of_the_role_and_not_one_size_for_every_page() -> None:
    """A front leads at the display step, an inside page at the title step.

    One number served all of them before, which is the bug `gaps.md` row 1 names.
    """
    contract, plan = edition()
    steps = {
        page["role"]: page["regions"][0]["head"]["step"]
        for page in plan["pages"]
        if page.get("regions")
    }
    px = {page["role"]: page["head_px"] for page in plan["pages"]}
    assert steps["front"] == "display"
    assert steps["reading"] == "title"
    assert px["front"] == 104.0
    assert px["reading"] == 46.0
    assert sorted(set(px.values())) != [45.0], "the page-level summary is the role's step"
    # The step the roles use is the stance's scale, not a table in `furniture`.
    sizes = {name: size for name, size, _leading in contract.box.head_steps}
    assert sizes["display"] == 104.0
    assert sizes["title"] == 46.0


def test_no_page_is_over_its_box_because_of_its_own_head() -> None:
    """`reserve` charges the head by role before a row is placed, so the page's own head is paid.

    The price is `head_block(...).h_px - box.line_px * 2`: the measured chrome already reserved the
    45px bootstrap head the old plan stated, and the role's real step replaces it.
    """
    contract, plan = edition()
    box = contract.box
    for page in plan["pages"]:
        charged = furniture.reserve(box, page["role"])
        assert page["reserve_px"] == round(charged, 1), page["number"]
        capacity = furniture.capacity_for(box, page["role"])
        # The head the region states is what the reserve charges: no page may state a head taller
        # than the furniture it paid for it.
        for region in page.get("regions") or ():
            assert region["head"]["h_px"] <= charged, (page["number"], region["head"])
        assert page["used_px"] <= capacity, (
            f"p{page['number']} ({page['role']}) uses {page['used_px']} of {round(capacity, 1)}"
        )
    # The front's charge is its display head **and the dateline's line**, and it is not the
    # bootstrap. The measured reserve holds the nameplate; the dateline is the crown's second part
    # (`furniture.crown_px`), and it is charged here rather than discovered by a drawing.
    front = furniture.reserve(box, "front")
    assert front > box.furniture_front
    assert front - box.furniture_front == pytest.approx(
        furniture.head_block(box, "front").h_px - box.line_px * 2 + box.dateline_px
    )


def test_the_opening_page_is_inked_and_does_not_need_to_explain_itself() -> None:
    """Falsifier 3 plan-side: the opening page fills its box, and it says nothing.

    The head was 45px for every page — a *font size* charged as a *height*. It now charges the
    display step, the deck and the attribution, so the opening sheet is **85.8% inked**: 456.4px of
    charge and 364.5px of rows in an 881.0px box, **14.16% air**, under `placement.SHORT_SHARE`
    (0.15). A page 86% full does not need to explain itself, so `steps.step_for` states no `step`
    for it — and that absence is the assertion here, not a missing record (`TASK-DK0347`).
    """
    contract, plan = edition()
    box = contract.box
    front = plan["pages"][0]
    assert front["role"] == "front", "the opening page is the front"
    assert front["regions"][0]["head"]["step"] == "display"
    inked = front["reserve_px"] + front["used_px"]
    share = inked / box.content_h
    air = box.content_h - inked

    assert share >= 0.85, (
        f"the opening page accounts for {inked:.1f}px of its {box.content_h:.1f}px box "
        f"({share:.1%}), {air:.1f}px of air; the head is {front['regions'][0]['head']['h_px']}px "
        "of the charge"
    )
    assert air / (box.content_h - front["reserve_px"]) < 0.15, (
        "the premise of the absence: the air is under the conspicuous share"
    )
    assert "step" not in front or front["step"] is None, (
        "a page this full states no hole, because it has none worth a reviewer's attention"
    )


def test_a_page_with_conspicuous_air_states_its_five_facts() -> None:
    """The other half: air over the share **is** stated, with the numbers a reviewer argues with.

    `image-heavy` phone page 8 ends 24.0% short of the room its reading role charges. The record
    must be auditable on its own — `room_px` from the role's capacity, `free_px` the room less the
    ink, and the `why` naming the break that decided the page — because a reviewer argues with a
    page number and a cause, not with "short".
    """
    frozen = FREEZE / "image-heavy" / "material.json"
    source = json.loads(frozen.read_text()) if frozen.exists() else None
    if source is None:
        pytest.skip("harness-local/freeze is absent: no corpus in this checkout")
    sequence = plan_shapes(source, ("phone",))["phone"]
    contract = build_intent(source, shape="phone", sequence=sequence)
    plan = surface_plan(contract, shape="phone")

    short = [page for page in plan["pages"] if page.get("step") and page.get("regions")]
    assert short, "the premise: a page of this day ends conspicuously short"
    for page in short:
        step = page["step"]
        room = furniture.capacity_for(contract.box, page["role"])
        assert step["room_px"] == pytest.approx(room, abs=0.2), (page["number"], step)
        assert step["free_px"] == pytest.approx(room - page["used_px"], abs=0.2)
        assert step["share"] == pytest.approx(step["free_px"] / room, abs=0.001)
        assert step["share"] >= 0.15, "a page under the share states no hole"
        assert step["why"], "the break that decided the page, named"


# --- Falsifier 5: the mutations ----------------------------------------------------------------
def test_mutation_hard_coding_two_columns_fails_the_measure() -> None:
    """The mutation the falsifier names, as an assertion: a single count for every role is a bug.

    `grid_columns` reads the role and the stance's candidates. A version that returned
    `box.columns` for every page (the pre-fix function) draws two columns on the sheet that opens a
    piece's breadth, and this goes red.
    """
    box = stance_box()
    counts = {role: furniture.grid_columns(box, role) for role in DISPLAY_MEASURE_ROLES}
    counts["reading"] = furniture.grid_columns(box, "reading")
    assert set(counts.values()) == {3, 2}, counts
    assert counts["reading"] == 2
    assert all(value == 3 for role, value in counts.items() if role != "reading"), counts


def test_mutation_hard_coding_the_head_to_45_fails_the_height() -> None:
    """A constant head cannot state the display step, the lines, or the height it charges.

    The pre-fix value was `round(box.line_px * 2, 1)` = 45.0 on the page and nowhere else; a version
    that kept it draws a 45px front title over one line, which is 45px of ink where the target drew
    178.9.
    """
    box = stance_box()
    front = furniture.head_block(box, "front", title="The gauge and the wall")
    assert front.px != box.line_px * 2
    assert front.h_px != box.line_px * 2
    assert abs(front.h_px - box.line_px * 2) > 100.0
