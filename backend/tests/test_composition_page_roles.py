"""The page's material decides its role: the sequence proposes, the paginator revalidates.

`harness-local/answers.md` Q90 §1, `docs/paper-stance-build.md` §3, ADR-0071 §2-§3. The sequence
pass (`intent/pages.py`) proposes a role **per unit of material**. This file holds the boundary
that makes the proposal authoritative, and the three editions the reviewer asked for as the
boundary's own falsifiers:

**(a)** one long article spanning several pages — the continuation pages are `reading`, not the
label the sequence gave the item;
**(b)** a long lead followed by a distinct second story — the second story's page carries its own
role, never the lead's;
**(c)** a brief-heavy day filling several pages — every page's role, item identity and reserve
describe the same material.

Plus the rule that makes the fallback legible: a proposal the page's own material cannot carry
becomes `reading` and records `page.refused` with what it wanted and what this page had. And the
reserve, which is what "composed for its job" means: a feature page holds fewer rows than a
reading page before a single row is placed.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.composition.intent import furniture
from app.composition.intent.archetypes import (
    FEATURE_ITEM_BLOCKS,
    FRONT,
    READING,
    REFUSED,
    ask,
    page_blocks,
    page_material,
    revalidate,
)
from app.composition.intent.contract import build_intent, check_contract
from app.composition.intent.furniture import page_role
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.pages import plan_sequence
from app.composition.intent.plan import surface_plan
from app.composition.intent.profile import profile_material
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")
#: Every archetype, and the devices a text day owns. No pull quote: with one, a `reading` page
#: would earn a device point and outrank the feature some of these days need.
FEATURE_DAY = replace(
    BROADSIDE,
    pages=tuple(ARCHETYPES),
    devices=frozenset({"band", "placard_index", "statistic", "picture", "plate"}),
)
#: The same day, with the pull quote permitted: the falsifier's first half carries a picture **and**
#: a quotable sentence, so neither half of `plate_or_quote` may be the one that saves the page.
QUOTE_DAY = replace(FEATURE_DAY, devices=FEATURE_DAY.devices | {"pull_quote"})


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def story(ident: str, *, blocks: int, pictures: int = 0) -> dict:
    """A story, and the pictures it states. A picture lives in the material, not in a fixture
    profile: the contract profiles the material itself (Q85)."""
    body = [
        paragraph(f"Block {n} of {ident}, long enough to be a paragraph of prose.")
        for n in range(blocks)
    ]
    body.extend(
        {"kind": "image", "url": f"https://example.invalid/{ident}-{index}.jpg"}
        for index in range(pictures)
    )
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": body,
    }


def material(*items: dict) -> dict:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


# --- (a) one long article spanning several pages ---------------------------------------------
def test_a_long_article_reads_on_its_continuation_pages() -> None:
    """The sequence labels the item `front`. Page two prints the same item and reads, because a
    continuation has no proposal of its own (Q90 §1)."""
    day = material(story("long", blocks=60))
    sequence = plan_sequence(profile_material(day), BROADSIDE, pages=3)
    assert next(page.role for page in sequence.pages) == FRONT
    contract = build_intent(day, sequence=sequence)
    assert len(contract.pages) > 2, "the story must span pages, or the boundary proves nothing"
    # The edition's own two sheets close it: the index that says what is inside, then the close
    # (TASK-DK0340). Every page between them reads: a continuation has no proposal of its own.
    # No index sheet: one piece is not a map (ADR-0047), so the plan does not append one
    # (`TASK-DK0347`). The close is the last sheet.
    expected = [FRONT] + [READING] * (len(contract.pages) - 2) + ["close"]
    assert [page.role for page in contract.pages] == expected
    assert all(page.refused is None for page in contract.pages)


# --- (b) a long lead and a distinct second story ---------------------------------------------
def test_a_second_story_is_judged_on_its_own_page_not_the_lead_s() -> None:
    """The lead's picture is on page one; the second story's page has none, and a page asked for
    `feature` on the lead's material is the mislabel Q90 stopped."""
    day = material(story("lead", blocks=30, pictures=1), story("second", blocks=12))
    profiles = profile_material(day)
    second_blocks = range(1, 13)
    second = page_material(
        profiles["second"],
        day["items"][1]["body"],
        ((second_blocks.start, second_blocks.stop),),
        items=("second",),
    )
    lead = page_material(
        profiles["lead"], day["items"][0]["body"], ((0, 31),), items=("lead",)
    )
    assert revalidate("feature", lead, FEATURE_DAY)[0] == "feature", "the lead's picture earns it"
    role, refused = revalidate("feature", second, FEATURE_DAY)
    assert role == READING and refused is not None, "the second story has no picture"
    assert refused.code == REFUSED
    assert refused.params["role"] == "feature"
    assert refused.params["lacked"]["plate_or_quote"] is False


