"""The sequence's placement is the edition's contents (`TASK-DK0347`).

Two authors wrote what is in the edition. The sequence shaped roles and placed stories on pages;
`build_intent` then paginated the **whole** material, so a story the day placed nowhere still
printed — and a pin naming it printed it inside a paper the sequence did not plan. They agreed only
while the sequence placed everything, and it does not: the search spends one of the day's sheets on
the close page, so a thin day has one content page per sheet and leaves a story out.

These falsifiers are the ones the brief names, in its order, and the numbers are these fixtures':

* a story the sequence placed nowhere does not print, and the edition records it as held with a
  code and a reason — on a day that genuinely cannot place it (four thin stories, three to a
  briefs sheet);
* a pin naming it refuses with both names, rather than printing it anyway;
* a pin naming a story the day **did** place still leads and still prints;
* the plan the worker writes still equals the slice's, field by field
  (`test_compose_intent_sequence_db.py`: 12 pages, 0 differing leaves).

**The allowance is arithmetic about the material, not about the item count** (`pages_for`): one
sheet per `MIN_PAGE_BLOCKS` of blocks, capped at the edition's ceiling, with the index and the close
reserved out of it. Before that fix a two-item day was given two sheets however much it carried, so
a 206-block day had one content sheet and its second story was placed nowhere — the placement was
authoritative and wrong. Those two cases are pinned below.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.composition.intent.contract import build_intent
from app.composition.intent.pages import pages_for, plan_sequence
from app.composition.intent.pin import Pin, PinRefused
from app.composition.intent.plan import surface_plan
from app.composition.intent.profile import profile_material
from app.composition.intent.voice import plan_shapes
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance

ALL_PAGES = replace(load_stance(STANCE_DIR / "broadside.toml"), pages=tuple(ARCHETYPES))
AT = "2026-11-11"


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def story(ident: str, blocks: int) -> dict[str, Any]:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a real paragraph of prose.")
            for n in range(blocks)
        ],
    }


def material(*items: dict[str, Any]) -> dict[str, Any]:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def unplaced_day() -> tuple[dict[str, Any], Any]:
    """A day whose fourth story is placed on no page: four thin stories, three to a briefs sheet.

    Twelve blocks earn two sheets, one of which the close takes, so one content sheet holds three
    stories and the fourth has nowhere to go. This is a placement the day really cannot make —
    not a story that could have printed and was left out.
    """
    day = material(*(story(f"thin{index}", 3) for index in range(4)))
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == ("thin3",), "the premise: the day places 'thin3' on no page"
    return day, sequence


def printed(plan: dict[str, Any], item: str) -> list[dict[str, Any]]:
    """The pages that print `item`, by the plan's own record of which item a page carries."""
    return [page for page in plan["pages"] if page.get("item") == item and page.get("regions")]


# --- 1. A story the sequence placed nowhere does not print -------------------------------------


def test_a_story_the_sequence_placed_nowhere_is_held_and_not_printed() -> None:
    """Falsifier 1: the fourth thin story has no sheet, so it does not print and it is recorded."""
    day, sequence = unplaced_day()
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    assert printed(plan, "thin3") == [], "the paginator does not print what the day did not place"
    for placed in ("thin0", "thin1", "thin2"):
        assert printed(plan, placed), f"{placed} is on the briefs sheet and prints"

    (held,) = [row for row in plan["held"] if row["item"] == "thin3"]
    assert held["reason"]["code"] == "held.not-in-this-edition", "held, with a product code"
    params = held["reason"]["params"]
    assert params["blocks"] == 3, "the number of blocks the story carries"
    assert params["why"] == "placed on no page", "and why it is not in the edition"
    assert params["pages"] == len(sequence.pages), "against the sheets the day planned"
    # The close page is where a held story is stated: the record reaches the reader's paper.
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert any(row.get("title") == "Story thin3" for row in close["list"]), (
        "the story the edition does not carry is named on its last page"
    )


def test_the_hold_states_the_placement_and_not_only_that_it_did_not_fit() -> None:
    """The reason is the day's, not the paginator's.

    Before this fix the paginator measured stories the sequence had never placed and held them for
    length (`held.needs-block`, a page cost against a budget) — the cost was a symptom of the
    placement. The code says which cause it was.
    """
    day, sequence = unplaced_day()
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    (held,) = [row for row in plan["held"] if row["item"] == "thin3"]
    assert held["reason"]["code"] == "held.not-in-this-edition"
    assert "needs-block" not in str(held), "the fit of a story the day never placed is not a reason"


