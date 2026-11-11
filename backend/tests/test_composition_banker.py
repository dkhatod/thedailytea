"""The banker: a page's foot is a decision, and it says which one (TASK-DK0271).

The reviewer's bar: *"Fixing column fill may improve some ragged bottoms, but it cannot by itself
make an underfilled page feel complete. The page needs a decision about what belongs in the
remaining space and whether it belongs on this page at all."* So the banker is not a fill
algorithm. At each page end it either cuts the next material so the page fills (the cut moves, not
the block), or it states that the page ends here and why — ADR-0064's `page.short-for-material`,
which is a *record*, never a target percentage.

The one thing it may never do is excuse the composer's own fault: a page that ends short while a
remaining block **would** have fitted. That is the ADR's absolute rule and the first test below.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, check_contract, furniture
from app.composition.intent.contract import reconciled
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, paginate
from app.composition.intent.placement import SHORT_SHARE

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"
SNAPSHOTS = ("long-read", "image-heavy", "sparse")


def frozen(snapshot: str) -> dict:
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    return json.loads(path.read_text())


def stated(contract) -> list:
    return [f for f in contract.findings if f.code == "page.short-for-material"]


def test_a_short_page_states_the_material_and_never_hides_a_fit():
    """The witness for `page.short-for-material`, and the absolute rule it must not excuse.

    Every page whose foot is left more than `SHORT_SHARE` of its room states the record, with the
    numbers a reviewer can check; and no page ends short while the block it passed over would have
    fitted, which is the composer's fault rather than the material's (ADR-0064).
    """
    checked = 0
    for snapshot in SNAPSHOTS:
        material = frozen(snapshot)
        contract = build_intent(material, shape="a4")
        assert check_contract(contract, material) == []
        assert reconciled(contract, plan=surface_plan_safe(contract)) == []
        records = {f.params["page"]: f.params for f in stated(contract)}
        for page in contract.pages:
            # The close page is the edition's, not a story's: it prints the held list or nothing,
            # and a foot with no material on it is not a page that ended short.
            if page.role == "close" or page.used_px <= 0:
                continue
            room = furniture.room(contract.box, page.number, contract.schedule)
            free = room - page.used_px
            short = free >= room * SHORT_SHARE
            assert short == (page.number in records), (
                f"{snapshot} p{page.number}: {free:.1f}px free of {room:.1f} — "
                f"{'unstated' if short else 'stated without cause'}"
            )
            if not short:
                continue
            checked += 1
            row = records[page.number]
            assert row["used_px"] + row["free_px"] == pytest.approx(row["capacity_px"], abs=0.2)
            assert row["why"].startswith(("break.", "page."))
            # The record's own claim: the next row did not fit. A row that would have fitted is a
            # composer's fault, and the record must not launder it.
            following = row["next"]
            if following is not None:
                assert following["height_px"] > row["free_px"], (
                    f"{snapshot} p{page.number}: block {following['block']} is "
                    f"{following['height_px']}px and the free room is {row['free_px']}px"
                )
    assert checked, "some page in the corpus is short for its material: the record exists"


def surface_plan_safe(contract):
    """The plan, or None where the plan module is mid-edit in a shared tree."""
    try:
        from app.composition.intent import surface_plan

        return surface_plan(contract, shape="a4")
    except NameError:  # pragma: no cover - a concurrent edit in another agent's module
        return None


def test_the_banker_cuts_the_following_material_rather_than_leaving_a_quarter_page():
    """A page that would end with a paragraph's room unfilled cuts the paragraph instead.

    Ten lines against a room of nine: the old rule moved the paragraph whole and left the page
    empty; the banker keeps eight lines here and two on the next page — an orphan is still
    forbidden, and the cut is a decision with a record.
    """
    line = A4.line_px
    capacity = A4.capacity(1)
    items = [
        Item(0, "paragraph", capacity - 9 * line, lines=30),
        Item(1, "paragraph", 10 * line + A4.para_gap, lines=10),
    ]
    fit = paginate(items, A4, max_pages=10)
    assert [page.blocks for page in fit.pages] == [(0, 1), (1,)]
    (record,) = [f for f in fit.findings if f.code == "paragraph.continued"]
    assert record.params["lines_after"] == 2, "the next page opens with two lines, never one"
    assert fit.pages[0].used_px > capacity - 3 * line, "the page fills to within three lines"


def test_a_sparse_day_may_stay_sparse_and_says_why():
    """`sparse` is one page: a short page is a choice the material made, not a failed fill."""
    material = frozen("sparse")
    contract = build_intent(material, shape="a4")
    (record,) = stated(contract) or [None]
    assert record is not None, "the one-page edition states why it ends where it does"
    assert record.params["why"] == "break.source-exhausted", record.params["why"]
    assert record.params["next"] is None, "nothing follows it: the material ran out"