# --- (c) a brief-heavy day filling several pages -----------------------------------------------
def test_a_brief_heavy_day_gives_each_page_its_own_material() -> None:
    """Every page's role, item identity and reserve describe the same material."""
    day = material(*[story(f"b{n}", blocks=2) for n in range(6)])
    profiles = profile_material(day)
    sequence = plan_sequence(profiles, BROADSIDE, pages=3)
    pages = {page.items[0]: page for page in sequence.pages if page.items}
    assert pages, "the day must plan pages, or this proves nothing"
    for ident, page in pages.items():
        scoped = page_material(profiles[ident], day["items"][int(ident[1:])]["body"], ((0, 3),))
        role, refused = revalidate(page.role, scoped, BROADSIDE)
        assert refused is None, (ident, page.role)
        assert role == page.role
        assert scoped.items == (ident,)
    contract = build_intent(day, sequence=sequence)
    assert check_contract(contract, day) == []
    assert all(page.fits for page in contract.pages)


# --- The fallback, and the reserve -------------------------------------------------------------
def test_a_proposal_the_page_cannot_carry_falls_back_with_its_refusal() -> None:
    """The sequence said `feature` for the item page one opens; the page has no picture and no
    sentence to pull, so the page prints as `reading` and says what it lacked."""
    day = material(story("lead", blocks=20), story("rich", blocks=20, pictures=1))
    sequence = plan_sequence(profile_material(day), FEATURE_DAY, pages=2)
    proposed = replace(sequence.pages[0], role="feature")
    contract = build_intent(day, sequence=replace(sequence, pages=(proposed,)))
    page = contract.pages[0]
    assert page.role == READING, "the page falls back to the one that always prints"
    assert page.refused is not None and page.refused.code == REFUSED
    assert page.refused.params["role"] == "feature"
    assert page.refused.params["lacked"]["plate_or_quote"] is False
    assert contract.as_dict()["pages"][0]["refused"]["code"] == REFUSED
    assert page.reason.code != REFUSED, "the page's break reason is not the refusal"