# --- 2. A pin resolves against the sequence's items -------------------------------------------


@pytest.mark.parametrize("what", ["lead", "must-print"])
def test_a_pin_naming_a_story_the_sequence_placed_nowhere_refuses_with_both_names(
    what: str,
) -> None:
    """Falsifier 2: never printed anyway. Both names: the story, and the stories that offer."""
    day, sequence = unplaced_day()
    pin = Pin(lead="thin3", at=AT) if what == "lead" else Pin(must_print=("thin3",), at=AT)

    with pytest.raises(PinRefused) as refused:
        build_intent(day, shape="a4", sequence=sequence, pin=pin)

    params = refused.value.params
    assert params["pin"] == {"what": what, "value": "thin3", "at": AT}, "the pin names itself"
    assert params["story"]["title"] == "Story thin3", "the story, by the name a reader knows"
    assert params["story"]["source"] == "A Source"
    assert params["offered"] == {"placed": ["thin0", "thin1", "thin2"]}, (
        "and what the edition could print: the stories the day placed"
    )
    assert "Story thin3" in str(refused.value), "the refusal reads as a sentence"


# --- 3. A pin naming a placed story still leads, and still prints ------------------------------


def test_a_pin_naming_a_story_the_day_places_still_leads_and_still_prints() -> None:
    """Falsifier 4, both directions, on the same day: the pin decides, and nothing is dropped."""
    day = material(
        story("long", 60),
        story("mid", 14),
        story("third", 18),
        story("thin1", 3),
        story("short", 2),
    )
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=5)
    placed = {item for page in sequence.pages for item in page.items}
    assert {"long", "mid", "thin1"} <= placed, "the premise: the day places every story here"

    contract = build_intent(day, shape="a4", sequence=sequence, pin=Pin(lead="mid", at=AT))
    plan = surface_plan(contract, shape="a4")

    assert plan["lead"]["item"] == "mid", "a pin naming a placed story still leads"
    assert printed(plan, "mid"), "and it prints: the pin is not honoured by a head alone"
    assert plan["held"] == [], "a day that places everything holds nothing"
    assert printed(plan, "long"), "the story the sequence opened on still prints too"


def test_no_pin_and_no_unplaced_story_prints_what_it_printed() -> None:
    """The inert case: a day the sequence places whole is untouched by this fix."""
    day = material(
        story("long", 60),
        story("mid", 14),
        story("third", 18),
        story("thin1", 3),
        story("short", 2),
    )
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == (), "the premise: this day places every story"

    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    assert plan["held"] == []
    assert {page["item"] for page in printed(plan, "long") + printed(plan, "mid")} == {
        "long",
        "mid",
    }


# --- The allowance is arithmetic about the material, not about the item count ------------------


def test_a_two_story_day_of_two_hundred_and_six_blocks_earns_the_sheets_it_needs() -> None:
    """`pages_for` is bounded by blocks, not by the item count: two long stories are not two pages.

    The formula was `min(len(printable), ceil(blocks / MIN_PAGE_BLOCKS), EDITION_PAGES_MAX)`.
    Bounded by the item count, a two-item day got **2** sheets however much it carried; the close
    spends one, so one content sheet held 206 blocks of story and the other story was placed
    nowhere.
    """
    day = material(story("lede", 200), story("second", 6))
    profiles = profile_material(day)

    assert pages_for(profiles) >= 13, "14 content sheets plus the close, not 2"
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == (), "every story of this day is placed"
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")
    assert printed(plan, "lede") and printed(plan, "second"), "and both print"


def test_a_two_story_day_of_twelve_blocks_still_earns_a_small_edition() -> None:
    """The floor and the cap behave: a sparse day is small, and it is not padded to fill the cap."""
    day = material(story("a", 6), story("b", 6))
    profiles = profile_material(day)

    assert pages_for(profiles) == 2, "one content sheet plus the close: the floor, not the cap"
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert len(sequence.pages) <= 3, "a sparse day's plan is a sheet or two, not a padded paper"
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")
    assert len([page for page in plan["pages"] if page.get("regions")]) <= 2
