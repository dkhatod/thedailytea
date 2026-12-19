"""The plateless type front and its neighbour census: a type front moves no family, flips no still.

Command: `uv run pytest backend/tests/test_curated_cover_census.py`

The witness (owner ruling, 16 Dec) moved here from `test_curated_video.py` at its 199-line budget.
The census reads the 8 fixture editions (7 with a lead) and, when the owner's corpus is here, the
30 plans `real_day_plans()` loads (27 with a lead). Each lead's family is admitted by `covers_for`,
and its front is rendered by the real cover builder (`cover_page`), which states a type front as the
`layout.cover.type_led` finding. Each lead is rendered as its facts stand and again with its own
still refused (`withdraw`), so the picture-family leads reach the plateless state the 16 Dec ruling
is about; the rendered page is read too, so a type-led lead prints no still of its own and decks
only sentences its facts state. Family admission is untouched, so a moved count is a regression;
no lead may state a front the ruling does not give it, and a `picture: false` family with a still
stays quiet, never a front.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

import pytest

from app.curated.contracts.absence import stem, withdraw
from app.curated.contracts.blocks import BodyBlock
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.contracts.page_plan import Page
from app.curated.contracts.picture_facts import facts_for
from app.curated.flow import compose, cuts_for
from app.curated.flow.furniture.cover import cover_page
from app.curated.flow.furniture.covers import covers_for, floor_family, lead_family
from app.curated.probes.review import CORPUS, real_day_plans
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.test_curated_video import STYLE, video_lead

Row = tuple[str, EditorialPlan, dict[str, ItemFacts]]

#: 8 fixture editions, 7 with a lead, 2 of those plateless.
FIXTURE_LEADS = 7
FIXTURE_PLATELESS = 2
FIXTURE_FAMILIES = {"picture-lead": 4, "video-lead": 1, "quiet": 1, "type-only": 1}

#: The captured corpus as it stands: 30 plans, 27 with a lead, 15 of those plateless.
CAPTURED_PLANS = 30
CAPTURED_LEADS = 27
CAPTURED_PLATELESS = 15
CAPTURED_FAMILIES = {
    "picture-lead": 10,
    "video-lead": 2,
    "quiet": 3,
    "type-only": 1,
    "briefing": 4,
    "sections": 7,
}

#: The cover's own tables and frame: one cut per font, the a4 box (`book.cuts_for`).
CUTS = cuts_for(STYLE)
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")

#: A deck line ends where the source ended a sentence: the page prints whole sentences only.
SENTENCE = re.compile(r"(?<=[.!?…])\s+")


class Census(NamedTuple):
    leads: int
    plateless: int
    families: dict[str, int]
    wrong_front: list[str]
    refused_wrong: list[str]
    wrong_page: list[str]
    picture_off_with_still: list[str]


def _front(plan: EditorialPlan, facts: dict[str, ItemFacts]) -> tuple[Page, list[Reason]]:
    """The real cover page, and what it states as a type front for this plan's lead."""
    findings: list[Reason] = []
    page = cover_page(STYLE, plan, facts, CUTS, FRAME, findings=findings)
    return page, [one for one in findings if one.code == "layout.cover.type_led"]


def _page_sound(page: Page, lead: ItemFacts, stated: Reason) -> bool:
    """A type-led page prints no still of its lead and decks only the lead's own sentences."""
    lead_printed = any(
        part.type == "picture" and str(part.picture_item_id or part.item_id) == lead.item_id
        for part in page.primitives
    )
    decks = [
        " ".join(line.text for line in part.lines)
        for part in page.primitives
        if part.type == "text" and part.role == "deck" and part.lines
    ]
    if lead_printed or (stated.params["deck"] == "summary") != bool(decks):
        return False
    stated_sentences = {
        sentence
        for fact in [
            lead.deck or "",
            *(block.text or "" for block in lead.body if block.kind == "paragraph"),
        ]
        for sentence in SENTENCE.split(" ".join(fact.split()))
        if sentence
    }
    return all(
        sentence in stated_sentences
        for deck in decks
        for sentence in SENTENCE.split(" ".join(deck.split()))
        if sentence
    )


def _census(rows: list[Row]) -> Census:
    families: Counter[str] = Counter()
    leads = plateless = 0
    wrong_front: list[str] = []
    refused_wrong: list[str] = []
    wrong_page: list[str] = []
    picture_off_with_still: list[str] = []
    for name, plan, facts in rows:
        if plan.lead is None or plan.lead not in facts:
            continue
        leads += 1
        choices = covers_for(plan, facts, lead_family(STYLE), STYLE)
        layout = choices[0].layout if choices else floor_family(STYLE)
        lead = facts[plan.lead]
        honest = layout.picture and has_still(lead)
        families[layout.name] += 1
        plateless += not honest
        if not layout.picture and has_still(lead):
            picture_off_with_still.append(name)
        page, stated = _front(plan, facts)
        expected = not honest and layout.name != "quiet"
        shown = [one.params["family"] for one in stated]
        good_front = shown == ([layout.name] if expected else [])
        if not good_front:
            wrong_front.append(name)
        page_ok = not expected or (good_front and _page_sound(page, lead, stated[0]))
        refused = facts
        if lead.picture is not None and lead.picture.url:
            refused = withdraw(facts, {stem(lead.picture.url)}).items
        refused_page, refused_stated = _front(plan, refused)
        refused_choices = covers_for(plan, refused, lead_family(STYLE), STYLE)
        refused_layout = refused_choices[0].layout if refused_choices else floor_family(STYLE)
        refused_shown = [one.params["family"] for one in refused_stated]
        expected_refused = [refused_layout.name] if refused_layout.name != "quiet" else []
        if refused_shown != expected_refused:
            refused_wrong.append(name)
        elif expected_refused and not _page_sound(
            refused_page, refused[plan.lead], refused_stated[0]
        ):
            page_ok = False
        if not page_ok:
            wrong_page.append(name)
    return Census(
        leads,
        plateless,
        dict(families),
        wrong_front,
        refused_wrong,
        wrong_page,
        picture_off_with_still,
    )


