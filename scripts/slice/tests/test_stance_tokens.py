"""The surface draws from a stance, and these tests are what makes that a fact.

    PYTHONPATH=backend uv run pytest scripts/slice/tests -q

Five falsifiers, each one a way the claim "the surface renders from a stance" can be false:

1. **every `[type]` token is emitted as itself.** The stance TOML is read here directly and
   compared to the generated sheet, so a number that drifts fails on the token, not on a pixel.
2. **body leading is the grid's.** The line box is `round(px*target/baseline)*baseline`, derived
   by `typography.derive_leading`; a hand-written 1.5 in the sheet fails.
3. **justify is a rule, not a taste.** `scripts/slice/tests/stance.test.mjs` proves the surface's
   answer on both sides of the floor; here the floor itself is checked against the TOML.
4. **a missing token fails loudly.** A stance without a step is refused by name, and the sheet
   cannot be generated at all — no browser default is left to fill the hole.
5. **two stances are two papers.** The token blocks are compared for both real stances, and a
   synthetic stance (body 17px) proves the block is a function of the file, not a constant.

Plus the drift gate: the committed sheet equals what the reader renders now.
"""

from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts" / "slice"))

import stance_tokens  # noqa: E402

from app.composition.stance.stance_file import (  # noqa: E402
    STANCE_DIR,
    load_stance,
    parse_stance,
)
from app.composition.stance.stances import StanceError  # noqa: E402
from app.composition.stance.typography import (  # noqa: E402
    BASELINE_PX,
    STEP_NAMES,
    TARGET_LEADING,
    Scale,
    ScaleError,
)

BROADSIDE = STANCE_DIR / "broadside.toml"
FIELD_NOTES = STANCE_DIR / "field-notes.toml"
SURFACE = ROOT / "scripts" / "slice" / "surface"
_TOKEN_RE = re.compile(r"^\s*(--dt-[a-z0-9-]+):\s*(.+?);\s*$")


def sheet_tokens(text: str, stance: str) -> dict[str, str]:
    """The custom properties one stance's block in the sheet declares."""
    opening = f':root[data-stance="{stance}"] {{'
    start = text.index(opening) + len(opening)
    body = text[start : text.index("}", start)]
    found = {}
    for line in body.splitlines():
        match = _TOKEN_RE.match(line)
        if match:
            found[match.group(1)] = match.group(2)
    return found


def px(token: str) -> float:
    return float(token.rstrip("px"))


def toml_type(path: Path) -> dict[str, float]:
    return tomllib.loads(path.read_text(encoding="utf-8"))["type"]


# --- 1. every [type] token appears as a custom property, at the TOML's value ---------------


@pytest.mark.parametrize("path", [BROADSIDE, FIELD_NOTES], ids=lambda p: p.stem)
def test_every_type_token_is_emitted_at_the_toml_value(path: Path) -> None:
    """The sheet the browser loads, not one rendered here: a hand-edited token is a drift too."""
    stance = load_stance(path)
    emitted = sheet_tokens((SURFACE / "stance.css").read_text(encoding="utf-8"), stance.name)
    declared = {key: value for key, value in toml_type(path).items() if key.endswith("_px")}
    assert sorted(declared) == sorted(f"{name}_px" for name in STEP_NAMES)
    for step in STEP_NAMES:
        assert px(emitted[f"--dt-{step}-px"]) == declared[f"{step}_px"], step


# --- 2. body leading is the grid-snapped target, not a hand-written number -----------------


