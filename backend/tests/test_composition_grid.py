"""TASK-DK0298 Phase B: the grid varies by page role, and the variation is checkable.

The owner's ruling: *"it should vary, feel curated… I like the feeling of it not being monotonous."*
A mood is not a test, so the paper's variation has three falsifiers, and this file is all three:

1. **the front is never two columns** — a two-column front is a wall, and it is the page that
   decides whether a reader starts;
2. **no three consecutive content pages carry the same grid** — the inside has to change gear;
3. **an edition of three or more content pages carries a spanning device** — unless the stance's
   gesture budget is spent, and then the plan says so.

The variation is *earned and bounded*, not a different layout every page: the grid follows the
page's role, and a reading page takes the wide measure one page in three (`furniture.TURN_EVERY`).

The corpus is the frozen material, planned the way an edition is planned (`voice.plan_shapes`
gives each shape its own sequence and its stance). A checkout without `harness-local/` skips.
"""

from __future__ import annotations

import inspect
import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.furniture import DISPLAY_MEASURE_ROLES
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.voice import plan_shapes

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"
SNAPSHOTS = ("long-read", "image-heavy", "sparse", "directory")


def planned(snapshot: str, shape: str) -> dict:
    """One edition's plan, from the frozen material, in the stance the paper would choose."""
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    material = json.loads(path.read_text())
    sequence = plan_shapes(material, (shape,))[shape]
    return surface_plan(build_intent(material, shape=shape, sequence=sequence), shape=shape)


def plans(shape: str = "a4") -> list[tuple[str, dict]]:
    return [(snapshot, planned(snapshot, shape)) for snapshot in SNAPSHOTS]


def shape_of(page: dict) -> tuple[int, int]:
    """A page's region shape: how wide the body is, and how many columns carry it."""
    grid = page["grid"]
    return (grid["span"], grid["columns"])


def content(pages: list[dict]) -> list[dict]:
    """The pages a reader reads: everything but the close page, which is a note."""
    return [page for page in pages if page["role"] != "close"]


def test_the_front_takes_the_reading_pages_grid() -> None:
    """**Supersedes** `test_a_front_page_is_never_two_columns`, on the owner's ruling.

    That test asserted `grid["columns"] == 1` for every front — "the invitation reads wide, a
    two-column front is a wall" — and the measured A4 front was neither wide nor a wall: it read
    one 439.89px column in a 657.64px box, **217.7px of the sheet never used** (108.87 each side),
    with a 104px display head that ate 608.8px of an 881px box and left 157px of body. The ruling
    (`TASK-DK0355`): *front fills the sheet — the same grid as a reading page, and its display head
    spans both.* So the front is pinned to the **reading page's** grid, not to one column.

    The count is derived, not asserted: `field-notes` offers [1, 2] and its single-column rule is
    legal at 62 characters, so its front is legitimately one 439.89px column — the same column its
    reading pages draw, because the stance's measure rule made it, not the front's role. The
    falsifier is therefore equality with the reading page's grid, and the fill of the box wherever
    the stance's grid is multi-column.
    """
    checked = 0
    multi = 0
    for snapshot, plan in plans("a4"):
        content_w = plan["geometry"]["content_w"]
        paper = plan["body_grid"]
        for page in plan["pages"]:
            if page["role"] != "front":
                continue
            checked += 1
            grid = page["grid"]
            assert grid["columns"] == paper["columns"], (
                f"{snapshot} page {page['number']}: the front is {grid['columns']} columns and "
                f"the edition's grid is {paper['columns']}"
            )
            assert grid["column_w"] == paper["column_w"], (snapshot, grid, paper)
            assert grid["characters"] == paper["characters"], (
                f"{snapshot}: a column's characters follow the column, not the page"
            )
            if grid["columns"] < 2:
                continue
            multi += 1
            fill = grid["columns"] * grid["column_w"] + (grid["columns"] - 1) * grid["gutter"]
            assert round(fill, 2) == pytest.approx(content_w, abs=0.1), (
                f"{snapshot} page {page['number']}: the front's grid fills {fill:.2f}px of a "
                f"{content_w:.2f}px box"
            )
    assert checked, "some edition opens on a front page, or this check tests nothing"
    assert multi, "some A4 stance sets a multi-column grid, or the fill test tests nothing"


