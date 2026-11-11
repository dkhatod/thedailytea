"""A page earns its role from the material, before a single row is placed.
`docs/paper-stance-build.md` §3 and ADR-0071 §2-§3: the sequence is a decision, not a packing
result, and the decision is a bounded search, not a greedy pass. This file holds the pass to the
rules it must keep and to the three checks it cannot grade itself.
1. **The rules.** A role the stance refuses is never chosen. A role whose requirement the
   material cannot meet is refused *by name* — with what it wanted and what the material
   lacked — and never silently downgraded. Two gestures are never adjacent. A `turn` sits
   between page two and the second-to-last page and is spent at most once, as is a
   `photo_essay`. The gesture budget is the stance's, for the edition's length.
2. **The tie-break.** Two roles that are equally feasible are separated by the declared order,
   and a one-line weight change moves the same decision the other way. The winner is explained,
   not merely observed — a search whose output cannot be argued with is a scorer, not a decision.
3. **The outside judge.** Fifty generated profiles break no rule; the same (profiles, stance)
   always gives the same sequence; and the paginator still fits every page of its own contract,
   so a role decision cannot smuggle in an overflow.
Nothing here reads a row, a height or a picture's pixels: the pass is above the paginator, and a
test that measured a page would be testing the wrong module.
"""
from __future__ import annotations

import json
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from app.composition.intent.contract import MIN_PAGE_BLOCKS, build_intent, check_contract
from app.composition.intent.pages import (
    EARNED,
    MAX_ITEMS_PER_PAGE,
    MIN_ITEMS_PER_PAGE,
    POINTS,
    REFUSED,
    ROLE_ORDER,
    ROLES,
    SEQUENCE_CODES,
    PageSequence,
    SequenceError,
    earned,
    pages_for,
    plan_sequence,
)
from app.composition.intent.profile import (
    Figure,
    MaterialProfile,
    Picture,
    Quotation,
    profile_material,
)
from app.composition.page_bounds import EDITION_PAGES_MAX
from app.composition.stance import ARCHETYPES, DEVICES, STANCE_DIR, Stance, load_stance

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")
FIELD_NOTES = load_stance(STANCE_DIR / "field-notes.toml")
GUARANTEED = frozenset(DEVICES)
#: The two gesture pages ADR-0071 §2 allows once per edition, plus the page that spends attention.
GESTURE_ROLES = frozenset({"feature", "turn", "photo_essay"})
FIXTURE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"
MASK = 0xFFFFFFFFFFFFFFFF


# --- Material and stances, built here so no test needs a frozen snapshot ---------------
def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def item(ident: str, *, blocks: int, kind: str = "article") -> dict:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": kind,
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a paragraph of prose.")
            for n in range(blocks)
        ],
    }


def built(*items: dict) -> dict[str, MaterialProfile]:
    material = {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}
    return profile_material(material)


def picture(index: int) -> Picture:
    return Picture(
        block=None,
        url=f"https://example.invalid/p{index}.jpg",
        aspect=1.5,
        aspect_source="metadata",
        caption=None,
        plate=True,
    )


def quotation() -> Quotation:
    text = "The room held forty one people and one white egret."
    return Quotation(text=text, block=0, start=0, end=len(text))


def figure() -> Figure:
    clause = "The room held 41 people."
    return Figure(
        value="41",
        clause=clause,
        block=0,
        start=14,
        end=16,
        clause_start=0,
        clause_end=len(clause),
        salience="count",
    )


def with_pictures(profile: MaterialProfile, count: int) -> MaterialProfile:
    return replace(profile, printable_pictures=tuple(picture(n) for n in range(count)))


def with_quote(profile: MaterialProfile) -> MaterialProfile:
    return replace(profile, quotation=quotation())


def quoted(*items: dict) -> dict[str, MaterialProfile]:
    """A day where every story states one sentence a page could pull."""
    return {key: with_quote(row) for key, row in built(*items).items()}


def decked(*items: dict) -> dict[str, MaterialProfile]:
    """A day of stories under decks: a line to set at 112px, and nothing to pull or plate."""
    return {key: replace(row, deck="Two clocks, one right") for key, row in built(*items).items()}


def wide(stance: Stance = BROADSIDE, **changes) -> Stance:
    """Every archetype allowed, so a test can ask for a role the shipped stances exclude."""
    return replace(stance, pages=tuple(ARCHETYPES), **changes)


