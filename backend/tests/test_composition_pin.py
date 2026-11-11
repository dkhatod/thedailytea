"""The pin: this edition's exception, decided by the owner and remembered (TASK-DK0326).

A **setting** is a rule for every edition; a **pin** is *this* edition's exception. It decides two
things here — **which story leads** and **which stories must print** — and it is the documented
authority for both. The falsifiers below are the ones the task named, in the order it named them:

1. the pinned lead leads, and the plan records `pinned-by-owner {what, value, at}` on it;
2. **both directions**: a run whose material choice differs still leads with the pin, and a run with
   no pin leads with the material's — a pin that always wins is not a pin;
3. a pin that cannot be honoured refuses with both names, and does not silently hold the story;
4. a must-print pin is on a page with a range, or the plan refuses;
5. no pin, no record: the inert case is compared by digest, not assumed;
6. `at` lets an archive re-render the pinned lead from the frozen plan, without the setting.

What would satisfy each falsifier wrongly is the reason for the shapes: (2) needs the no-pin run or
"always wins" passes; (3) needs `pytest.raises` with the *params* compared, not just the type, or a
refusal that names one name passes; (5) needs a digest of the whole record, or an additive field
slides in as "just a record".
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import pytest

from app.composition.intent.contract import ContractError, build_intent
from app.composition.intent.pages import PlannedPage, plan_sequence
from app.composition.intent.pin import Pin, PinRefused, read_pin
from app.composition.intent.plan import surface_plan
from app.composition.intent.profile import profile_material
from app.composition.intent.terms import Reason
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance
from app.services.layouts import InvalidLayoutError, validate_layout

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")
ALL_PAGES = replace(BROADSIDE, pages=tuple(ARCHETYPES))
AT = "2026-11-11"


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def story(ident: str, *, blocks: int) -> dict:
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


def material(*items: dict) -> dict:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def digest(record: object) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def two_stories() -> dict:
    """`long` carries the most paragraphs, so the material's own answer is `long`."""
    return material(story("short", blocks=4), story("long", blocks=20))


def sequence_with(day: dict, item: str) -> object:
    """A sequence whose page one names `item`: the test states the sequence, not a guess at it."""
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=2)
    opening = PlannedPage(
        number=1,
        role="front",
        items=(item,),
        gesture=False,
        score=0,
        reason=Reason("page", "page.front", {"why": "stated by the test"}),
    )
    return replace(sequence, pages=(opening, *sequence.pages[1:]))


# 1. The pinned lead leads, and the record is on the lead decision. ----------------------------


def test_a_pinned_lead_leads_and_the_lead_decision_records_the_pin():
    """Falsifier 1: the record is on the field the pin decided, not beside it."""
    day = two_stories()

    lead = build_intent(day, pin=Pin(lead="short", at=AT)).as_dict()["lead"]

    assert lead["item"] == "short", "the pin named the story that opens the paper"
    assert lead["reason"] == {
        "kind": "owner",
        "code": "pinned-by-owner",
        "params": {"what": "lead", "value": "short", "at": AT},
    }
    assert lead["overridden"] == {"code": "most-paragraphs", "item": "long"}, (
        "the answer the pin displaced is named: a silent override is a third author"
    )


# 2. Both directions: the pin wins where it speaks, and not where it is absent. ----------------


def test_the_pin_wins_over_the_sequence_that_names_another_story():
    """Falsifier 2, the pinned direction: a sequence may not override a pin.

    The sequence places **every** story here, because a pin resolves against the sequence's items
    (`TASK-DK0347`): a pin naming a story the day placed nowhere is refused rather than printed.
    What this test holds is the narrower claim — where both stories are on the day, the pin decides
    which one opens the paper, and the sequence's own answer is recorded as displaced.
    """
    day = material(
        story("long", blocks=60),
        story("mid", blocks=14),
        story("third", blocks=18),
        story("thin1", blocks=3),
        story("short", blocks=2),
    )
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=5)
    placed = {item for page in sequence.pages for item in page.items}
    assert sequence.opening_item == "long", "the premise: the sequence opens on another story"
    assert {"long", "mid"} <= placed, "and every story it names here is one the day places"

    lead = build_intent(day, sequence=sequence, pin=Pin(lead="mid", at=AT)).as_dict()["lead"]

    assert lead["item"] == "mid", "the owner's pin outranks the sequence's page one"
    assert lead["reason"]["code"] == "pinned-by-owner"
    assert lead["overridden"] == {"code": "sequence", "item": "long"}


