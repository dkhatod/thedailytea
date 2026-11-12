"""The body's column grid: which count a stance's list earns, and what the refusal says.

`[measure] columns_body` was read by nothing, so every page was one column drawing at a 465px
measure inside a 657.6px box: 193px of every page empty by construction (TASK-DK0298). This module
is the box's half of the fix — the count, the column width and the characters that earn it — and it
is a *statement*, not a placement: the paginator fills the columns in Phase B.

The four numbers that matter, at A4's 657.64px content and a 15px body (7.5px per character):

| columns | column width | characters | rule for that count |
|---|---|---|---|
| 1 | 439.89 (the measure, capped) | 62.0 | 52-62 |
| 2 | 316.82 | 44.7 | 30-45 -> legal |
| 3 | 203.21 | 28.6 | 30-45 -> refused, by name |
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent.plan import surface_plan
from app.composition.stance.measure import (
    GUTTER_PX,
    Measure,
    derive_body_grid,
    measure_errors,
)
from app.composition.stance.stance_file import STANCE_DIR, load_stance
from app.composition.stance.typography import ScaleError

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")
FIELD_NOTES = load_stance(STANCE_DIR / "field-notes.toml")
A4_CONTENT_W = 657.64
BODY_PX = 15.0


def grid(measure: Measure, *, gutter: float = GUTTER_PX, counts: tuple[int, ...] | None = None):
    """The grid for one measure at A4's content width, with the defaults this repo ships."""
    return derive_body_grid(
        measure, content_w=A4_CONTENT_W, body_px=BODY_PX, gutter=gutter, counts=counts
    )


# --- 1. `columns_body = [2, 3, 4]` on A4 yields 2, and says why ---------------------------


def test_a_stance_asking_for_two_to_four_columns_gets_two_on_a4() -> None:
    picked = grid(BROADSIDE.measure)
    assert picked.columns == 2
    assert picked.column_w == 316.82
    assert picked.gutter == 24.0
    assert picked.characters == 44.7
    assert picked.rule == (26, 45), "the stance's own band, not a second copy"
    # The evidence, in the stance-choice shape: every count the stance offered, and its score.
    assert [row["columns"] for row in picked.tried] == [2]
    assert picked.tried[0]["legal"] is True


def test_the_widest_legal_count_wins_and_the_rest_are_not_tried() -> None:
    """The stance's order is the preference: a legal 2 stops the search, it does not scan on."""
    tried = grid(replace(BROADSIDE.measure, columns=(2, 3, 4))).tried
    assert len(tried) == 1, "a count that is legal ends the list; later counts are not evidence"


# --- 2. Three columns clears the stance's floor, and states the number it clears ----------------
def test_three_columns_clears_the_stance_floor_with_its_own_number() -> None:
    """3 x 203.2px is 28.6 characters, and broadside states 26-45, so three columns prints.

    It used to be refused: the shipped band was 30-45, and no A4 page clears 30 in three columns at
    any gutter (657.64/3 = 219.2px = 29.2 characters with **no** gutter at all). `signal` carried
    that arithmetic and the number 26; the direction asks for the newspaper's three columns on the
    pages that open a piece's breadth, so `broadside` carries it too
    (`harness-local/questions.md` Q8).
    """
    picked = grid(replace(BROADSIDE.measure, columns=(3,)))
    assert picked.columns == 3
    assert picked.column_w == 203.21
    assert picked.characters == 28.6
    assert picked.rule == (26, 45)


def test_three_columns_is_still_refused_by_a_band_that_does_not_reach_it() -> None:
    """The refusal is the band's, not the count's: state 30-45 and three columns is refused."""
    with pytest.raises(ScaleError) as refused:
        grid(replace(BROADSIDE.measure, columns=(3,), characters_multi=(30, 45)))
    reason = refused.value.reason
    assert reason["kind"] == "columns"
    assert reason["code"] == "below_floor"
    params = reason["params"]
    assert isinstance(params, dict)
    assert params["columns"] == 3
    assert params["characters"] == 28.6
    assert params["floor"] == 30
    assert params["column_w"] == 203.21
    # The whole table travels with the refusal: a reader can see which counts would have worked.
    assert [row["columns"] for row in params["tried"]] == [3]