# --- The rules --------------------------------------------------------------------------
def test_a_page_states_what_it_is_for_and_its_reason_is_structured() -> None:
    """A page without a reason is a packing result. Every page carries one, as data."""
    plan = plan_sequence(built(*[item(f"s{n}", blocks=12) for n in range(3)]), wide(), pages=3)
    assert [page.role for page in plan.pages] == ["front", plan.pages[1].role, "close"]
    for page in plan.pages:
        reason = page.reason.as_dict()
        assert reason["kind"] == "page"
        assert reason["code"] in {EARNED, REFUSED}
        assert reason["params"]["role"] == page.role
        assert "items" in reason["params"]


def test_the_pages_are_numbered_from_one_without_a_gap() -> None:
    """A folio is a count of prints: a gap in the plan is a page nobody can cite."""
    plan = plan_sequence(built(*[item(f"s{n}", blocks=10) for n in range(4)]), wide(), pages=4)
    assert [page.number for page in plan.pages] == list(range(1, len(plan.pages) + 1))


def test_a_role_the_stance_refuses_is_never_chosen() -> None:
    """Broadside prints no pictures, so a photo essay is a page its voice cannot draw."""
    material = built(item("pictures", blocks=6))
    material["pictures"] = with_pictures(material["pictures"], 4)
    stance = wide(refuses=("photo_essay",), devices=GUARANTEED)
    assert stance.permits("photo_essay"), "the device is on; the stance still refuses the page"
    plan = plan_sequence(material, stance, pages=3)
    assert all(page.role != "photo_essay" for page in plan.pages)
    assert all(reason.params["role"] != "photo_essay" for reason in plan.refusals), (
        "a stance refusal is the stance's word, not a claim about the material"
    )


def test_a_stance_only_offers_the_pages_it_allows() -> None:
    """`[pages] allowed` is the voice's list. A page it never lists cannot be emitted."""
    material = built(*[item(f"s{n}", blocks=12) for n in range(4)])
    plan = plan_sequence(material, BROADSIDE, pages=4)
    allowed = set(BROADSIDE.pages) | {"turn"}
    assert {page.role for page in plan.pages} <= allowed
    assert "feature" not in {page.role for page in plan.pages}


def test_a_role_the_material_cannot_meet_is_refused_by_name() -> None:
    """The refusal is legible to the critic: what it wanted, and what the material lacked."""
    material = built(*[item(f"b{n}", blocks=3) for n in range(5)])
    plan = plan_sequence(material, wide(devices=frozenset()), pages=3)
    by_role = {reason.params["role"]: reason for reason in plan.refusals}
    assert "feature" in by_role, "five short items cannot make a feature, and the plan says so"
    refusal = by_role["feature"]
    assert refusal.kind == "page"
    assert refusal.code == REFUSED
    wanted = refusal.params["wanted"]
    lacked = refusal.params["lacked"]
    assert set(lacked) <= set(wanted), "a refusal names only what it asked for"
    assert wanted["blocks"] > lacked["blocks"], "the bar and the shortfall are both numbers"
    assert lacked["blocks"] == 3, "the shortfall is the material's own count, not a guess"
    assert lacked["plate_or_quote"] is False
    assert all(page.role != "feature" for page in plan.pages)


def test_a_feasible_role_that_was_not_chosen_is_not_reported_as_refused() -> None:
    """Refused means the material could not meet it. Not chosen means it could."""
    material = quoted(*[item(f"s{n}", blocks=12) for n in range(3)])
    stance = wide(devices=frozenset())
    plan = plan_sequence(material, stance, pages=2)
    chosen = {page.role for page in plan.pages}
    refused = {reason.params["role"] for reason in plan.refusals}
    assert not chosen & refused, "a page cannot be both chosen and refused"
    assert earned("turn", tuple(material.values()), stance) is None, "the turn is feasible here"
    assert "turn" not in refused, "a feasible role that lost is not refused"
    assert "turn" not in chosen, "two pages, and the second is the back page"
    for reason in plan.refusals:
        assert earned(str(reason.params["role"]), tuple(material.values()), stance) is not None


