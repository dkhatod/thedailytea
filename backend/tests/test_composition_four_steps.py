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

import pytest

from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item
from app.composition.intent.placement import _step_code
from app.composition.intent.plan import monotone_runs, step_for
from app.composition.intent.steps import curve_for, movement_for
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


# --- The curve: the movement a sheet states, and the two ends of the day (TASK-DK0340) --------


def test_a_page_that_states_its_hole_is_the_quiet_page():
    """`quiet` is a movement a page **states**, so it can only be read after the step is written.

    The defect this holds (TASK-DK0340): the plan computed the movement first and the step after,
    so `_quiet_or_deeper` never saw a stated hole and every page read `deeper`. Measured on the
    corpus, `sparse` and `long-read` phone each carry a `page.paced-short` page and both read
    `deeper` — a movement in the vocabulary that could not fire. The order is now the other way.
    """
    paced = {
        "number": 1,
        "role": "reading",
        "regions": [{}],
        "placements": [{}],
        "step": {"step": 4, "code": "page.paced-short"},
    }
    reading = {**paced, "step": None}
    assert movement_for(0, [paced]) == {"movement": "quiet"}
    assert movement_for(0, [reading]) == {"movement": "deeper"}
    assert movement_for(0, [{**paced, "role": "close"}]) == {"movement": "close"}


def test_the_curve_names_the_two_ends_by_their_own_numbers():
    """The loudest page is the broadest sheet, the quietest the airiest, both named by number."""
    grid = {"columns": 2, "span": 12}
    pages = [
        {
            "number": 1,
            "role": "reading",
            "grid": grid,
            "regions": [{}],
            "placements": [{}],
            "used_px": 700.0,
        },
        {
            "number": 2,
            "role": "reading",
            "grid": grid,
            "regions": [{}],
            "placements": [{}, {}],
            "used_px": 1000.0,
        },
        {
            "number": 3,
            "role": "reading",
            "grid": grid,
            "regions": [{}],
            "placements": [{}],
            "used_px": 300.0,
        },
    ]
    for page in pages:
        page["movement"] = movement_for(pages.index(page), pages)["movement"]
    curve = curve_for(pages, A4)
    assert curve["loudest"] == {"page": 2, "placements": 2, "movement": "showcase"}
    assert curve["quietest"]["page"] == 3, curve["quietest"]
    assert curve["quietest"]["share"] == pytest.approx(300.0 / (A4.capacity(2) * 2), abs=0.001), (
        "the charge is in two drawn columns; the share is against both"
    )
    assert curve["counts"] == {"deeper": 2, "showcase": 1}


def test_an_edition_with_no_content_page_states_no_ends():
    """Nothing is invented for a plan that drew nothing: both ends are `None`, not page one."""
    close = [{"number": 1, "role": "close", "movement": "close"}]
    assert curve_for(close, A4)["loudest"] is None
    assert curve_for(close, A4)["quietest"] is None
    assert curve_for(close, A4)["counts"] == {"close": 1}


def test_a_declined_opening_states_all_five_facts_in_one_record():
    """ADR-0087 condition 3: a decision is reviewable in one record, not two.

    Four of the five facts were already here — the candidate, its real cost, the room, the
    ordering consequence and the decision — and the fifth, **the page as drawn**, lived only on
    the page row, so a reviewer had to join two records to see what the page became.
    `drawn_px`/`drawn_share` put it in one place. The metric stays advisory: it reports what a
    page considered and what it became, and never gates, because a page may rightly stay short.
    """
    import json
    from pathlib import Path

    from app.composition.intent import build_intent
    from app.composition.intent.pages import plan_sequence
    from app.composition.intent.profile import profile_material
    from app.composition.stance import STANCE_DIR, load_stance

    # **Re-fixtured, and the defect that moved it.** This read the `directory` day, which used to
    # decline an opening because the composer invented the air that made a decline necessary.
    # Charging the front's display head (180.0px where 45 was reserved) and the measured 0.473em
    # factor removed that air, so `directory` no longer declines at all and a record with no
    # witness proves nothing. `image-heavy` A4 does: p8 declines with "the room would not pay the
    # opening and this page's own last part", all five facts in one record.
    frozen = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"
    path = frozen / "image-heavy" / "material.json"
    if not path.exists():
        pytest.skip("no frozen corpus in this checkout")
    material = json.loads(path.read_text())
    voice = load_stance(STANCE_DIR / "broadside.toml")
    contract = build_intent(material, sequence=plan_sequence(profile_material(material), voice))
    declined = [page.opening_refused for page in contract.pages if page.opening_refused]
    assert declined, "the corpus must decline an opening, or this proves nothing"
    told = declined[0].params
    for name in ("next_item", "needed_px", "free_px", "own_last_px", "why"):
        assert name in told, f"the record must state {name}: {sorted(told)}"
    assert told["drawn_px"] == round(contract.pages[int(told["page"]) - 1].used_px, 1), (
        "the page as drawn is in the record, not only on the row"
    )
    assert isinstance(told["drawn_share"], float) and 0.0 < told["drawn_share"] <= 1.0