def test_four_columns_is_refused_too_and_with_a_smaller_number() -> None:
    with pytest.raises(ScaleError) as refused:
        grid(replace(BROADSIDE.measure, columns=(4,)))
    params = refused.value.reason["params"]
    assert isinstance(params, dict)
    assert (params["columns"], params["characters"]) == (4, 20.6)


# --- 3. A one-column body is still the 52-62 measure, capped -------------------------------


def test_a_one_column_body_is_the_reading_measure_not_the_whole_box() -> None:
    picked = grid(replace(BROADSIDE.measure, columns=(1,)))
    # 657.64px at 15px is 87.7 characters: the single-column rule caps the line at 62, at 465px.
    assert picked.columns == 1
    assert picked.column_w == 439.89
    assert picked.characters == 62.0
    assert picked.rule == (52, 62)
    assert picked.gutter == 0.0, "one column has no gutter to sit in"


def test_the_single_column_range_is_still_the_one_validated() -> None:
    """Falsifier 3: a body of one column is judged by 52-62, and a bad range is still refused."""
    assert measure_errors(BROADSIDE.measure) == ()
    too_wide = replace(BROADSIDE.measure, characters=(52, 140))
    assert any(error.params.get("field") == "characters" for error in measure_errors(too_wide))


# --- 5. Field Notes' `[1, 2]` yields one column on A4, and it is the stance's own order -----


def test_field_notes_takes_its_first_count_and_never_needs_two() -> None:
    """A notebook is one column: its list offers 1 first, and 1 is legal, so 2 is not tried.

    That is the list doing its job, not a fallback: the second entry exists for a page that cannot
    hold the measure. Its own sheet sets the body left at one column (directions-scale.html:87).
    """
    picked = grid(FIELD_NOTES.measure)
    assert picked.columns == 1
    assert picked.column_w == 439.89
    assert picked.characters == 62.0
    assert [row["columns"] for row in picked.tried] == [1]


# --- The plan carries the grid, and the surface can read it --------------------------------


def _item(blocks: list[dict]) -> dict:
    return {
        "id": "item-00",
        "title": "The clock that is wrong on purpose",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": "https://example.invalid/clock",
        "body": blocks,
        "image": None,
    }


def _material(blocks: list[dict]) -> dict:
    # The material's own shape, as `test_composition_pagination` builds it: a contract needs a
    # real corpus envelope, not a bare item.
    return {
        "schema": 1,
        "name": "columns",
        "blurb": "",
        "sections": [],
        "items": [_item(blocks)],
    }


def _long_body(n: int = 14) -> list[dict]:
    return [
        {
            "kind": "paragraph",
            "text": (
                f"Paragraph {index}: the town keeps two clocks and only one of them is right, "
                f"and the harbour clock has lost minutes nobody has agreed on since."
            ),
        }
        for index in range(n)
    ]


def _planned(shape: str = "a4", stance: str | None = None):
    """A planned edition, and the shape it was planned for.

    `stance` forces a voice; without it the material chooses (`voice.plan_shapes`), and a
    one-subject day is a notebook — which is itself worth asking, since its list starts at one.
    """
    from app.composition.intent import build_intent, voice

    corpus = _material(_long_body())
    schedule = voice.plan_shapes(corpus, (shape,), **({} if stance is None else {"stance": stance}))
    return build_intent(corpus, shape=shape, sequence=schedule[shape]), shape