def test_no_two_gestures_are_adjacent() -> None:
    """One loud page next to another is noise: the budget is spent with a quiet page between."""
    material = built(*[item(f"s{n}", blocks=18) for n in range(5)])
    material = {key: with_quote(with_pictures(profile, 2)) for key, profile in material.items()}
    plan = plan_sequence(material, wide(devices=GUARANTEED), pages=6)
    gestures = [page.number for page in plan.pages if page.role in GESTURE_ROLES]
    assert gestures, "the material earns a gesture, or this test proves nothing"
    assert all(b - a > 1 for a, b in pairwise(gestures)), gestures


def test_the_turn_sits_between_page_two_and_the_second_to_last() -> None:
    """A turn on page one turns nothing; a turn on the last page has nothing to turn into.

    The day a turn is for is the day a page has a line to set **across both columns**: TASK-DK0320
    made the device the rule, so this material is quoted (a pull quote spans the body) rather than
    decked — a deck is a title line, not a device, and the turn's own ask now refuses one without
    it.
    """
    material = quoted(*[item(f"s{n}", blocks=18) for n in range(5)])
    stance = wide(devices=frozenset({"band", "placard_index", "statistic"}))
    seen: list[int] = []
    for pages in range(3, 7):
        plan = plan_sequence(material, stance, pages=pages)
        turns = [page.number for page in plan.pages if page.role == "turn"]
        assert len(turns) <= 1, "one turn an edition"
        for number in turns:
            assert 2 <= number <= len(plan.pages) - 1, (pages, turns)
        seen.extend(turns)
    assert seen, "the material earns a turn, or the boundary proves nothing"


def test_a_two_page_edition_has_no_room_for_a_turn() -> None:
    """The boundary, stated as a case: with two pages the rule admits no position at all."""
    material = quoted(*[item(f"s{n}", blocks=18) for n in range(2)])
    plan = plan_sequence(material, wide(devices=GUARANTEED), pages=2)
    assert [page.role for page in plan.pages] == ["front", "close"]


def test_a_photo_essay_is_spent_at_most_once() -> None:
    material = built(*[item(f"s{n}", blocks=14) for n in range(4)])
    material = {key: with_pictures(profile, 4) for key, profile in material.items()}
    stance = wide(devices=GUARANTEED, refuses=())
    plan = plan_sequence(material, stance, pages=5)
    assert [page.role for page in plan.pages].count("photo_essay") <= 1


def test_the_gesture_budget_is_the_stance_budget_for_the_length() -> None:
    """Scarcity is the stance's word: a different file buys a different number of loud pages."""
    material = quoted(*[item(f"s{n}", blocks=18) for n in range(6)])
    for stance in (BROADSIDE, FIELD_NOTES, wide(devices=GUARANTEED)):
        for pages in (3, 6, 7, 9):
            plan = plan_sequence(material, stance, pages=pages)
            assert plan.budget == stance.air.gestures(pages)
            spent = sum(1 for page in plan.pages if page.role in GESTURE_ROLES)
            assert spent <= plan.budget, (stance.name, pages, spent, plan.budget)
    assert FIELD_NOTES.air.gestures(7) != BROADSIDE.air.gestures(7), (
        "the test would pass on a constant budget; the two stances must disagree"
    )


def test_close_is_the_last_page_and_appears_once() -> None:
    """The back page is where the edition says what it spent. It cannot be in the middle."""
    plan = plan_sequence(built(*[item(f"s{n}", blocks=12) for n in range(3)]), wide(), pages=3)
    roles = [page.role for page in plan.pages]
    assert roles.count("close") == 1
    assert roles[-1] == "close"
    single = plan_sequence(built(item("one", blocks=12)), wide(), pages=1)
    assert [page.role for page in single.pages] == ["front"], "a one-page paper has no back page"


def test_a_page_takes_between_one_and_three_items() -> None:
    """The build spec's move: the next page takes the first one to three items that fit it."""
    plan = plan_sequence(built(*[item(f"b{n}", blocks=2) for n in range(9)]), wide(), pages=3)
    for page in plan.pages:
        assert MIN_ITEMS_PER_PAGE <= len(page.items) <= MAX_ITEMS_PER_PAGE or page.role == "close"