# --- Q98 §3: the revalidation may not inherit an item-wide shape ---------------------------------
def test_the_second_half_of_a_long_story_cannot_carry_the_lead_s_feature() -> None:
    """A page is judged on the material it prints, never on the item's other pages.

    The reviewer's falsifier (Q98 §3): a 60-block story whose first half carries the picture and
    the quotable sentence earns a `feature` **for the item**. The page whose ranges are the second
    half prints neither, so it must not carry `feature`: it reads, and its refusal names the
    picture and the quotation as absent. The page that does print the picture is refused for its
    block count alone — the difference between the two refusals is the re-scoping.
    """
    body = [
        paragraph(f"Block {n} of the long story, long enough to be a paragraph of prose.")
        for n in range(60)
    ]
    body[13] = paragraph(
        "The harbour clock is wrong by eleven minutes every morning, and nobody has been able "
        "to say for certain which of the two the town obeys."
    )
    body[20] = {"kind": "image", "url": "https://example.invalid/long-1.jpg"}
    day = material(
        {
            "id": "long",
            "title": "The long story",
            "source": "A Source",
            "byline": "A Source",
            "deck": "",
            "kind": "article",
            "url": "https://example.invalid/long",
            "body": body,
        }
    )
    profiles = profile_material(day)
    quotation = profiles["long"].quotation
    assert quotation is not None and quotation.block == 13, "the premise needs a quotation"
    assert profiles["long"].printable_pictures, "the premise needs a picture"
    first_half = page_material(profiles["long"], body, ((0, 30),), items=("long",))
    assert revalidate("feature", first_half, QUOTE_DAY) == ("feature", None), (
        "the first half alone must earn the feature, or the falsifier tests nothing"
    )

    sequence = plan_sequence(profiles, QUOTE_DAY, pages=2)
    proposed = replace(sequence.pages[0], role="feature")
    contract = build_intent(day, sequence=replace(sequence, pages=(proposed,)))
    second = [
        page
        for page in contract.pages
        if page.role != "close" and page.ranges and page.ranges[0].start >= 30
    ]
    assert second, "the story must span pages, or the boundary proves nothing"
    for page in second:
        blocks = {index for span in page.ranges for index in range(span.start, span.end)}
        assert page.role == READING, f"page {page.number} carried {page.role} for material it lacks"
        assert page.refused is not None and page.refused.params["role"] == "feature"
        assert page.refused.params["lacked"]["plate_or_quote"] is False, (
            "the refusal names the picture and the quotation as absent"
        )
        assert not [index for index in blocks if body[index]["kind"] == "image"]
        assert quotation.block not in blocks
        row = contract.as_dict()["pages"][page.number - 1]
        assert row["refused"]["code"] == REFUSED, "the artifact carries the refusal, not the code"

    # The page that prints the picture is refused for its block count alone: it has a device, and
    # the second half does not. One rule, two answers, both read from the page's own ranges.
    pictured = [
        page
        for page in contract.pages
        if any(
            body[index]["kind"] == "image"
            for span in page.ranges
            for index in range(span.start, span.end)
        )
    ]
    assert pictured, "the picture must print somewhere"
    assert pictured[0].refused is not None
    assert "plate_or_quote" not in pictured[0].refused.params["lacked"]


def test_a_feature_page_reserves_more_than_a_reading_page_and_holds_fewer_rows() -> None:
    """Composed for its job: four lines and four rows, on paper and on the phone."""
    for page_box in (A4, PHONE):
        feature = furniture.reserve(page_box, "feature")
        reading = furniture.reserve(page_box, READING)
        assert feature == reading + 4 * page_box.line_px, (page_box.format, feature, reading)
        rows = (page_box.content_h - reading) // page_box.line_px
        assert rows - (page_box.content_h - feature) // page_box.line_px == 4
    assert furniture.reserve(A4, "turn") > furniture.reserve(A4, "feature")
    assert furniture.reserve(A4, FRONT) == A4.furniture_front


def test_the_fallback_rule_names_a_front_and_a_reading_page() -> None:
    """No sequence means the paper this engine printed before pass 3, unchanged."""
    assert page_role(1) == FRONT
    assert page_role(2) == READING
    assert page_role(9) == READING


def test_a_plan_with_no_sequence_is_the_same_paper_as_before() -> None:
    day = material(story("a", blocks=20), story("b", blocks=20))
    bare = build_intent(day)
    # Two items print now (TASK-DK0291): page one is the front, every other content page reads,
    # and the edition ends on the close page. The claim - no sequence, no refusal, no proposal -
    # is unchanged; only the number of reading pages is.
    middle = [READING] * (len(bare.pages) - 2)
    assert [page.role for page in bare.pages] == [FRONT, *middle, "close"]
    assert all(page.refused is None for page in bare.pages)
    assert bare.as_dict()["sequence"] is None


