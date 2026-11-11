"""One body type: the page box states the size and leading the page draws (TASK-DK0326).

The defect: the plan's page box stated an 18px body at 1.5 (a 27px line) and counted 37.2
characters in a 316.82px column, while every drawn paragraph was 15px at 1.5 (a 22.5px line)
holding 44.7. Because the two numbers the estimate multiplies both inherited it, every block was
charged `18/15 = 1.2` times its lines twice over: a 655-character paragraph cost 19 lines and
513px where the page drew 15 lines and 337.5px, 1.52x.

The falsifiers, and each is a test below:

1. **The box equals the drawing, per shape.** `font_px` is 15 and `line_px` is 22.5 on A4 and on
   the phone, and every stance on disk — the source of the surface's `--dt-body-px` and
   `--dt-body-line` tokens — states the same pair. A box that disagrees with a stance is refused by
   `audit`, and `test_the_old_pair_is_refused` shows that audit goes red on the 18/27 box this
   file exists because of. That is the falsifier's own test: the test can fail.
2. **The characters follow from it, once.** A column's characters (`furniture.page_grid`), the
   block estimator's (`pagination.drawn_chars`) and the box's own measure (`chars_per_line`) are
   one formula (`stance.measure.chars_in`), called by `furniture.page_grid` and inherited by
   `pagination.drawn_chars`. 44.7 in a drawn A4 column, not 37.2 anywhere.
3. **The plan states it.** A real edition's `geometry` says 15 / 1.5 / 22.5 on both shapes, and
   every page's grid counts its characters at that size.

The measured witness is the DOM probe this repo's round writes
(`harness-local/slice/out/*/dom-*.json`): every drawn paragraph's height is a whole number of 22.5px
lines, and 43 full paragraphs measure 42.0-43.8 characters a 316.82px line. Those files are local
evidence, not a gate input; the numbers live here as constants with their dates so the test can
fail.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.geometry import A4, PHONE, PageBox, box
from app.composition.intent.pagination import drawn_chars, estimate_height
from app.composition.intent.voice import plan_shapes
from app.composition.stance.measure import CHARS_PER_EM, chars_in
from app.composition.stance.stance_file import STANCE_DIR, load_stance

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"

#: The body the surface draws, measured on the rendered page on 2026-11-11: 15px of type in a
#: 22.5px line box on every drawn paragraph, both formats. The stance tokens are the source
#: (`scripts/slice/surface/stance.css`, generated from the TOML), and the north star's reading
#: floor is this pair: "15px body at 1.5".
DRAWN_FONT_PX = 15.0
DRAWN_LINE_PX = 22.5
#: The paragraph's own margin: `.body p { margin: 0 0 .78em }` at the drawn 15px, read as 11.7 on
#: all 60 drawn A4 paragraphs and all 43 phone ones.
DRAWN_PARA_GAP = 11.7

#: A drawn A4 reading column: 316.82px at 7.5px a character.
DRAWN_COLUMN_CHARS = 44.7
#: The A4 content box's whole measure at the drawn size. Not a measure a stance draws: it is what
#: a box with no stance states.
A4_BOX_CHARS = 87


def stances():
    """Every stance on disk: the closed set the surface may be set in."""
    return tuple(load_stance(path) for path in sorted(STANCE_DIR.glob("*.toml")))


def audit(page: PageBox) -> list[str]:
    """Everything this box states that the page does not draw. Empty is the pass.

    The comparison is against the two sources a reader's page has: the stance tokens the surface
    reads (a size and a leading), and the drawn line box measured on the DOM. A box is right when
    it agrees with both, and one of the three is the box itself.
    """
    wrong: list[str] = []
    if page.font_px != DRAWN_FONT_PX:
        wrong.append(
            f"{page.format}: states {page.font_px}px body, the page draws {DRAWN_FONT_PX}px"
        )
    if page.line_px != DRAWN_LINE_PX:
        wrong.append(
            f"{page.format}: states a {page.line_px}px line, the page draws {DRAWN_LINE_PX}px"
        )
    for stance in stances():
        step = stance.scale["body"]
        if (step.px, step.line_px) != (page.font_px, page.line_px):
            wrong.append(
                f"{page.format}: stance {stance.name} draws {step.px}px in a {step.line_px}px "
                f"line, the box states {page.font_px}px in {page.line_px}px"
            )
    column = furniture.page_grid(page, furniture.READING, 2)
    if round(drawn_chars(page), 1) != round(column.characters, 1):
        wrong.append(
            f"{page.format}: estimates {drawn_chars(page):.1f} characters a column against the "
            f"grid's {column.characters:.1f}"
        )
    if round(chars_in(column.column_w, page.font_px), 1) != round(column.characters, 1):
        wrong.append(f"{page.format}: {column.column_w:.2f}px is counted two ways")
    return wrong


# --- 1. The box, every stance, both shapes -------------------------------------------------


@pytest.mark.parametrize("format_name", ["a4", "phone"])
def test_the_box_states_the_body_the_page_draws(format_name: str) -> None:
    page = box(format_name)
    assert page.font_px == DRAWN_FONT_PX, page.font_px
    assert page.line_h == 1.5, "the leading the tokens state; line_px is its product"
    assert page.line_px == DRAWN_LINE_PX, page.line_px
    assert audit(page) == [], audit(page)


def test_a_stance_cannot_move_the_body_the_box_states() -> None:
    """No stance exception: a stance's character comes from measure, voice and device.

    The owner's ruling. A stance that stated another body size would be drawn at that size by the
    stylesheet while the box counted the drawn 15px, so this fails by name instead of printing a
    paper neither number describes. `grid_of` records the stance's step on the box; the box keeps
    its own answer.
    """
    from types import SimpleNamespace

    from app.composition.intent.placement import grid_of

    for stance in stances():
        for shape in ("a4", "phone"):
            planned = grid_of(box(shape), SimpleNamespace(voice=stance))
            assert (planned.font_px, planned.line_px) == (DRAWN_FONT_PX, DRAWN_LINE_PX), (
                f"{stance.name} on {shape}: {planned.font_px}px / {planned.line_px}px"
            )
            assert (planned.body_px, planned.para_gap) == (DRAWN_FONT_PX, DRAWN_PARA_GAP)


# --- 2. The characters follow from the type, once ------------------------------------------


def test_the_column_characters_have_one_author() -> None:
    """44.7 characters in a drawn 316.82px A4 column, from the box's own count.

    `drawn_chars` used to divide the width again at the box's 18px and report 37.2, which is the
    number the defect was: one line was counted as 37.2 characters while the page wrapped 44.7.
    The two-column box is the one a stance's reading page is set in (`placement.grid_of`); a box
    with no stance reads wide, at the content box's whole measure.
    """
    dense = replace(A4, columns=2, gutter=24.0, measure_w=439.89)
    reading = furniture.page_grid(dense, furniture.READING, 2)
    assert round(reading.column_w, 2) == 316.82
    assert round(reading.characters, 1) == DRAWN_COLUMN_CHARS
    assert round(drawn_chars(dense), 1) == DRAWN_COLUMN_CHARS
    assert A4.chars_per_line == A4_BOX_CHARS, "the box's whole measure, at the same size"
    assert drawn_chars(A4) == chars_in(A4.text_w, A4.font_px), (
        "a box with no stance reads at its whole measure, which is what such a page draws"
    )
    assert round(drawn_chars(PHONE), 1) == 50.5
    phone = furniture.page_grid(PHONE, furniture.READING, 2)
    assert phone.columns == 1, "a phone is one column by definition"
    assert round(phone.characters, 1) == round(PHONE.text_w / (DRAWN_FONT_PX * CHARS_PER_EM), 1)


def test_a_full_paragraph_is_charged_the_lines_the_page_draws() -> None:
    """655 characters: 16 lines of 22.5px and a gap, against the 15 lines the page drew.

    The plan used to charge 19 lines of 27px (513px) for this block; the page drew 15 lines and
    337.5px. Both halves of that ratio are now the drawn ones, and the block costs 349.2px:
    fifteen lines, not sixteen, once the half-em guess became the measured 0.473
    (`stance.measure.CHARS_PER_EM`).
    """
    dense = replace(A4, columns=2, gutter=24.0, measure_w=439.89)
    text = "x" * 655
    planned = estimate_height("paragraph", text, dense)
    drawn = 15 * DRAWN_LINE_PX
    assert planned == math.ceil(655 / drawn_chars(dense)) * DRAWN_LINE_PX + DRAWN_PARA_GAP
    assert planned == 15 * DRAWN_LINE_PX + DRAWN_PARA_GAP == 349.2
    assert abs(planned - drawn) <= DRAWN_LINE_PX + DRAWN_PARA_GAP, (
        f"planned {planned:.1f}px against a drawn {drawn:.1f}px: more than one line apart"
    )


# --- 3. A real plan states it --------------------------------------------------------------


@pytest.mark.parametrize("shape", ["a4", "phone"])
def test_the_plan_states_the_body_it_was_measured_at(shape: str) -> None:
    path = FREEZE / "sparse" / "material.json"
    if not path.exists():
        pytest.skip("harness-local/freeze/sparse is absent: no corpus in this checkout")
    material = json.loads(path.read_text())
    sequence = plan_shapes(material, (shape,))[shape]
    plan = surface_plan(build_intent(material, shape=shape, sequence=sequence), shape=shape)
    geometry = plan["geometry"]
    assert geometry["font_px"] == DRAWN_FONT_PX, geometry["font_px"]
    assert geometry["line_h"] == 1.5, geometry["line_h"]
    assert geometry["line_px"] == DRAWN_LINE_PX, geometry["line_px"]
    for page in plan["pages"]:
        grid = page.get("grid")
        if grid is None:
            continue
        assert grid["characters"] == pytest.approx(
            grid["column_w"] / (DRAWN_FONT_PX * CHARS_PER_EM), abs=0.1
        ), f"page {page['number']}: {grid}"


# --- The falsifier's own test: the old pair goes red ----------------------------------------


def test_the_old_pair_is_refused() -> None:
    """Hard-code 18/27 and the audit above fails, naming the size and the leading.

    This is the check on the check: without it, a test that nobody has seen fail is a claim about
    arithmetic rather than evidence that the arithmetic is observed.
    """
    stale = replace(A4, columns=2, gutter=24.0, measure_w=439.89, font_px=18, line_h=1.5)
    assert stale.line_px == 27.0, "the pair this file exists because of"
    wrong = audit(stale)
    assert wrong, "an 18px box passed the audit: the audit is not looking"
    assert any("18" in row for row in wrong), wrong
    assert any("27" in row for row in wrong), wrong
    # And the number that followed it: 37.2 characters in the A4 column.
    assert round(chars_in(316.82, stale.font_px), 1) == 37.2
    assert round(drawn_chars(stale), 1) == 37.2, "one count, so the estimator inherits it"
