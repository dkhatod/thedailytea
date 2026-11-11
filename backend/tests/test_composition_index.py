"""The edition's contents record: what leads, what is inside, what it held (TASK-DK0340).

The navigation gap: a reader holding the paper cannot see what is in it. This file holds the record
an index sheet reads — and, more importantly, the two properties that make it honest: every
listing's page number is a page the artifact **prints**, and the listings are read from the
finished pages, so inserting or removing a sheet moves them with it.

The index **sheet** that draws this record lands next; the record is what makes the sheet honest,
so it is proven first.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.contents import contents_for
from app.composition.intent.geometry import A4
from app.composition.intent.pages import plan_sequence
from app.composition.intent.profile import profile_material
from app.composition.stance import STANCE_DIR, load_stance

ROOT = Path(__file__).resolve().parents[2]


def corpus_plan():
    """A planned edition: the index is a sheet a **sequence** decides (TASK-DK0340)."""
    path = ROOT / "harness-local" / "freeze" / "directory" / "material.json"
    if not path.exists():
        pytest.skip("no frozen corpus in this checkout")
    material = json.loads(path.read_text())
    voice = load_stance(STANCE_DIR / "broadside.toml")
    return surface_plan(
        build_intent(material, sequence=plan_sequence(profile_material(material), voice))
    )


def test_every_listing_names_a_page_the_plan_prints():
    """A listing is a promise to a reader: the page it names is a page that exists."""
    plan = corpus_plan()
    printed = {row["number"] for row in plan["pages"] if row.get("regions")}
    for row in plan["index"]["inside"]:
        assert row["page"] in printed, f"{row} names a page the plan does not print"
        assert set(row) >= {"item", "title", "page"}, "three keys, always, even when None"
    lead = plan["index"]["lead"]
    assert lead is not None and lead["page"] == min(printed), "the lead is the first content page"
    assert plan["index"]["sheets"] == len(plan["pages"])
    assert plan["index"]["content_sheets"] == len(printed)


def test_a_held_story_states_no_page_and_says_why():
    """It did not print. The record says `page: None` rather than borrowing a number."""
    plan = corpus_plan()
    held = plan["index"]["held"]
    assert held, "the corpus must hold a story, or this proves nothing"
    for row in held:
        assert row["page"] is None
        assert row["item"] and isinstance(row["reason"], dict) and row["reason"]["code"]


def test_the_listing_follows_the_page_it_names_not_a_counter():
    """The falsifier: renumber the sheets and every listing moves with them.

    This is what "resolved against the finished artifact" means — a counter incremented while the
    pages were built would keep the old numbers, and a reader would turn to the wrong sheet.
    """
    shifts = []
    for shift in (0, 1, 5):
        pages = [
            {
                "number": shift + 1,
                "regions": [{"item": "a", "blocks": {"title": "The first piece"}}],
                "item": "a",
                "segment": {"title": "The first piece", "start": 0, "kind": "lede"},
            },
            {
                "number": shift + 2,
                "regions": [{"item": "b", "blocks": {"title": "The second piece"}}],
                "item": "b",
                "segment": {"title": "The second piece", "start": 4, "kind": "lede"},
            },
        ]
        contents = contents_for(pages, type("C", (), {"held": ()})())
        shifts.append([row["page"] for row in contents["inside"]])
        assert contents["lead"]["page"] == shift + 1
    assert shifts == [[1, 2], [2, 3], [6, 7]], shifts


def test_a_piece_is_listed_once_on_the_page_it_opens():
    """A continuation is the same item: the listing names where it starts, not every sheet.

    The region is the fact: page 2 carries item `a` with no title (a continuation), and page 3 opens
    item `b` at its foot — the shape a shared sheet has. One listing per item, on the sheet whose
    region prints its title (`TASK-DK0347`).
    """
    pages = [
        {
            "number": 1,
            "regions": [{"item": "a", "blocks": {"title": "One story"}}],
            "item": "a",
            "segment": {"title": "One story", "start": 0, "kind": "lede"},
        },
        {
            "number": 2,
            "regions": [{"item": "a", "blocks": {"title": ""}}],
            "item": "a",
            "segment": {"title": "One story", "start": 0, "kind": "lede"},
        },
        {
            "number": 3,
            "regions": [
                {"item": "a", "blocks": {"title": ""}},
                {"item": "b", "blocks": {"title": "The next"}},
            ],
            "item": "a",
            "segment": {"title": "One story", "start": 0, "kind": "lede"},
        },
    ]
    contents = contents_for(pages, type("C", (), {"held": ()})())
    assert [(row["title"], row["page"]) for row in contents["inside"]] == [
        ("One story", 1),
        ("The next", 3),
    ], "the second piece opens on page 3, where its region prints the words"


# --- The sheet: a real folio, in the edition's own count ------------------------------------


def test_an_edition_with_nothing_held_still_has_an_index_sheet():
    """The ordinary case: the briefs page needs something held; the index cannot.

    An edition of one story and its continuation is the shape a reader meets most days, and it is
    the shape with no navigation at all. The index takes a folio before the close.
    """
    day = json.loads(
        (ROOT / "harness-local" / "freeze" / "long-read" / "material.json").read_text()
    )
    voice = load_stance(STANCE_DIR / "broadside.toml")
    contract = build_intent(day, sequence=plan_sequence(profile_material(day), voice))
    plan = surface_plan(contract)
    roles = [page.role for page in contract.pages]
    assert "index" in roles, "an ordinary edition has no index"
    assert roles.index("index") == roles.index("close") - 1, "the index is the sheet before close"
    row = next(r for r in plan["pages"] if r.get("role") == "index")
    assert row["number"] == next(p.number for p in contract.pages if p.role == "index")
    assert row["index"]["inside"], "the sheet states what is inside the edition"
    assert row["index"]["lead"] is not None


def test_the_sheet_and_the_plan_count_the_same_pages():
    """A sheet is a sheet in every count: the plan and the contract agree, page for page."""
    plan = corpus_plan()
    assert plan["index"]["sheets"] == len(plan["pages"])
    numbers = [row["number"] for row in plan["pages"]]
    assert numbers == list(range(1, len(numbers) + 1)), "the folios are consecutive"
    index_row = next(r for r in plan["pages"] if r.get("role") == "index")
    listed = {row["page"] for row in index_row["index"]["inside"] if row["page"] is not None}
    assert listed <= set(numbers), "the index never names a page the edition does not print"
    assert index_row["number"] not in listed, "it does not list itself as a story"
    assert index_row["index"]["held"] == plan["index"]["held"], "one author for the held list"


def test_the_index_is_a_showcase_without_inflating_the_observed_count():
    """Its movement is `showcase` by intent; the curve still counts what the sheets *are*.

    ADR-0087's split: `intended` is the job the edition wanted, `observed` is what landed. The
    index is the one sheet whose job is breadth, so it states `showcase` — and it carries no
    placements, so nothing in the curve pretends it printed two stories. The count moves by
    exactly one, which is the sheet, and by nothing else.
    """
    from app.composition.intent.steps import curve_for

    plan = corpus_plan()
    pages = plan["pages"]
    index_row = next(r for r in pages if r.get("role") == "index")
    assert index_row["movement"] == "showcase"
    assert not index_row.get("placements"), "the index is not two stories on one sheet"
    without = [row for row in pages if row.get("role") != "index"]
    with_it = curve_for(pages, A4)["counts"].get("showcase", 0)
    without_it = curve_for(without, A4)["counts"].get("showcase", 0)
    assert with_it == without_it + 1, "one sheet, one count — no intent leaking"
