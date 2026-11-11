"""The plan states how many rows its index line needs, and how many entries that shows.

A fixed grid span cannot grow: A1 printed nine section names into one 18.8px row and painted over
the section band and the lead's headline (2026-11-11 review). The rows are now counted from the
entries and **stated on the plan** (`index.rows`, `showing`, `more`), so the sheet draws what the
composer was charged for (`TASK-DK0351`).

Both directions: nine entries and two entries, and a cap that must say what it drops.
"""

from __future__ import annotations

from app.composition.inside_line import INSIDE_ENTRIES_PER_ROW, INSIDE_ROWS_MAX, inside_line_rows
from app.composition.intent.contents import contents_for


def pages(count: int) -> list[dict]:
    """`count` content sheets, each **opening** its own piece: the region is what the index reads.

    A sheet's own `segment` is the identity of the item it is numbered for; the words a reader turns
    to are in the region's `blocks.title` (`TASK-DK0347`). The record counts the openings the sheets
    print, so the fixture states the rows the sheets actually draw.
    """
    return [
        {
            "number": index + 1,
            "regions": [
                {
                    "item": f"item-{index:02d}",
                    "role": "lead",
                    "blocks": {"title": f"Section {index}", "body": [{"block": 0}]},
                }
            ],
            "segment": {"title": f"Section {index}", "start": index, "kind": "lede"},
            "item": f"item-{index:02d}",
        }
        for index in range(count)
    ]


class Held:
    held: tuple = ()


def test_a_two_entry_day_pays_one_row_and_shows_both():
    record = contents_for(pages(2), Held())

    assert record["rows"] == 1
    assert record["showing"] == 2
    assert record["more"] == 0


def test_a_nine_entry_day_pays_three_rows_and_shows_all_nine():
    record = contents_for(pages(9), Held())

    assert record["rows"] == INSIDE_ROWS_MAX
    assert record["showing"] == 9, "nine entries fit in the capped rows: nothing is dropped"
    assert record["more"] == 0


def test_a_day_past_the_cap_states_what_it_drops():
    """A cap is allowed only with the truncation stated: a map that quietly drops entries lies."""
    record = contents_for(pages(14), Held())

    assert record["rows"] == INSIDE_ROWS_MAX
    assert record["showing"] == INSIDE_ENTRIES_PER_ROW * INSIDE_ROWS_MAX
    assert record["more"] == 14 - record["showing"]


def test_a_one_entry_day_pays_no_row():
    """One section is not a map: the paper does not pay a row for it (ADR-0047)."""
    assert contents_for(pages(1), Held())["rows"] == 0
    assert inside_line_rows(1) == 0
    assert inside_line_rows(0) == 0


def test_the_rows_are_a_computation_and_not_a_constant():
    """Two and nine entries differ, which a bigger constant could not do."""
    assert inside_line_rows(2) < inside_line_rows(9)
    assert inside_line_rows(9) == inside_line_rows(12) == INSIDE_ROWS_MAX