def test_the_fixture_neighbour_census_holds_under_the_new_formula() -> None:
    """The fixture editions keep their families; the real cover states each front it should."""
    census = _census([(plan.edition_id, plan, load_facts()) for plan in load_editions()])
    assert census.leads == FIXTURE_LEADS
    assert census.plateless == FIXTURE_PLATELESS
    assert census.families == FIXTURE_FAMILIES
    assert census.wrong_front == []
    assert census.refused_wrong == []
    assert census.wrong_page == []


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_captured_neighbour_census_holds_under_the_new_formula() -> None:
    """The captured plans keep their families; the real cover states each front it should."""
    plans = real_day_plans()
    rows: list[Row] = [
        (name, plan, {item.item_id: item for item in pool}) for name, plan, pool in plans
    ]
    census = _census(rows)
    assert len(plans) == CAPTURED_PLANS
    assert census.leads == CAPTURED_LEADS
    assert census.plateless == CAPTURED_PLATELESS
    assert census.families == CAPTURED_FAMILIES
    assert census.wrong_front == []
    assert census.refused_wrong == []
    assert census.wrong_page == []
    # The two picture:false-with-still days are the quiet fold: they stay quiet, never a type
    # front, whether or not their still is served.
    assert census.picture_off_with_still == ["quiet-2026-11-10", "quiet-2026-11-10-desks"]


def test_a_refused_still_under_a_picture_family_is_a_type_front_that_prints_no_frame() -> None:
    """A lead whose still the facts refuse is plateless while still carrying its picture.

    The fixture census's picture-family leads all state an honest still, and its refused pass
    withdraws the picture itself (`withdraw` nulls it). A refusal the facts record leaves the
    picture in place: the cover must null the still it will not serve, or the fitter draws it.
    """
    plan = next(one for one in load_editions() if one.edition_id == EDITIONS["watching"])
    facts = load_facts()
    lead_id = str(plan.lead)
    lead = facts[lead_id]
    assert lead.picture is not None and lead.picture.url
    refused = lead.picture.model_copy(
        update={"facts": facts_for(url=lead.picture.url, refusal="source_chrome")}
    )
    told = {**facts, lead_id: lead.model_copy(update={"picture": refused})}
    assert told[lead_id].picture is not None and not has_still(told[lead_id])
    page, stated = _front(plan, told)
    assert [one.params["family"] for one in stated] == ["video-lead"]
    assert _page_sound(page, told[lead_id], stated[0]), "the refuser's front printed its still"


def test_a_plateless_notice_lead_is_a_type_front_with_a_standfirst() -> None:
    """Owner ruling (16 Dec): a notice lead with no drawable still is a type front.

    The family stays `video-lead` (the rank binds, `covers_for` unchanged), but with no honest
    plate the front sets the lead in type: the lead's own opening prints as a standfirst and
    the colophon states `layout.cover.type_led`.
    """
    plan, facts = video_lead()
    lead_id = str(plan.lead)
    lead = facts[lead_id]
    assert lead.picture is not None and lead.picture.url
    opening = (
        "The door had held for a year, and the repair was one quiet afternoon's work "
        "with a screwdriver and a spare hinge."
    )
    told = {
        **facts,
        lead_id: lead.model_copy(
            update={"body": [BodyBlock(kind="paragraph", text=opening, words=len(opening.split()))]}
        ),
    }
    composed = compose(style=STYLE, plan=plan, facts=told, cannot_serve={stem(lead.picture.url)})
    cover = composed.pages[0]
    assert not [
        part
        for part in cover.primitives
        if part.type == "picture" and str(part.picture_item_id or part.item_id) == lead_id
    ], "a plateless front printed a frame"
    reasons = [one for one in composed.findings if one.code == "layout.cover.type_led"]
    assert len(reasons) == 1, "the plateless notice lead is not stated as a type front"
    assert reasons[0].params["family"] == "video-lead"
    assert reasons[0].params["deck"] == "summary"
    standfirst = [
        part
        for part in cover.primitives
        if part.type == "text" and part.role == "deck" and part.lines
    ]
    assert standfirst, "the type front printed a headline and nothing under it"
    printed = " ".join(line.text for part in standfirst for line in part.lines)
    assert "quiet afternoon" in printed
