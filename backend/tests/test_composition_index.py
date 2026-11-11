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

ROOT = Path(__file__).resolve().parents[2]


def corpus_plan():
    path = ROOT / "harness-local" / "freeze" / "directory" / "material.json"
    if not path.exists():
        pytest.skip("no frozen corpus in this checkout")
    return surface_plan(build_intent(json.loads(path.read_text())))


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
                "regions": [{}],
                "item": "a",
                "segment": {"title": "The first piece", "start": 0, "kind": "lede"},
            },
            {
                "number": shift + 2,
                "regions": [{}],
                "item": "b",
                "segment": {"title": "The second piece", "start": 4, "kind": "lede"},
            },
        ]
        contents = contents_for(pages, type("C", (), {"held": ()})())
        shifts.append([row["page"] for row in contents["inside"]])
        assert contents["lead"]["page"] == shift + 1
    assert shifts == [[1, 2], [2, 3], [6, 7]], shifts


def test_a_piece_is_listed_once_on_the_page_it_opens():
    """A continuation is the same piece: the listing names where it starts, not every sheet."""
    pages = [
        {
            "number": 1,
            "regions": [{}],
            "item": "a",
            "segment": {"title": "One story", "start": 0, "kind": "lede"},
        },
        {
            "number": 2,
            "regions": [{}],
            "item": "a",
            "segment": {"title": "One story", "start": 0, "kind": "lede"},
        },
        {
            "number": 3,
            "regions": [{}],
            "item": "a",
            "segment": {"title": "The next", "start": 9, "kind": "section"},
        },
    ]
    contents = contents_for(pages, type("C", (), {"held": ()})())
    assert [(row["title"], row["page"]) for row in contents["inside"]] == [
        ("One story", 1),
        ("The next", 3),
    ]