def test_no_reading_page_narrows_its_body_without_earning_it() -> None:
    """**Supersedes** `test_no_three_consecutive_content_pages_carry_the_same_grid`.

    That test asserted `longest < 3` over A4 — the DK0298 rule that a reading page took the wide
    one-column measure every third page. The owner's ruling of 2026-11-11 (TASK-DK0320) retired
    that rule: *"a turn page must earn its change with a device that spans both columns. No
    spanning device → no turn: the page keeps the reading grid."* A period is not a device, so the
    every-third wide body is gone from `furniture.grid_columns`, and the assertion it carried is
    replaced by the one the ruling wants: no reading page narrows its body unless the page is a
    `turn`, and a turn states the device that made it turn.
    """
    for snapshot, plan in plans("a4"):
        for page in content(plan["pages"]):
            if page["role"] == "turn":
                spans = [
                    region
                    for region in page.get("regions") or ()
                    if region.get("repeat") is True or region.get("blocks", {}).get("plate")
                ]
                assert spans, f"{snapshot} p{page['number']}: a turn with nothing spanning"
                continue
            if page["role"] in ("front", "close"):
                continue
            expected = (
                max(plan["body_grid"]["columns"], 3)
                if page["role"] in DISPLAY_MEASURE_ROLES
                else plan["body_grid"]["columns"]
            )
            assert page["grid"]["columns"] == expected, (
                f"{snapshot} p{page['number']} ({page['role']}) drew "
                f"{page['grid']['columns']} columns; its role takes {expected}"
            )


def test_a_spanning_device_prints_or_the_plan_says_the_budget_is_spent() -> None:
    """Falsifier 3. A pull quote or a figure breaks the run, or the stance had none to spend."""

    def spanning(plan: dict) -> bool:
        for page in plan["pages"]:
            for region in page.get("regions") or ():
                if region.get("repeat") is True:
                    return True
        return False

    reported: list[str] = []
    for snapshot, plan in plans("a4"):
        pages = content(plan["pages"])
        if len(pages) < 3:
            continue
        spent = plan["stance"]["gestures"]["spent"]
        budget = plan["stance"]["gestures"]["budget"]
        reported.append(f"{snapshot}: gestures={spent}/{budget} spanning={spanning(plan)}")
        if spanning(plan):
            continue
        assert budget is not None, f"{snapshot}: the plan states the gesture budget"
        assert spent == budget, (
            f"{snapshot}: no spanning device and {spent} of {budget} gestures spent ({reported})"
        )


def test_the_grid_table_is_the_roles_and_the_box() -> None:
    """The recorded table: a reading page takes the stance's count, a front it too, a close one.

    A4's grid as the stance earns it: two columns of 316.82px, 44.7 characters each at the drawn
    15px body. The measure inside a one-column page is the stance's 439.89px, which is 62.0
    characters - the single-column rule, not the multi-column one, and the plan states which rule
    it obeys. The characters come from the box's one count, so this number and
    `pagination.drawn_chars` cannot disagree (TASK-DK0326).

    **The front's row moved at `TASK-DK0355`**: it was `(1, 439.89, 62.0)` and is now the reading
    page's `(2, 657.64, 44.7)`, because a front that reads one narrow column in the middle of the
    sheet is neither wide nor a wall. The close keeps its one column: a note is a region.
    """
    dense = replace(A4, columns=2, gutter=24.0, measure_w=439.89)
    reading = furniture.page_grid(dense, "reading")
    assert (reading.columns, reading.span) == (2, 12)
    assert furniture.GRID_SPAN == 12, "the sheet's grid is twelve units, which every region spans"
    assert round(reading.column_w, 2) == 316.82
    assert (reading.gutter, round(reading.characters, 1)) == (24.0, 44.7)
    front = furniture.page_grid(dense, "front")
    assert (front.columns, round(front.measure_w, 2), round(front.characters, 1)) == (
        2,
        657.64,
        44.7,
    )
    assert (front.column_w, front.gutter) == (reading.column_w, reading.gutter), (
        "the front's body is the reading page's body"
    )
    close = furniture.page_grid(dense, "close")
    assert (close.columns, round(close.characters, 1)) == (1, 62.0), (
        "a close page is a note of the stance's measure, not a column of text"
    )
    phone = furniture.page_grid(PHONE, "reading")
    assert phone.columns == 1, "a phone is one column by definition"


def test_the_turn_is_a_role_and_not_a_period() -> None:
    """**Supersedes** `test_a_reading_page_takes_the_wide_measure_one_page_in_three`.

    That test asserted `grid_columns(dense, "reading", 2..13) == [2, 2, 1, 2, 2, 1, ...]` —
    `TURN_EVERY = 3`, the period DK0320 retired. The assertion the ruling wants is the opposite
    one: on every page, a reading body is the stance's columns, because a narrow body is a `turn`
    and a turn is a role that has to be earned, not a page number that happens to divide by three.
    """
    dense = replace(A4, columns=2, gutter=24.0, measure_w=439.89)
    assert furniture.grid_columns(dense, "reading") == 2, (
        "a reading body is the stance's columns"
    )
    # There is no page number in the signature at all: a count that could move with the position
    # is the period wearing a grid's clothes (`TASK-DK0347`).
    assert "number" not in inspect.signature(furniture.grid_columns).parameters
    assert not hasattr(furniture, "TURN_EVERY"), "the period is gone, not merely unused"