def test_no_pin_leads_with_the_materials_own_answer():
    """Falsifier 2, the inert direction. A pin that always won would pass the test above."""
    day = two_stories()
    sequence = sequence_with(day, "long")

    without = build_intent(day, sequence=sequence).as_dict()["lead"]
    read_from_nothing = build_intent(day, sequence=sequence, pin=read_pin({})).as_dict()["lead"]

    assert without["item"] == "long", "the sequence's page one, unchanged by this pass"
    assert without["reason"]["code"] == "sequence"
    assert read_from_nothing == without, "a setting with no pin decides nothing and records nothing"


# 3. A pin that cannot be honoured refuses with both names. -----------------------------------


def test_a_pinned_lead_that_cannot_print_refuses_naming_the_pin_and_the_material():
    """Falsifier 3: it refuses, and both names are in the record. No fallback, no quiet hold."""
    day = material(story("big", blocks=400))  # 21 pages of story, 15 pages of room

    with pytest.raises(PinRefused) as refused:
        build_intent(day, pin=Pin(lead="big", at=AT))

    params = refused.value.params
    assert params["pin"] == {"what": "lead", "value": "big", "at": AT}, "the pin names itself"
    held = params["offered"]["held"]
    assert held["reason"]["code"] == "held.needs-block", "what the material offered instead"
    cost = held["reason"]["params"]
    assert cost["pages"] > cost["remaining"], "the cost it needed, against the room the edition had"
    assert cost["remaining"] < cost["budget"], "and the budget it could not reach"
    assert "big" in str(refused.value), "the refusal reads as both names, not as a code"


def test_a_pin_the_material_does_not_carry_refuses_rather_than_being_ignored():
    """A pin naming an absent story is a defect in the setting; it is named, not skipped."""
    day = two_stories()

    with pytest.raises(PinRefused) as refused:
        build_intent(day, pin=Pin(lead="missing", at=AT))

    assert refused.value.params["offered"]["items"] == ["short", "long"]


# 4. A must-print pin prints with a page range, or the plan refuses. ---------------------------


def three_stories() -> dict:
    """Two stories fit and the third is held, so a reservation can be observed against a fact."""
    return material(story("a", blocks=110), story("b", blocks=100), story("c", blocks=90))


def test_a_must_print_story_prints_with_a_page_range_and_records_the_pin():
    """Falsifier 4: reserved before the material fills, and the record is on the page it decided."""
    day = three_stories()
    without = build_intent(day)
    assert "c" not in {page.item for page in without.pages}, "c is the story the room cannot take"

    contract = build_intent(day, pin=Pin(must_print=("c",), at=AT))
    pages = [page for page in contract.pages if page.item == "c"]

    assert pages, "the pinned story prints"
    assert any(page.ranges for page in pages), "it prints with a page range, not only a head"
    # Every pin the story's pages state, without asking which page its head printed on: the
    # producer may print the head on the sheet before (TASK-DK0341).
    assert [reason.as_dict() for page in pages for reason in page.pins] == [
        {
            "kind": "owner",
            "code": "pinned-by-owner",
            "params": {"what": "must-print", "value": "c", "at": AT},
        }
    ], "the pin is bound to the page that prints the story it decided prints"
    assert "c" in {
        page["item"] for page in surface_plan(contract)["pages"] if page.get("pins")
    }, "and the plan a reader draws states it"


def test_a_must_print_story_that_cannot_print_refuses_instead_of_being_held():
    """Falsifier 4's other branch: no page range, so no paper."""
    day = material(story("a", blocks=110), story("b", blocks=400))

    with pytest.raises(PinRefused) as refused:
        build_intent(day, pin=Pin(must_print=("b",), at=AT))

    assert refused.value.params["pin"]["what"] == "must-print"
    assert refused.value.params["offered"]["printed"] == ["a"]


# 5. No pin, no record: the inert case, proved by digest. --------------------------------------


