"""The plateless type front and its neighbour census: a type front moves no family, flips no still.

Command: `uv run pytest backend/tests/test_curated_cover_census.py`

The witness `test_a_plateless_notice_lead_is_a_type_front_with_a_standfirst` (owner ruling,
16 Dec) moved here from `test_curated_video.py`, which sat at its 199-line size budget.

The census reads the 8 fixture editions (`tests.curated_fixture.load_editions`; 7 with a lead)
and, when the owner's corpus is here, the 30 plans `real_day_plans()` loads from it (plain,
`-desks`, `-refetched-desks`; 27 with a lead). Each lead gets the family `covers_for` admits and
its `type_front` under the old formula (`not layout.picture and layout.name != "quiet"`) and the
owner's new one (`not honest_picture and layout.name != "quiet"`), where a lead is *plateless*
when `not honest_picture` (`layout.picture and has_still(lead)` is false).

Family admission (`covers.json`, `covers_for`) is untouched by the ruling, so a moved family count
is a regression. A lead with an honest still must get the same front under both formulas, no lead
may lose a type front (an inversion), and a `picture: false` family with a still available must
keep its answer (`type_front` stays true unless the family is `quiet`).
"""

from __future__ import annotations

from collections import Counter
from typing import NamedTuple

import pytest

from app.curated.contracts.absence import stem
from app.curated.contracts.blocks import BodyBlock
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.flow import compose
from app.curated.flow.furniture.covers import covers_for, floor_family, lead_family
from tests.curated_fixture import load_editions, load_facts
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


class Census(NamedTuple):
    leads: int
    plateless: int
    families: dict[str, int]
    honest_flips: list[str]
    inversions: list[str]
    picture_off_with_still: list[str]
    unstable_picture_off: list[str]


def _census(rows: list[Row]) -> Census:
    families: Counter[str] = Counter()
    leads = plateless = 0
    honest_flips: list[str] = []
    inversions: list[str] = []
    picture_off_with_still: list[str] = []
    unstable_picture_off: list[str] = []
    for name, plan, facts in rows:
        if plan.lead is None or plan.lead not in facts:
            continue
        leads += 1
        choices = covers_for(plan, facts, lead_family(STYLE), STYLE)
        layout = choices[0].layout if choices else floor_family(STYLE)
        lead = facts[plan.lead]
        honest = layout.picture and has_still(lead)
        was = not layout.picture and layout.name != "quiet"
        now = not honest and layout.name != "quiet"
        families[layout.name] += 1
        plateless += not honest
        if honest and was != now:
            honest_flips.append(name)
        if was and not now:
            inversions.append(name)
        if not layout.picture and has_still(lead):
            picture_off_with_still.append(name)
            if now != (layout.name != "quiet"):
                unstable_picture_off.append(name)
    return Census(
        leads,
        plateless,
        dict(families),
        honest_flips,
        inversions,
        picture_off_with_still,
        unstable_picture_off,
    )


def test_the_fixture_neighbour_census_holds_under_the_new_formula() -> None:
    """The fixture editions keep their families, and no fixture lead flips or loses its front."""
    census = _census([(plan.edition_id, plan, load_facts()) for plan in load_editions()])
    assert census.leads == FIXTURE_LEADS
    assert census.plateless == FIXTURE_PLATELESS
    assert census.families == FIXTURE_FAMILIES
    assert census.honest_flips == []
    assert census.inversions == []
    assert census.picture_off_with_still == []
    assert census.unstable_picture_off == []


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_captured_neighbour_census_holds_under_the_new_formula() -> None:
    """The captured plans keep their families; 0 flips, no inversion, both quiet days unchanged."""
    plans = real_day_plans()
    rows: list[Row] = [
        (name, plan, {item.item_id: item for item in pool}) for name, plan, pool in plans
    ]
    census = _census(rows)
    assert len(plans) == CAPTURED_PLANS
    assert census.leads == CAPTURED_LEADS
    assert census.plateless == CAPTURED_PLATELESS
    assert census.families == CAPTURED_FAMILIES
    assert census.honest_flips == []
    assert census.inversions == []
    # The two picture:false-with-still days are the quiet fold: they stay quiet, not flipped
    # to or away from a type front.
    assert census.picture_off_with_still == ["quiet-2026-11-10", "quiet-2026-11-10-desks"]
    assert census.unstable_picture_off == []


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