def test_a_thin_material_earns_its_front_and_refuses_the_rest() -> None:
    """A two-block item is one front page: page one says so, and what it lacked is recorded.

    **The front is a position, not a material claim (TASK-DK0347).** This used to read
    `['briefs', 'close']` with the front refused by name: a two-block day has no eight-block story,
    so the search would not open a front and page one carried a brief. Page one is the paper's front
    whether or not the day earns one — `archetypes.revalidate` already ruled that a front holding
    seven blocks instead of eight is still page one — and the ask it fell short of is on the page's
    own reason, so the record survives without a role both printed and refused.

    **The allowance is arithmetic about the blocks.** Two blocks earn `budget = ceil(2/8) = 1`
    sheet; the index and the close are reserved out of it and the floor is the smallest edition, so
    the plan is given two content sheets plus the close it states. One story uses one of them.
    """
    material = built(item("thin", blocks=2))
    plan = plan_sequence(material, BROADSIDE)
    assert [page.role for page in plan.pages] == ["front", "close"]
    assert plan.pages[0].items == ("thin",)
    assert plan.pages[0].reason.params["short"] == ["blocks"], "it says what the day lacked"
    assert "front" not in {reason.params["role"] for reason in plan.refusals}, (
        "a front the plan prints is not also a role it refused"
    )
    assert {reason.params["role"] for reason in plan.refusals} >= {"reading"}


# --- The tie-break, which is what makes the search a decision and not a score ---------------
def test_page_one_is_the_front_even_when_no_story_earns_one() -> None:
    """The opposite of the rule this replaces: a day of five briefs opens on its front page.

    "With no eight-block story the front is refused, and page one earns what the day has" let a
    paper open on a briefs sheet and put its front on page **two**, where the plan charged a
    one-column front's room for a reading page's ink — `mixed-day` A4 read 424.6px against
    1324.4px (`TASK-DK0347`). A plan has one front and it is page one; what the day could not earn
    is stated on that page's reason, not as a refusal of a page the plan then prints.
    """
    material = built(*[item(f"b{n}", blocks=2) for n in range(5)])
    plan = plan_sequence(material, wide(devices=frozenset()), pages=3)
    assert plan.pages[0].role == "front", "the paper's first sheet is its front"
    assert plan.pages[0].reason.params["short"] == ["blocks"], "and it says what it lacked"
    assert [page.role for page in plan.pages[1:]] == ["catch-up", "close"], (
        "then the page that catches the rest up: a page of briefs one item each is a catch-up"
    )
    assert not any(page.role == "front" for page in plan.pages[1:]), "one front, on page one"


def test_the_tie_break_decides_when_two_roles_score_the_same() -> None:
    """Two roles, one page, equal points: the declared order decides, and a weight moves it.

    This is the assertion the brief asks for by name. `feature` and `reading` are both feasible
    on this material. With the device bonus at one point they score the same, and `feature` —
    earlier in `ROLE_ORDER` — takes page two. Take the device bonus away and `reading` wins on
    points, not on order. A test of the winner alone would pass on either explanation.
    """
    led = built(item("lead", blocks=20), item("second", blocks=20))
    pictured = replace(with_pictures(led["second"], 1), id="second")
    material = {"lead": led["lead"], "second": pictured}
    stance = wide(devices=frozenset({"plate", "picture", "band", "placard_index", "statistic"}))
    page_two = tuple(material.values())[1:]
    assert earned("feature", page_two, stance) is None, "the material must earn both roles"
    assert earned("reading", page_two, stance) is None
    assert earned("turn", page_two, stance) is not None, "a turn would be a third explanation"
    tied = plan_sequence(material, stance, pages=3)
    assert tied.pages[1].role == "feature", "at equal points the earlier role in the order wins"
    assert ROLE_ORDER.index("feature") < ROLE_ORDER.index("reading"), "the order the rule reads"
    # A feature scores its device where a reading page scores its quietness; both are one point,
    # so the tie is a tie and only the order separates them.
    assert tied.pages[1].score == POINTS["variety"] + POINTS["devices"]
    assert POINTS["devices"] == POINTS["quiet"], "the premise of the tie, stated"
    moved = plan_sequence(material, stance, pages=3, weights={**POINTS, "devices": 0})
    assert moved.pages[1].role == "reading", "one weight, one decision, the other way"
    assert len(moved.pages) == len(tied.pages), "the weight moved a role, not the paper's length"