def test_no_pin_records_nothing_and_the_contract_digest_is_unchanged():
    """Falsifier 5. Comparing the fields a pin *might* set is a hope; a whole digest is the claim.

    The repo's whole-record golden is `test_composition_lead.NO_SEQUENCE`, and it is not re-pinned
    here: it moves with work this task does not own. This compares two *independent* inputs — no
    pin at all, and a setting that exists but names nothing — over the whole record, and states the
    absence of the code and of the field. A `pinned-by-owner` that records "nothing" fails, and so
    does any field the pin adds to a no-pin edition.
    """
    day = two_stories()

    record = build_intent(day).as_dict()
    inert = build_intent(day, pin=read_pin({"name": "a paper", "pin": {"at": AT}})).as_dict()
    named = build_intent(day, pin=Pin(at=AT)).as_dict()

    text = json.dumps(record)
    assert "pinned-by-owner" not in text, "no pin appears in a paper without one"
    assert '"pins"' not in text, "and no page carries a pin field it did not earn"
    assert digest(inert) == digest(record), "a setting that carries no pin decides nothing"
    assert digest(named) == digest(record), "a pin that names no story decides nothing"


# 6. The archive replays it: `at` and the value are in the frozen plan. ------------------------


def test_the_frozen_plan_renders_the_pinned_lead_without_reading_the_setting():
    """Falsifier 6: the plan is the record. A reader holding it needs no settings at all."""
    day = two_stories()

    frozen = json.loads(json.dumps(surface_plan(build_intent(day, pin=Pin(lead="short", at=AT)))))

    assert frozen["lead"]["item"] == "short"
    assert frozen["lead"]["reason"]["params"]["at"] == AT, "the edition the pin decided"
    assert frozen["pages"][0]["item"] == "short", "and the page that opens the paper prints it"
    assert frozen["material_sha256"], "the plan states the material it was cut from"


# The setting's shape: read once, refused at the door when it cannot be replayed. --------------


def test_the_edition_a_pin_decided_is_the_composers_not_the_settings():
    """`at` is bound to the compose attempt (`TASK-DK0334`): the setting does not write it.

    A free string in a setting is not an edition. The surface accepts a pin without one; the
    composer fills it from the attempt it is about to write, and the contract refuses a pin that
    reaches it unbound rather than recording a decision that names no paper.
    """
    assert read_pin({"pin": {"lead": "item-a"}}) == Pin(lead="item-a", at="")

    with pytest.raises(ContractError, match="at"):
        build_intent(
            material(story("short", blocks=4), story("long", blocks=20)),
            pin=Pin(lead="short", at=""),
        )


def test_the_setting_carries_the_pin_under_its_own_key():
    """`read_pin` takes the paper's settings and finds the pin; nothing is inferred from them."""
    assert read_pin({"name": "a paper", "sections": [], "pin": {"lead": "s", "at": AT}}) == Pin(
        lead="s", at=AT
    )
    assert read_pin({"name": "a paper", "lead": "s", "at": AT}) is None, (
        "a settings mapping with no `pin` key carries no pin, whatever else it says"
    )


# The write path: a pin a save accepts is a pin the composer can honour. ----------------------


def paper_layout(**extra: object) -> dict:
    """A schema-3 layout the validator accepts, with `extra` added to it."""
    return {
        "schema": 3,
        "name": "a paper",
        "sections": [{"key": "latest", "title": "Latest", "pages": "dynamic"}],
        **extra,
    }


def test_the_settings_surface_accepts_the_pin_its_reader_expects():
    """One author of the shape: `validate_layout` asks `read_pin`, so a save and a plan agree."""
    validate_layout(paper_layout(pin={"lead": "item-a", "must_print": ["item-b"], "at": "e-1"}))
    validate_layout(paper_layout(pin={"at": "e-1"}))  # a pin that names nothing is no pin
    validate_layout(paper_layout())


def test_a_pin_the_composer_could_not_replay_is_refused_by_the_save():
    """Failure class 8 (stale record) at the surface: no `at`, an unknown key, a stray type."""
    for bad in (
        {"lead": "item-a", "why": "because"},  # a key no reader honours
        {"must_print": "item-a"},  # a story list, not a story
        {"lead": 7},  # an id, not a number
        {"lead": "item-a", "version": []},  # the version the reader saw is an id
    ):
        with pytest.raises(InvalidLayoutError) as refused:
            validate_layout(paper_layout(pin=bad))
        assert refused.value.errors[0]["field"].startswith("pin"), bad


# The pin names the item, and a newer version is a record, not a refusal (DK0334). -----------


