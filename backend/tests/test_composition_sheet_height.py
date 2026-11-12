"""What a sheet that prints rows says it spends (TASK-DK0357).

A page with regions states its height in `used_px`: the sum of its blocks. The index and the close
print no region — they set a listing, a counts line and the links to what the edition held — and
they stated `used_px: 0.0`. So nothing could charge them: a reader had only `reserve_px` to reach
for, and that is the **role's** furniture budget (it already holds the sheet's head, through
`furniture.HEAD_ALWAYS`), not the sheet's content. A role budget read as content is how a 54px
sheet was charged 243.3px.

The statement, and the falsifiers this file proves:

* **every page states a height exactly when it prints a row** — and a page that prints nothing keeps
  its 0.0, which is a statement too;
* the index and the close state the **sum of their named parts**, to 0.1px, so the number can be
  audited and cannot drift from what it describes;
* the headline is charged **once**, by the reserve, and is not a part: two authors for one head is
  the defect this file exists to keep out;
* a page with regions does **not** move: this states a missing number, it does not reprice a
  formula. The reading page's `used_px` is still the paginator's.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.pages import plan_sequence
from app.composition.intent.profile import profile_material
from app.composition.intent.sheets import SHEET_PARTS, charge_rows
from app.composition.stance import STANCE_DIR, load_stance

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"
SNAPSHOTS = ("directory", "image-heavy", "long-read", "sparse")
SHAPES = ("a4", "phone")


def planned(snapshot: str, shape: str = "a4"):
    """The corpus plan for one snapshot, or a skip when this checkout has no corpus."""
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    material = json.loads(path.read_text())
    voice = load_stance(STANCE_DIR / "broadside.toml")
    contract = build_intent(
        material, shape=shape, sequence=plan_sequence(profile_material(material), voice)
    )
    return contract, surface_plan(contract, shape=shape)


def prints_rows(row: dict) -> bool:
    """Does this sheet print at least one row? Read from what it states it draws, per role."""
    role = row.get("role")
    if role == "index":
        record = row.get("index") or {}
        return bool(record.get("inside") or record.get("held"))
    if role == "close":
        return bool(row.get("counts") or row.get("archive") or row.get("list") or row.get("briefs"))
    return any((region.get("blocks") or {}).get("body") for region in row.get("regions") or ())


def every_plan():
    """Every corpus plan this checkout has, in both shapes."""
    for snapshot in SNAPSHOTS:
        for shape in SHAPES:
            contract, plan = planned(snapshot, shape)
            yield f"{snapshot}/{shape}", contract, plan


def test_every_page_states_a_height_exactly_when_it_prints_a_row():
    """The falsifier: `used_px > 0` iff the page prints a row, on every plan.

    Two-sided on purpose. A page that prints rows and states 0 is the silent omission this task
    closes; a page that prints nothing and gains a number would be the same defect wearing a
    number, so that side is asserted too - and it is not hypothetical: a page whose spend is 0.0
    because the fold moved a block onto it after the pass is a page the plan cannot charge.
    """
    checked = {"printed": 0, "blank": 0, "index": 0, "close": 0}
    for name, _contract, plan in every_plan():
        for row in plan["pages"]:
            prints = prints_rows(row)
            where = f"{name} A{row['number']} ({row['role']})"
            assert (row["used_px"] > 0) == prints, (
                f"{where}: used_px {row['used_px']} but prints={prints}"
            )
            checked["printed" if prints else "blank"] += 1
            if row["role"] in ("index", "close") and prints:
                checked[row["role"]] += 1
    # The corpus must actually contain the case: a plan with no index sheet proves nothing.
    assert checked["index"] and checked["close"], checked


def test_the_index_and_the_close_state_the_sum_of_their_parts():
    """The number can be audited: it is the sum of the rows the sheet names, to 0.1px."""
    for name, _contract, plan in every_plan():
        for row in plan["pages"]:
            if row.get("role") not in ("index", "close"):
                continue
            where = f"{name} A{row['number']} ({row['role']})"
            parts = row["sheet_px"]
            assert set(parts) == set(SHEET_PARTS), where
            assert row["used_px"] == pytest.approx(sum(parts.values()), abs=0.1), where
            line = row["row_px"]
            if row["role"] == "index":
                record = row["index"]
                entries = len(record.get("inside") or ()) + len(record.get("held") or ())
                assert parts["entries_px"] == pytest.approx(entries * line, abs=0.1), where
                assert not parts["counts_px"] and not parts["briefs_px"], where
            else:
                links = len(row.get("archive") or ()) + len(row.get("list") or ())
                assert parts["links_px"] == pytest.approx(links * line, abs=0.1), where
                assert parts["counts_px"] == pytest.approx(line, abs=0.1), where
                assert parts["briefs_px"] == pytest.approx(row.get("briefs_px") or 0.0, abs=0.1)


def test_the_headline_is_charged_once_by_the_reserve_and_never_by_the_sheet():
    """`HEAD_ALWAYS` is why the head is not a part: the reserve already holds it.

    The evidence class this refuses is *two authors*: `reserve_px` pricing a head and `used_px`
    pricing the same head again. The reserve of both roles contains the title step, so a part named
    for the head would charge a page's own words twice - and the sum of the sheet would then be
    larger than its ink.
    """
    for name, contract, plan in every_plan():
        for row in plan["pages"]:
            if row.get("role") not in ("index", "close"):
                continue
            where = f"{name} A{row['number']} ({row['role']})"
            role = row["role"]
            assert role in furniture.HEAD_ALWAYS, where
            assert row["reserve_px"] == round(furniture.reserve(contract.box, role), 1), where
            assert row["reserve_px"] >= row["head_px"], (
                f"{where}: the reserve {row['reserve_px']} does not hold the {row['head_px']} head"
            )
            assert "head_px" not in row["sheet_px"], f"{where}: the head is charged twice"
            # `reserve_px + used_px` is the sheet's ink, the same sum a reading page states.
            assert row["reserve_px"] + row["used_px"] > row["head_px"], where


def test_a_reading_page_does_not_move():
    """The falsifier's other half: this states a missing number, it does not reprice a formula.

    A reading page's `used_px` is the paginator's own sum over its columns, and it is unchanged to
    the pixel: the number equals the contract page's, and the page states no `sheet_px` at all. If
    this fails while the index moved, the change priced every page rather than stating one.
    """
    moved = 0
    for name, contract, plan in every_plan():
        by_number = {page.number: page for page in contract.pages}
        for row in plan["pages"]:
            if row.get("role") in ("index", "close"):
                continue
            source = by_number[row["number"]]
            where = f"{name} A{row['number']} ({row['role']})"
            assert row["used_px"] == round(source.used_px, 1), where
            assert "sheet_px" not in row, f"{where}: a page with regions states its own blocks"
            moved += row["used_px"] > 0
    assert moved, "no reading page printed anything: the comparison proves nothing"


def test_the_index_states_the_content_it_prints_and_not_its_role_budget():
    """The defect in one line: the sheet's `0.0` becomes its measured content, not its reserve.

    `reserve_px` is 243.3 on A4's index whatever the sheet lists - it prices the role. The sheet's
    own height moves with the listings it prints, which is what makes it a measurement instead of a
    budget: the same role, two days, two heights.
    """
    heights = {}
    for name, _contract, plan in every_plan():
        for row in plan["pages"]:
            if row.get("role") != "index":
                continue
            assert row["used_px"] > 0, f"{name}: the index sheet still states no content"
            assert row["used_px"] != row["reserve_px"], (
                f"{name}: the index is charged its role budget, not its content"
            )
            assert row["used_px"] == pytest.approx(row["sheet_px"]["entries_px"], abs=0.1), (
                f"{name}: an index prints its entries and nothing else"
            )
            heights.setdefault(row["reserve_px"], set()).add(row["used_px"])
    assert heights, "no index sheet in the corpus: nothing was measured"
    assert any(len(found) > 1 for found in heights.values()), (
        "one budget, many heights: the charge is not the reserve in disguise"
    )


def test_a_sheet_that_prints_no_row_keeps_its_zero():
    """The case that must **not** gain a number: a sheet with a head and nothing under it."""
    row = {"role": "close", "head_px": 30.0, "row_px": 22.5, "used_px": 0.0, "overflow_px": 0.0}
    charge_rows(row, room=700.0)
    assert row["used_px"] == 0.0 and "sheet_px" not in row, "a page that prints nothing keeps 0"


def test_the_close_counts_its_ledger_against_its_doors():
    """The boundary the role budget hid: a door that needs the ledger forgotten is not a door.

    Three doors at 220px and six ledger lines are 847.5px of a 722.7px close. The cap prices the
    doors against the room the ledger leaves, so the page is not over its box - and the door it
    could not hold is stated in `briefs_capped` instead of vanishing.
    """
    capped = 0
    for name, contract, plan in every_plan():
        for row in plan["pages"]:
            if row.get("role") != "close":
                continue
            where = f"{name} A{row['number']} close"
            room = furniture.capacity_for(contract.box, "close")
            assert row["used_px"] <= room + 0.1, f"{where}: {row['used_px']} into {room}"
            assert row["fits"] is True, where
            if row.get("briefs_capped"):
                capped += 1
                held = len(row["briefs"]) + len(row["briefs_capped"])
                assert len(row["list"]) == len(row.get("list") or ()), where
                assert held, f"{where}: a cap with nothing behind it"
                assert len(row["briefs"]) <= room // 220.0, where
    assert capped, "no close page in the corpus caps a door: the boundary is untested"
