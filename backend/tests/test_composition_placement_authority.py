"""The sequence's placement is the edition's contents (`TASK-DK0347`).

Two authors wrote what is in the edition. The sequence shaped roles and placed stories on pages;
`build_intent` then paginated the **whole** material, so a story the day placed nowhere still
printed — and a pin naming it printed it inside a paper the sequence did not plan. They agreed only
while the sequence placed everything, and it does not: the search spends one of the day's sheets on
the close page, so a thin day has one content page per sheet and leaves a story out.

These falsifiers are the ones the brief names, in its order, and the numbers are this fixture's:

* a story the sequence placed nowhere does not print, and the edition records it as held with a
  code and a reason;
* a pin naming it refuses with both names, rather than printing it anyway;
* a pin naming a story the day **did** place still leads and still prints;
* the plan the worker writes still equals the slice's, field by field
  (`test_compose_intent_sequence_db.py`: 12 pages, 0 differing leaves).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.composition.intent.contract import build_intent
from app.composition.intent.pages import plan_sequence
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


def unplaced_day(blocks: int) -> tuple[dict[str, Any], Any]:
    """A day of two stories where the sequence places the short one and leaves the long one out.

    Two stories and two sheets: the search spends one sheet on the close page, so the story that
    does not fit the briefs page is placed nowhere. That is the state the whole-defect lives in.
    """
    day = material(story("small", 6), story("big", blocks))
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == ("big",), "the premise: the day places 'big' on no page"
    return day, sequence


def printed(plan: dict[str, Any], item: str) -> list[dict[str, Any]]:
    """The pages that print `item`, by the plan's own record of which item a page carries."""
    return [page for page in plan["pages"] if page.get("item") == item and page.get("regions")]


# --- 1. A story the sequence placed nowhere does not print -------------------------------------


def test_a_story_the_sequence_placed_nowhere_is_held_and_not_printed() -> None:
    """Falsifier 1: 200 blocks, unplaced by the day, printed over 8 pages before this fix."""
    day, sequence = unplaced_day(200)
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    assert printed(plan, "big") == [], "the paginator no longer prints what the day did not place"
    assert printed(plan, "small"), "the story the day did place still prints: the paper is a paper"

    (held,) = [row for row in plan["held"] if row["item"] == "big"]
    assert held["reason"]["code"] == "held.not-in-this-edition", "held, with a product code"
    params = held["reason"]["params"]
    assert params["blocks"] == 200, "the number of blocks the story carries"
    assert params["why"] == "placed on no page", "and why it is not in the edition"
    assert params["pages"] == len(sequence.pages), "against the sheets the day planned"
    # The close page is where a held story is stated: the record reaches the reader's paper.
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert "big" in [row["item"] for row in close["list"] if "item" in row] or any(
        row.get("title") == "Story big" for row in close["list"]
    ), "the story the edition does not carry is named on its last page"


def test_the_hold_states_the_placement_and_not_only_that_it_did_not_fit() -> None:
    """The reason is the day's, not the paginator's: 400 blocks was held for the wrong cause.

    Before this fix the paginator measured a story the sequence had never placed and held it for
    length (`held.needs-block`, 16 pages needed of a budget of 16). The cause was the placement;
    the cost was a symptom.
    """
    day, sequence = unplaced_day(400)
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    (held,) = [row for row in plan["held"] if row["item"] == "big"]
    assert held["reason"]["code"] == "held.not-in-this-edition"
    assert held["reason"]["params"]["blocks"] == 400
    assert "needs-block" not in str(held), "the fit of a story the day never placed is not a reason"


# --- 2. A pin resolves against the sequence's items -------------------------------------------


@pytest.mark.parametrize("what", ["lead", "must-print"])
def test_a_pin_naming_a_story_the_sequence_placed_nowhere_refuses_with_both_names(
    what: str,
) -> None:
    """Falsifier 2: never printed anyway. Both names: the story, and the stories that offer."""
    day, sequence = unplaced_day(200)
    pin = Pin(lead="big", at=AT) if what == "lead" else Pin(must_print=("big",), at=AT)

    with pytest.raises(PinRefused) as refused:
        build_intent(day, shape="a4", sequence=sequence, pin=pin)

    params = refused.value.params
    assert params["pin"] == {"what": what, "value": "big", "at": AT}, "the pin names itself"
    assert params["story"]["title"] == "Story big", "the story, by the name a reader knows"
    assert params["story"]["source"] == "A Source"
    assert params["offered"] == {"placed": ["small"]}, "and what the edition could print"
    assert "Story big" in str(refused.value), "the refusal reads as a sentence"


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