def test_the_paginator_and_the_gate_stay_green_under_a_real_sequence() -> None:
    day = material(story("a", blocks=24, pictures=1), story("b", blocks=20), story("c", blocks=6))
    sequence = plan_sequence(profile_material(day), FEATURE_DAY)
    contract = build_intent(day, sequence=sequence)
    assert check_contract(contract, day) == [], "the witness still holds under a proposal"
    assert all(page.fits for page in contract.pages), [page.overflow_px for page in contract.pages]
    plan = surface_plan(contract)
    assert [row["role"] for row in plan["pages"]] == [page.role for page in contract.pages]
    phone = surface_plan(contract, shape="phone")
    content = [page.role for page in contract.pages][:-2]
    assert [row["role"] for row in phone["pages"]][: len(content)] == content, (
        "a second format re-plans the pages, not the roles"
    )
    assert [row["role"] for row in phone["pages"]][-2:] == ["index", "close"]


def test_the_same_material_and_sequence_build_the_same_contract() -> None:
    day = material(story("a", blocks=20), story("b", blocks=20))
    sequence = plan_sequence(profile_material(day), BROADSIDE)
    assert build_intent(day, sequence=sequence).as_dict() == build_intent(
        day, sequence=sequence
    ).as_dict()


def test_an_unknown_role_name_is_refused_by_the_pass() -> None:
    day = material(story("a", blocks=20), story("b", blocks=20))
    sequence = plan_sequence(profile_material(day), BROADSIDE)
    broken = replace(sequence, pages=(replace(sequence.pages[0], role="banal"),))
    with pytest.raises(Exception) as refused:
        build_intent(day, sequence=broken)
    assert "banal" in str(getattr(refused.value, "reason", refused.value))


# --- the feature bar is two questions, and this is where they disagree (TASK-DK0337) -----------
def test_the_feature_bar_belongs_to_the_page_and_moves_with_the_paper() -> None:
    """One constant was two jobs. The search asks *does this read need more than a sheet*; the
    contract asks *does this page hold a sheet's worth on the box it is drawn on*.

    The same twenty-one blocks are the whole of a phone page and less than one on paper, so the
    page scale refuses them on A4 and earns them on the phone — while the item scale, which knows
    no paper, earns them in both. A single `FEATURE_BLOCKS` cannot say that, and the number it did
    say (16) was under one page on either paper, so the guard it claimed to be never fired.
    """
    body = [
        paragraph(f"Block {n} of the long story, long enough to be a paragraph of prose.")
        for n in range(60)
    ]
    body[13] = paragraph(
        "The harbour clock is wrong by eleven minutes every morning, and nobody has been able "
        "to say for certain which of the two the town obeys."
    )
    day = material(
        {
            "id": "long",
            "title": "The long story",
            "source": "A Source",
            "byline": "A Source",
            "deck": "",
            "kind": "article",
            "url": "https://example.invalid/long",
            "body": body,
        }
    )
    profile = profile_material(day)["long"]
    half = ((0, 21),)
    paper_page = page_material(profile, body, half, box=A4)
    phone_page = page_material(profile, body, half, box=PHONE)

    # The bar is the box's, and it is not a constant: a phone page holds about half an A4 page.
    assert page_blocks(A4, paper_page.profile) > page_blocks(PHONE, paper_page.profile)
    assert paper_page.blocks == phone_page.blocks == 21, "one page of material, two papers"

    # Page scale: twenty-one blocks are less than an A4 page, and two phone pages.
    role, refused = revalidate("feature", paper_page, QUOTE_DAY)
    assert role == READING and refused is not None, "an A4 page of 21 blocks is not a sheet"
    assert refused.params["lacked"]["blocks"] == 21
    assert revalidate("feature", phone_page, QUOTE_DAY) == ("feature", None), (
        "on the phone the same page needs more than a sheet, so it carries the feature"
    )

    # Item scale: the search knows no paper, and this read is long enough for its own sheet.
    offer = ask("feature", (profile,), QUOTE_DAY)
    assert offer.ok, f"the search proposes the feature for a 60-block read: {offer.short}"
    assert offer.wanted["blocks"] == FEATURE_ITEM_BLOCKS, "the item bar is the floor's double"
