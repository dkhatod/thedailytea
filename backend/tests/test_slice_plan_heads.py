"""`plan_heads` reads the row's head, and falls back to the first region that names a piece.

A mixed page hands its opening to a second placement, so `regions[0]` is a **continuation** and is
necessarily bare. Reading it refused `long-read` A4 page 6, where the page draws "Be outside for the
sunrise" (`b62e07fd`, `TASK-DK0348`). The row states the three words the page prints; a legacy plan
states none, and then the first titled region answers — the fallback is a second rule and says so.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

from slice.build import plan_heads  # noqa: E402


def page(number: int, *regions: dict, head: list | None = None) -> dict:
    return {"number": number, "regions": list(regions), **({"head": head} if head else {})}


def region(role: str, title: str = "", item: str | None = None) -> dict:
    return {
        "role": role,
        **({"item": item} if item else {}),
        "blocks": {
            "title": title,
            "deck": f"{title} deck" if title else "",
            "byline": "A Writer" if title else "",
            "body": [{"block": 0}],
        },
    }


def plan(*pages: dict) -> dict:
    return {"lead": {"item": "item-00"}, "pages": list(pages)}


def test_a_mixed_page_reads_the_head_the_row_states():
    """The page states what it prints; the opening is not the first region."""
    opening = region("opening", "Be outside for the sunrise", "item-09")
    row = page(6, region("continuation"), opening,
               head=["Be outside for the sunrise", "", ""])

    assert plan_heads(plan(row))[6] == (True, ("Be outside for the sunrise", "", ""))


def test_a_legacy_mixed_page_falls_back_to_the_first_region_that_names_a_piece():
    """No `row["head"]`: the fallback answers, and it must not read the bare continuation."""
    # A page that opens a piece without introducing it prints its title alone: no deck, no byline.
    bare = {"role": "opening", "item": "item-09", "blocks": {"title": "Be outside for the sunrise"}}
    row = page(6, region("continuation"), bare)

    assert plan_heads(plan(row))[6] == (True, ("Be outside for the sunrise", "", ""))


def test_a_one_placement_page_reads_what_it_read_before():
    """The common case is unchanged: one region, its own head, in both spellings."""
    stated = page(1, region("lead", "Ferry timetable returns", "item-00"),
                  head=["Ferry timetable returns", "Ferry timetable returns deck", "A Writer"])
    legacy = page(1, region("lead", "Ferry timetable returns", "item-00"))

    assert plan_heads(plan(stated))[1] == plan_heads(plan(legacy))[1]
    assert plan_heads(plan(legacy))[1] == (
        True,
        ("Ferry timetable returns", "Ferry timetable returns deck", "A Writer"),
    )


def test_a_page_that_draws_no_body_states_no_head():
    """No regions, no head: the producer says so rather than inventing one."""
    assert plan_heads(plan({"number": 9})) == {}