def test_the_plan_states_the_reading_grid_and_each_page_states_its_own() -> None:
    """Phase B: the count the stance earns is the count the paper is set in.

    The gate is gone. `body_grid` is the reading page's grid — the edition's answer — and every
    page states its own, because a turn and a close read wide (TASK-DK0298); a front reads in the
    paper's grid (TASK-DK0355).
    """
    contract, shape = _planned(stance="broadside")
    plan = surface_plan(contract, shape=shape)
    grid_row = plan["body_grid"]
    assert set(grid_row) >= {"columns", "column_w", "gutter", "characters", "rule", "tried"}
    assert grid_row["columns"] == 2, "the stance's count is the count the paper is set in"
    assert grid_row["column_w"] == 316.82
    assert grid_row["gutter"] == 24.0
    assert grid_row["characters"] == 44.7
    assert "would_be" not in grid_row and "pending" not in grid_row, "the gate is retired"

    # Every content page answers for itself, and the front reads in the paper's own grid.
    pages = [row for row in plan["pages"] if row.get("grid")]
    assert pages, "every page states its grid"
    assert pages[0]["role"] == "front"
    # **Re-recorded at `TASK-DK0355`**: the front was `1` column of the stance's 439.89px measure,
    # which left 217.7px of the A4 sheet unused and its 104px display head five lines tall. The
    # owner's ruling is that the front fills the sheet, so it states the edition's own grid.
    assert pages[0]["grid"]["columns"] == 2, "the front is set in the paper's grid"
    assert pages[0]["grid"]["column_w"] == 316.82, "a column, not the page's whole measure"
    assert pages[0]["grid"]["measure_w"] == 657.64, "and its two columns span the box"
    reading = [row for row in pages if row["role"] == "reading"]
    assert any(row["grid"]["columns"] == 2 for row in reading), "the inside takes two columns"


def test_a_grid_that_is_one_column_needs_no_gate() -> None:
    """Field Notes earns one column, so nothing is pending and there is no `would_be`."""
    contract, shape = _planned(stance="field-notes")
    grid_row = surface_plan(contract, shape=shape)["body_grid"]
    assert grid_row["columns"] == 1
    assert "would_be" not in grid_row and "pending" not in grid_row


def test_a_plan_with_no_sequence_states_no_grid() -> None:
    """Cutting no pages means choosing no columns: the key is absent, not a guess."""
    from app.composition.intent import build_intent

    contract = build_intent(_material(_long_body()), shape="a4")
    assert contract.sequence is None
    assert "body_grid" not in surface_plan(contract)


def test_the_phone_is_one_column_by_definition() -> None:
    """Broadside's list has no 1 in it, and a phone still draws one column: the format decides."""
    contract, shape = _planned("phone", stance="broadside")
    grid_row = surface_plan(contract, shape=shape)["body_grid"]
    assert grid_row["columns"] == 1
    # 358px at 15px is 47.7 characters: a phone column is narrow because the device is, and the
    # format offered one count, so there was no floor to clear.
    # 358px at 15px is 47.7 characters: a phone column is narrow because the device is, and the
    # format offered one count, so there was no floor to clear.
    assert grid_row["column_w"] == 358.0


def test_the_shipped_stance_files_are_still_one_home_for_the_rule() -> None:
    """A stance's multi-column band is the paper's, or states its own and why (TASK-DK0344).

    Two stances state 26-45, and they are named here rather than read loosely: three columns of
    A4's 657.6px box are 203.2px, which is 28.6 characters at the drawn 15px body, and 30 would need
    3x225 + 2x24 = 723px. `signal` states it because three columns are its grid; `broadside` states
    it because the direction asks for the newspaper's three columns on the pages that open a
    piece's breadth, and no A4 page clears 30 in three at any gutter (`questions.md` Q8).
    """
    stated = {"signal": (26, 45), "broadside": (26, 45)}
    for path in sorted(Path(STANCE_DIR).glob("*.toml")):
        band = load_stance(path).measure.characters_multi
        assert band == stated.get(path.stem, (30, 45)), path.stem