def test_an_unknown_weight_is_refused_by_name() -> None:
    """A typo must not pass as a default: the terms are a closed set, like a stance's keys."""
    material = built(item("one", blocks=12))
    with pytest.raises(SequenceError) as refused:
        plan_sequence(material, BROADSIDE, pages=1, weights={**POINTS, "quiett": 1})
    assert refused.value.reason["code"] == "unknown-term"
    assert refused.value.code in SEQUENCE_CODES, "a refusal names a code the pass declares"
    assert "quiett" in str(refused.value.reason["params"])


def test_more_pages_than_the_edition_ceiling_is_refused() -> None:
    material = built(item("one", blocks=12))
    for pages in (0, EDITION_PAGES_MAX + 1):
        with pytest.raises(SequenceError) as refused:
            plan_sequence(material, BROADSIDE, pages=pages)
        assert refused.value.reason["code"] == "page-count"
        assert refused.value.code in SEQUENCE_CODES


# --- The outside judge ---------------------------------------------------------------------
def _mix(value: int) -> int:
    """A deterministic 64-bit mix, so fifty profiles are reproducible without a PRNG."""
    value = (value + 0x9E3779B97F4A7C15) & MASK
    value ^= value >> 30
    value = (value * 0xBF58476D1CE4E5B9) & MASK
    value ^= value >> 27
    value = (value * 0x94D049BB133111EB) & MASK
    return value ^ (value >> 31)


def _between(seed: int, low: int, high: int) -> int:
    return low + _mix(seed) % (high - low + 1)


KINDS = ("article", "video", "album", "podcast", "newsletter")


def generated(seed: int) -> dict[str, MaterialProfile]:
    """One material, made by arithmetic rather than by a PRNG: the same fifty every run."""
    items = [
        item(
            f"g{seed}-{index}",
            blocks=_between(seed * 101 + index * 17, 1, 30),
            kind=KINDS[_between(seed * 101 + index * 17 + 3, 0, len(KINDS) - 1)],
        )
        for index in range(_between(seed * 13 + 1, 1, 8))
    ]
    made = built(*items)
    out: dict[str, MaterialProfile] = {}
    for index, (key, profile) in enumerate(made.items()):
        spot = seed * 7 + index * 31
        profile = with_pictures(profile, _between(spot, 0, 4))
        if _between(spot + 5, 0, 1):
            profile = with_quote(profile)
        if _between(spot + 9, 0, 1):
            profile = replace(profile, figures=(figure(),))
        out[key] = profile
    return out


def test_fifty_profiles_never_break_a_rule() -> None:
    """The invariant, over material no one wrote for the test: no sequence breaks a rule."""
    stances = (BROADSIDE, FIELD_NOTES, wide(), wide(devices=GUARANTEED))
    for seed in range(50):
        material = generated(seed)
        stance = stances[seed % len(stances)]
        plan = plan_sequence(material, stance)
        printable = [key for key, row in material.items() if row.refusal is None]
        numbers = [page.number for page in plan.pages]
        assert numbers == list(range(1, len(plan.pages) + 1)), (seed, numbers)
        assert len(plan.pages) <= pages_for(material), seed
        gestures = [page for page in plan.pages if page.role in GESTURE_ROLES]
        assert len(gestures) <= plan.budget, (seed, len(gestures), plan.budget)
        assert all(b.number - a.number > 1 for a, b in pairwise(gestures)), seed
        assert sum(1 for page in gestures if page.role == "turn") <= 1, seed
        assert sum(1 for page in gestures if page.role == "photo_essay") <= 1, seed
        for page in plan.pages:
            assert page.role in ROLES, (seed, page.role)
            if page.role not in {"front", "close", "turn", "photo_essay"}:
                assert page.role in stance.pages, (seed, stance.name, page.role)
            assert page.role not in stance.refuses, (seed, stance.name, page.role)
            if page.role == "turn":
                assert 2 <= page.number <= len(plan.pages) - 1, (seed, page.number)
        placed = [ident for page in plan.pages for ident in page.items]
        assert sorted(placed + list(plan.unplaced)) == sorted(printable), seed
        assert len(placed) == len(set(placed)), "an item prints once, not twice"
        chosen = {page.role for page in plan.pages}
        for reason in plan.refusals:
            assert reason.params["role"] not in chosen, (seed, reason.params["role"])