def test_body_leading_is_the_grid_snapped_target() -> None:
    stance = load_stance(BROADSIDE)
    emitted = sheet_tokens(stance_tokens.render_css([stance]), stance.name)
    body_px = px(emitted["--dt-body-px"])
    rows = round(body_px * TARGET_LEADING["body"] / BASELINE_PX)
    assert emitted["--dt-body-line"] == f"{rows * BASELINE_PX:g}px"
    # The same leading as a ratio, for the lines that scale with their element: an inherited pixel
    # line box would hand the 10.5px folio the body's 22.5px.
    assert float(emitted["--dt-body-leading"]) == pytest.approx(rows * BASELINE_PX / body_px)
    assert "line-height: var(--dt-body-leading)" in (SURFACE / "slice.css").read_text()
    # Every step's line box is a whole number of baseline rows, not only the body's: a scale with
    # one snapped step is a scale that drifts above it.
    for step in STEP_NAMES:
        line = px(emitted[f"--dt-{step}-line"])
        assert line / BASELINE_PX == round(line / BASELINE_PX), step
    # And the snapping is real: the grid, not the target, decides. `deck` asks for 18x1.34 =
    # 24.12px and gets 25px, so a leading copied from the target cannot pass this.
    assert px(emitted["--dt-deck-line"]) == 25.0
    deck_target = px(emitted["--dt-deck-px"]) * TARGET_LEADING["deck"]
    assert px(emitted["--dt-deck-line"]) != round(deck_target, 3)


def test_no_type_size_is_written_into_the_stylesheet() -> None:
    """The defect this task removes: a number in the CSS that also lives in the stance."""
    css = (SURFACE / "slice.css").read_text(encoding="utf-8")
    assert "font-size: clamp(" not in css, "a clamp is a type decision the stance did not make"
    for number, line in enumerate(css.splitlines(), 1):
        if "font-size:" not in line:
            continue
        # A step of the scale, or a ratio of it (`3.3em` of the body is the drop cap).
        assert "var(--dt-" in line or re.search(r"font-size:\s*[\d.]+em", line), (
            f"slice.css:{number} sets a size of its own: {line.strip()}"
        )
    # The same for leading: a line box is a step's (`--dt-<step>-line`), the body's ratio, or a
    # ratio of the element's own size. `line-height: 1.5` in this file would be a second grid.
    for number, line in enumerate(css.splitlines(), 1):
        if "line-height:" not in line:
            continue
        assert "var(--dt-" in line or re.search(r"line-height:\s*[\d.]+;", line), (
            f"slice.css:{number} sets a leading of its own: {line.strip()}"
        )


# --- 3. the justify floor is the stance's, and the surface reads it ------------------------


def test_justify_floor_is_the_stance_measure() -> None:
    stance = load_stance(BROADSIDE)
    floor_in = tomllib.loads(BROADSIDE.read_text(encoding="utf-8"))["measure"][
        "justify_floor_in"
    ]
    emitted = sheet_tokens(stance_tokens.render_css([stance]), stance.name)
    assert px(emitted["--dt-justify-floor"]) == pytest.approx(floor_in * 96)
    assert "--dt-justify-floor" in (SURFACE / "slice.js").read_text(encoding="utf-8")


# --- 4. a token missing from a stance fails loudly ----------------------------------------


def test_a_stance_missing_a_step_is_refused_by_name() -> None:
    text = BROADSIDE.read_text(encoding="utf-8").replace("body_px = 15.0\n", "")
    with pytest.raises(StanceError) as refused:
        parse_stance(text, source="broadside.toml")
    reason = refused.value.reason
    params = reason["params"]
    assert isinstance(params, dict)
    assert reason["code"] == "missing_key"
    assert params["key"] == "type.body_px"


def test_the_reader_refuses_a_scale_with_a_hole() -> None:
    """The stance file is not the only road to a scale: the reader checks the scale it is given."""
    stance = load_stance(BROADSIDE)
    holed = replace(
        stance,
        scale=Scale(
            steps=tuple(step for step in stance.scale.steps if step.name != "deck"),
            baseline_px=stance.scale.baseline_px,
        ),
    )
    with pytest.raises(ScaleError) as refused:
        stance_tokens.tokens(holed)
    reason = refused.value.reason
    params = reason["params"]
    assert isinstance(params, dict)
    assert reason["code"] == "missing_step"
    assert params["step"] == "deck"


