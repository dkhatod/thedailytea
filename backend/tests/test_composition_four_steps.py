"""The four-step order a hole is asked through, and the monotony a reviewer judges (DK0330).

`ADR-0071` amendment 01 §3 fixes an **order**, not a menu:

1. can the current material be laid out better, without harming reading?
2. can a valid opening of the next story fit — after a story ends, its page may take the next
   story's head and N lines.
3. is there a material-grounded treatment that genuinely improves the page?
4. or is the short page legitimate — and can the paper say why?

A device is **second-to-last, never first**. This file holds what the planner can answer today:

* every page whose text ends below 85% of its room carries the code of the step it reached, with
  the numbers (`page.paced-short` for step 4, `page.next-story-refused` for step 2);
* a page whose only possible filler would be a device gets step 4, and no device is placed;
* the monotony record names the pages, and never fails a build.

Step 2's *fill* is not here, and the reason is structural: a page's `ranges` index one item's body
(`Page.item`), so a page carrying two stories is a model this planner does not have. The record
states what the opening needed and what the room was, which is the honest half and the number that
makes the missing half visible.
"""

from __future__ import annotations

from app.composition.intent.pagination import Item
from app.composition.intent.placement import _step_code
from app.composition.intent.plan import monotone_runs, step_for
from app.composition.intent.terms import Reason


class _Page:
    """The one fact `_step_code` reads: the break the page ended on."""

    def __init__(self, code: str) -> None:
        self.reason = Reason("break", code, {})


def test_a_page_whose_material_is_spent_says_it_is_paced():
    """Step 4: the story ended, the page is short, and the paper says it is paced short.

    A quiet page is legal (`ADR-0060`) and is not a failure of rest. What is not legal is a hole
    with nothing to say about it: `page.paced-short` is that sentence, and it carries the room.
    """
    assert _step_code(_Page("break.source-exhausted"), None, 380.0) == "page.paced-short"


def test_a_hole_that_the_next_story_could_fill_says_what_it_needed():
    """Step 2: the room was for the next story's opening, and the page did not take it.

    The record names what the opening needed and what the room was, so the missing step is a
    number a reviewer can act on rather than a hole they have to notice.
    """
    opening = Item(0, "paragraph", 240.0, lines=11)
    assert _step_code(_Page("break.capacity"), opening, 905.0) == "page.next-story-refused"


def test_a_hole_the_paginator_made_names_the_break_that_made_it():
    """Step 1: the material is not spent, a boundary rule ended the page, and the record says so."""
    row = {
        "number": 2,
        "role": "reading",
        "grid": {"columns": 1, "span": 12},
        "regions": [{}],
        "used_px": 100.0,
        "item": "a",
        "reason": {"code": "break.segment-start"},
    }
    after = {
        "number": 3,
        "role": "reading",
        "grid": {"columns": 1, "span": 12},
        "regions": [{}],
        "used_px": 100.0,
        "item": "a",
    }
    from types import SimpleNamespace

    from app.composition.intent.geometry import box

    step = step_for(0, [row, after], box("phone"), SimpleNamespace())
    assert step["code"] == "page.laid-out-short" and step["step"] == 1, step
    assert step["why"] == "break.segment-start"


def test_a_device_never_turns_a_hole_into_a_page():
    """Step 3 is never reached by a hole: an empty room is answered by step 4, not by a quote."""
    assert _step_code(_Page("break.source-exhausted"), None, 900.0) == "page.paced-short"
    assert _step_code(_Page("break.capacity"), None, 900.0) == "page.paced-short"


def test_the_monotony_check_names_pages_and_never_fails_a_build():
    """Three consecutive pages of one shape is a review line: the numbers, not a refusal."""
    pages = [
        {"number": 1, "grid": {"columns": 1, "span": 12}, "regions": [{}]},
        {"number": 2, "grid": {"columns": 2, "span": 12}, "regions": [{}]},
        {"number": 3, "grid": {"columns": 2, "span": 12}, "regions": [{}]},
        {"number": 4, "grid": {"columns": 2, "span": 12}, "regions": [{}]},
        {"number": 5, "grid": {"columns": 1, "span": 12}, "regions": [{}]},
    ]
    assert monotone_runs(pages) == [{"shape": [2, 12], "pages": [2, 3, 4]}]
    assert monotone_runs(pages[:3]) == [], "two pages of one shape are not monotony"


def test_two_pages_of_one_shape_are_not_a_run():
    pages = [
        {"number": 1, "grid": {"columns": 2, "span": 12}, "regions": [{}]},
        {"number": 2, "grid": {"columns": 2, "span": 12}, "regions": [{}]},
    ]
    assert monotone_runs(pages) == []