def itemised(ident: str, *, version: str, blocks: int) -> dict:
    """A story as the composer hands it over: the item's id beside the version the pool holds."""
    row = story(ident, blocks=blocks)
    return {**row, "id": version, "item_id": ident}


def test_a_pin_that_names_an_item_prints_the_version_the_pool_holds_and_states_the_drift():
    """Version drift: the item is honoured, `pin.version-newer` says what changed, no refusal."""
    day = material(
        itemised("story-a", version="a-v2", blocks=4),
        itemised("story-b", version="b-v1", blocks=20),
    )

    contract = build_intent(day, pin=Pin(lead="story-a", version="a-v1", at="1@2026-11-11"))

    assert contract.lead.item == "a-v2", "the current version prints: there is no exact mode"
    drift = [row for row in contract.findings if row.code == "pin.version-newer"]
    assert [dict(row.params) for row in drift] == [
        {
            "item": "story-a",
            "title": "Story story-a",
            "source": "A Source",
            "pinned": "a-v1",
            "available": "a-v2",
        }
    ]
    assert contract.lead.reason.params["at"] == "1@2026-11-11"


def test_a_pin_by_item_with_no_drift_records_no_version_record():
    """Agreement is not news: the same version pinned and printed claims nothing extra."""
    day = material(
        itemised("story-a", version="a-v1", blocks=4),
        itemised("story-b", version="b-v1", blocks=20),
    )

    contract = build_intent(day, pin=Pin(lead="story-a", version="a-v1", at="1@2026-11-11"))

    assert contract.lead.item == "a-v1"
    assert [row.code for row in contract.findings if row.code.startswith("pin.")] == []


# A malformed pin fails at save, and absent is not malformed (DK0335). ---------------------


def test_every_one_of_the_reviewers_three_cases_is_refused_at_save_with_key_and_value():
    """Falsifier 1: the table from the review, through the real validator.

    Each case names the key and the value it was given, so a form can mark the field. None of them
    may be read as "no pin": a typo that silently becomes a missing pin is the defect, not the
    symptom.
    """
    for bad, key in (
        ("yes", "pin"),  # a pin that is a string
        ({"leadx": "item-a"}, "pin.leadx"),  # a key no reader honours
        ({"must_print": [None, 7], "at": "today"}, "pin.must_print"),  # ids are strings
    ):
        with pytest.raises(InvalidLayoutError) as refused:
            validate_layout(paper_layout(pin=bad))
        [only] = refused.value.errors
        assert only["field"] == key, (bad, only)
        assert only["code"] == "bad_value"


def test_a_malformed_pin_names_the_value_it_was_given():
    """The message a reader meets: the key, and the thing they actually typed."""
    with pytest.raises(InvalidLayoutError) as refused:
        validate_layout(paper_layout(pin={"must_print": [None, 7], "at": "today"}))

    detail = refused.value.errors[0]["detail"]
    assert "pin.must_print" in detail
    assert "None" in detail, "the first bad entry is named as it was supplied"


def test_absent_is_not_malformed():
    """`None` and `{}` are "no pin". Anything else that looks like one is refused above."""
    validate_layout(paper_layout())
    validate_layout(paper_layout(pin=None))
    validate_layout(paper_layout(pin={}))
    assert read_pin({"pin": None}) is None
    assert read_pin({"pin": {}}) is None


def test_every_refusal_names_the_story_by_title_and_source_beside_its_id():
    """Falsifier 3: `pin-refused` and `pin.version-newer` both carry all three."""
    day = material(
        itemised("story-a", version="a-v2", blocks=4),
        itemised("story-b", version="b-v1", blocks=20),
    )
    contract = build_intent(day, pin=Pin(lead="story-a", version="a-v1", at="1@2026-11-11"))

    drift = [dict(row.params) for row in contract.findings if row.code == "pin.version-newer"]
    assert drift == [
        {
            "item": "story-a",
            "title": "Story story-a",
            "source": "A Source",
            "pinned": "a-v1",
            "available": "a-v2",
        }
    ]

    with pytest.raises(PinRefused) as refused:
        build_intent(
            material(itemised("story-a", version="a-v2", blocks=4)),
            pin=Pin(must_print=("911-not-today",), at="1@2026-11-11"),
        )
    assert refused.value.story == {"id": "911-not-today", "title": None, "source": None}, (
        "a story the material does not carry says so, and still carries the three keys"
    )
    assert "does not carry" in str(refused.value)