def test_the_sheet_carries_the_roster_it_promises() -> None:
    """The surface reads this roster and refuses to draw when one of the names is empty."""
    stance = load_stance(BROADSIDE)
    emitted = sheet_tokens(stance_tokens.render_css([stance]), stance.name)
    roster = emitted["--dt-token-names"].split()
    assert roster, "an empty roster is a sheet that can lose a token in silence"
    assert set(roster) <= set(emitted)
    assert "--dt-body-px" in roster and "--dt-justify-floor" in roster


# --- 5. two stances on one plan are two token blocks --------------------------------------


def test_two_stances_emit_two_blocks() -> None:
    text = stance_tokens.render_css([load_stance(BROADSIDE), load_stance(FIELD_NOTES)])
    assert sheet_tokens(text, "broadside")["--dt-ink"] != sheet_tokens(text, "field-notes")[
        "--dt-ink"
    ]


def test_a_stance_that_changes_sizes_changes_the_block() -> None:
    """The block is a function of the file: the study's sizes are not baked into the reader."""
    louder = BROADSIDE.read_text(encoding="utf-8").replace("body_px = 15.0", "body_px = 17.0")
    stance = parse_stance(louder, source="broadside.toml")
    emitted = sheet_tokens(stance_tokens.render_css([stance]), stance.name)
    assert px(emitted["--dt-body-px"]) == 17.0
    # And the grid, not the file, decides the line box of the new size: 17 x 1.5 = 25.5 asks for
    # ten rows of 2.5px, so the line box is 25px.
    rows = round(17.0 * TARGET_LEADING["body"] / BASELINE_PX)
    assert emitted["--dt-body-line"] == f"{rows * BASELINE_PX:g}px"
    assert rows * BASELINE_PX != round(17.0 * TARGET_LEADING["body"], 3)


def test_two_stances_on_one_plan_compared() -> None:
    """The written comparison, restated to the data: same scale, different voice.

    The study harmonised the reading scale deliberately (directions-scale.html lines 111-112:
    "rebuilt at the reading scale: 15px body at 1.5, decks at 18px, captions at 10.5px, a
    ten-step scale"), so a test that demanded different sizes would be demanding the sheets
    contradict themselves. What a reader can actually point at is the ink, the paper, the head's
    **face** and the column's **alignment** — and this pins both halves: what must differ, and
    what must not, so a stance that starts moving its scale goes red instead of quietly diverging.
    """
    broadside = sheet_tokens(
        stance_tokens.render_css([load_stance(BROADSIDE)]), "broadside"
    )
    field_notes = sheet_tokens(
        stance_tokens.render_css([load_stance(FIELD_NOTES)]), "field-notes"
    )

    def scaled(block: dict[str, str]) -> dict[str, str]:
        """Only the step tokens: the size and line box of each of the ten."""
        step = re.compile(r"--dt-[a-z]+-(px|line)$")
        return {name: value for name, value in block.items() if step.match(name)}

    # Same paper, same reading comfort: the scale does not move with the voice.
    assert scaled(broadside) == scaled(field_notes)

    # The voice: a face and an alignment, which no size can carry.
    assert broadside["--dt-title-style"] == "normal"
    assert field_notes["--dt-title-style"] == "italic"
    assert broadside["--dt-justify"] == "above-floor"
    assert field_notes["--dt-justify"] == "never"

    # The voice is in the ink and the paper. These are the numbers a computed style can name.
    assert broadside["--dt-ink"] == "#12100d" and field_notes["--dt-ink"] == "#1d1a15"
    assert broadside["--dt-paper"] == "#f7f2e5" and field_notes["--dt-paper"] == "#f5f0e3"
    assert (broadside["--dt-ink"], broadside["--dt-paper"]) != (
        field_notes["--dt-ink"],
        field_notes["--dt-paper"],
    )


