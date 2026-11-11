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

import itertools
import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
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


def test_a_front_page_is_never_two_columns() -> None:
    """Falsifier 1. The invitation reads wide: a two-column front is a wall.

    A `briefs` page one is not a front — it is a list, and a list in two columns is right — so
    the falsifier is asked of the role, not of the page number.
    """
    checked = 0
    for snapshot, plan in plans("a4"):
        for page in plan["pages"]:
            if page["role"] != "front":
                continue
            checked += 1
            assert page["grid"]["columns"] == 1, (
                f"{snapshot} page {page['number']}: the front is one column, "
                f"not {page['grid']['columns']}"
            )
    assert checked, "some edition opens on a front page, or this check tests nothing"


def test_no_three_consecutive_content_pages_carry_the_same_grid() -> None:
    """Falsifier 2. Two columns, then a wide page: the inside changes gear."""
    runs: list[str] = []
    for snapshot, plan in plans("a4"):
        pages = content(plan["pages"])
        if len(pages) < 3:
            continue
        longest = 1
        run = 1
        for before, after in itertools.pairwise(pages):
            run = run + 1 if shape_of(before) == shape_of(after) else 1
            longest = max(longest, run)
        runs.append(f"{snapshot}={longest}")
        assert longest < 3, f"{snapshot}: {longest} pages in a row share one grid ({runs})"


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
            f"{snapshot}: no spanning device and {spent} of {budget} gestures spent "
            f"({reported})"
        )


def test_the_grid_table_is_the_roles_and_the_box() -> None:
    """The recorded table: a reading page takes the stance's count, a front and a close one.

    A4's grid as the stance earns it: two columns of 316.82px, 42.2 characters each. The measure
    inside a one-column page is the stance's 465px, which is 62.0 characters - the single-column
    rule, not the multi-column one, and the plan states which rule it obeys.
    """
    dense = replace(A4, columns=2, gutter=24.0, measure_w=465.0, body_px=15.0)
    reading = furniture.page_grid(dense, "reading", 2)
    assert (reading.columns, reading.span) == (2, 12)
    assert furniture.GRID_SPAN == 12, "the sheet's grid is twelve units, which every region spans"
    assert round(reading.column_w, 2) == 316.82
    assert (reading.gutter, round(reading.characters, 1)) == (24.0, 42.2)
    front = furniture.page_grid(dense, "front", 1)
    assert (front.columns, front.measure_w, round(front.characters, 1)) == (1, 465.0, 62.0)
    close = furniture.page_grid(dense, "close", 9)
    assert close.columns == 1, "a close page is a note, not a column of text"
    phone = furniture.page_grid(PHONE, "reading", 2)
    assert phone.columns == 1, "a phone is one column by definition"


def test_a_reading_page_takes_the_wide_measure_one_page_in_three() -> None:
    """The rhythm, as arithmetic: two columns, then a wide page, so no run is longer than two."""
    dense = replace(A4, columns=2, gutter=24.0, measure_w=465.0, body_px=15.0)
    counts = [furniture.grid_columns(dense, "reading", number) for number in range(2, 14)]
    assert counts == [2, 1, 2, 2, 1, 2, 2, 1, 2, 2, 1, 2], counts
    assert furniture.TURN_EVERY == 3, "the period is one number, and the plan states each answer"