def test_the_same_material_and_stance_give_the_same_sequence() -> None:
    """Reproducible from (profile, stance, settings), or the paper is not a decision."""
    for seed in (0, 7, 23):
        material = generated(seed)
        first = plan_sequence(material, wide(devices=GUARANTEED), pages=5)
        second = plan_sequence(material, wide(devices=GUARANTEED), pages=5)
        third = plan_sequence(dict(material), wide(devices=GUARANTEED), pages=5)
        assert first.as_dict() == second.as_dict() == third.as_dict()
        assert isinstance(first, PageSequence)
        assert first.budget == wide(devices=GUARANTEED).air.gestures(5)


def test_the_paginator_still_fits_every_page_under_a_plan() -> None:
    """The outside judge: the plan asks for no more pages than the paginator printed, and every
    page the paginator printed fits its box. A role decision cannot smuggle in an overflow."""
    material = json.loads(FIXTURE.read_text(encoding="utf-8"))
    contract = build_intent(material)
    plan = plan_sequence(profile_material(material), BROADSIDE, pages=len(contract.pages))
    assert all(page.fits for page in contract.pages), [page.overflow_px for page in contract.pages]
    assert check_contract(contract, material) == [], "the witness still holds while a plan exists"
    assert len(plan.pages) <= len(contract.pages)
    ids = {str(row.get("id")) for row in material["items"]}
    for page in plan.pages:
        assert page.role in ROLES
        assert set(page.items) <= ids
        assert page.role not in BROADSIDE.refuses


# --- The reviewer's five, each with its reproduction -----------------------------------------
def test_a_close_ends_the_edition_and_is_placed_once() -> None:
    """A back page is terminal: the search stops there, whatever allowance is left."""
    day = built(item("long", blocks=80))
    plan = plan_sequence(day, wide(), pages=6)
    roles = [page.role for page in plan.pages]
    assert roles.count("close") == 1, roles
    assert roles[-1] == "close", roles


def test_a_briefs_page_is_judged_on_the_items_it_takes() -> None:
    """A five-item rule for a page that takes three is a false reason, and a digest behind the
    first item is not the page's material."""
    day = built(item("long", blocks=12), *[item(f"b{n}", blocks=2) for n in range(5)])
    plan = plan_sequence(day, wide(devices=frozenset()), pages=4)
    for page in plan.pages:
        if page.role == "briefs":
            assert all(day[ident].blocks < MIN_PAGE_BLOCKS for ident in page.items), page.items
    only_digest = built(item("story", blocks=2), item("gate", blocks=2))
    digest_row = only_digest["gate"]
    only_digest["gate"] = replace(
        digest_row, shape=replace(digest_row.shape, kind="digest")
    )
    behind = plan_sequence(only_digest, wide(devices=frozenset()), pages=2)
    for page in behind.pages:
        if page.role == "briefs":
            assert "gate" in page.items, "a digest behind the page is not the page's material"


def test_a_stance_that_refuses_front_and_close_gets_neither() -> None:
    """`refuses` applies to every role: a page inserted by the search does not outrank it."""
    day = built(*[item(f"s{n}", blocks=2) for n in range(6)])
    stance = wide(devices=frozenset(), refuses=("front", "close"))
    plan = plan_sequence(day, stance, pages=4)
    assert all(page.role not in {"front", "close"} for page in plan.pages), [
        page.role for page in plan.pages
    ]


def test_a_refused_item_is_accounted_for_beside_the_unplaced_ones() -> None:
    """`plan_sequence` may not drop an item: every input id is placed, unplaced, or refused."""
    day = built(item("lead", blocks=12), {"id": "empty", "title": "Nothing", "body": []})
    plan = plan_sequence(day, wide(devices=frozenset()), pages=2)
    placed = [ident for page in plan.pages for ident in page.items]
    accounted = placed + list(plan.unplaced) + [row.params["item"] for row in plan.refused_items]
    assert sorted(accounted) == ["empty", "lead"], accounted
    assert [row.code for row in plan.refused_items] == ["nothing-to-print"]


def test_the_gesture_budget_follows_the_edition_and_not_the_allowance() -> None:
    """A six-page paper may not spend a seven-page budget: the length is the plan's own."""
    day = built(*[item(f"s{n}", blocks=2) for n in range(5)])
    stance = wide(devices=frozenset({"band"}), refuses=())
    for pages in (7, 9, 12):
        plan = plan_sequence(day, stance, pages=pages)
        length = len(plan.pages)
        assert plan.gestures <= stance.air.gestures(length), (pages, length, plan.gestures)