def test_the_statistic_is_the_sheets_number_not_the_studys() -> None:
    """Every sheet sets its statistic at 58px; `typography.STUDY_PX` says 68 and no sheet does.

    A stance value with no line behind it is the drift these files exist to stop, so the number is
    checked against the sheet, not against a memory of the study.
    """
    sheet = ROOT / "docs" / "studies" / "directions-scale.html"
    line = sheet.read_text(encoding="utf-8").splitlines()[29]
    assert "58px" in line, "the sheet's statistic rule moved; re-read it before trusting 58"
    for path in (BROADSIDE, FIELD_NOTES):
        stance = load_stance(path)
        assert stance.scale.size("feature") == 58.0, path.stem
        # And the grid still decides the line box: 58 x 0.96 = 55.68 asks for 22 rows.
        assert stance.scale.grid_rows("feature") == 22


def test_the_two_voices_differ_in_face_and_alignment_not_in_size() -> None:
    """The falsifier, stated as the reader meets it: font-style and text-align, not px."""
    broadside = load_stance(BROADSIDE)
    field_notes = load_stance(FIELD_NOTES)
    assert (broadside.title_italic, broadside.justify) == (False, True)
    assert (field_notes.title_italic, field_notes.justify) == (True, False)
    broadside_px = [step.px for step in broadside.scale.steps]
    assert broadside_px == [step.px for step in field_notes.scale.steps]


# --- The drift gate: the committed sheet is what the reader renders now --------------------


def test_the_committed_sheet_is_current() -> None:
    stances = [load_stance(path) for path in sorted(STANCE_DIR.glob("*.toml"))]
    committed = (SURFACE / "stance.css").read_text(encoding="utf-8")
    assert committed == stance_tokens.render_css(stances), (
        "surface/stance.css is stale: "
        "PYTHONPATH=backend uv run python scripts/slice/stance_tokens.py --write"
    )


def test_the_surface_reads_only_tokens_the_sheet_emits() -> None:
    """A `var(--dt-…)` the sheet never sets is a browser default wearing the stance's name."""
    emitted = set(sheet_tokens(stance_tokens.render_css([load_stance(BROADSIDE)]), "broadside"))
    for name in ("slice.css", "slice.js"):
        text = (SURFACE / name).read_text(encoding="utf-8")
        for reference in re.findall(r"var\((--dt-[a-z0-9-]+)", text):
            assert reference in emitted, f"{name} reads {reference}, which no stance emits"
    # The plan's geometry no longer sets type: the stance does.
    css = (SURFACE / "slice.css").read_text(encoding="utf-8")
    assert "--body-font" not in css and "--line-h" not in css


def test_the_column_grid_is_the_plans_and_not_the_stylesheets() -> None:
    """Falsifier 4's drift gate: the CSS reads the plan's fields and types no count of its own.

    `intent/plan.py` derives `{columns, column_w, gutter}` from the stance's `columns_body` and the
    box's content width; `slice.js` sets them as custom properties on <html>. A literal count or
    gutter in the stylesheet would be a paper the plan did not measure (TASK-DK0298 Phase A).
    """
    css = (SURFACE / "slice.css").read_text(encoding="utf-8")
    script = (SURFACE / "slice.js").read_text(encoding="utf-8")
    assert "column-count: var(--body-columns" in css
    assert "column-gap: var(--body-gutter" in css
    assert "applyPageGrid(section, page.grid, page.number)" in script, (
        "the surface must draw the page's own grid, not the edition's"
    )
    # The edition's grid may be *named*; it may not be read as a drawing instruction.
    assert "plan.body_grid" not in script, "the edition grid is context; a page draws its own"
    assert "pagesWithoutGrid" in script, "a page with no grid must be refused, not guessed"
    for number, line in enumerate(css.splitlines(), 1):
        if "column-count:" in line or "column-gap:" in line:
            assert "var(--body-" in line, f"slice.css:{number} sets a column count of its own"
    # The plan's A4 numbers have no home in the surface: not the width, not the gutter.
    assert "316.8" not in css and "316.8" not in script
    assert "24px" not in css.split(".body {")[1].split("}")[0]
