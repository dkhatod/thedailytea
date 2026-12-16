"""A video's page: the cover carries a video lead once, and its still carries the length.

Two of the owner's decisions of 16 November 2026 (plan §8.0). **A video lead is not repeated**:
when a video leads, the cover is its page, so the body prints no watch page for it and starts
with the next section. **A video's length prints once**: the still's badge carries it, so no
tail repeats it beside the still.

The witness is the private days whose lead is a video (`quiet-2026-11-10` and
`watching-2026-11-15`); the fixture states no such edition, because the editor gives a video its
own page only as a favourite or the next part of a followed series. The tests below therefore
build the smallest fixture edition that does, and read the private days when they are here.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.absence import stem
from app.curated.contracts.blocks import BodyBlock
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.dev.review import CORPUS, _real_days
from app.curated.flow import compose
from app.curated.flow.pieces import length_label
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()

#: The edition the video-lead plan is made from: a day of notices and one article (§5).
SOURCE = "watching"

#: The watching day's first video feature and its one previewed article.
VIDEO = "d-watching-v1"
ARTICLE = "d-watching-a1"

#: What a watch page prints under the still, and what a preview prints to close itself (§5).
WATCH_ON = "Watch on YouTube"
READER_TAIL = "min more in Reader View"


def _source(source: str = SOURCE) -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS[source])
    return plan, load_facts()


@cache
def video_lead(
    source: str = SOURCE, video_id: str | None = None
) -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    """A fixture edition whose lead is a video, and the facts it prints.

    No fixture edition leads with a video, so this takes the day's plan (the watching day by
    default) and makes a video that stands in its rundown the lead: the video leaves its
    rundown group, and the edition's own lead stands in the body as an ordinary feature. The
    plan keeps its other rules — each item printed once, a reason for each feature — so the
    composer reads it the way it reads any other day.

    `video_id` names the item when the caller wants a stated one: the cover's own tests need
    the still whose shape the day states, not the first video the pool holds.
    """
    plan, facts = _source(source)
    listed = {item_id for group in plan.rundown for item_id in group.item_ids}
    videos = [item for item in facts.values() if item.kind == "video" and item.item_id in listed]
    video = next(one for one in videos if video_id in (None, one.item_id))
    reason = Reason(kind="signal", code="favourite", params={"who": video.creator.name})
    lead = Feature(item_id=video.item_id, mode="notice", weight=0, reasons=[reason])
    made = plan.model_copy(
        update={
            "lead": video.item_id,
            "features": [lead, *plan.features],
            "order": [video.item_id, *plan.order],
            "rundown": [
                group.model_copy(
                    update={"item_ids": [one for one in group.item_ids if one != video.item_id]}
                )
                for group in plan.rundown
            ],
            "counts": plan.counts.model_copy(
                update={
                    "features": plan.counts.features + 1,
                    "rundown": plan.counts.rundown - 1,
                }
            ),
        }
    )
    return made, facts


def _next_feature(plan: EditorialPlan) -> str:
    """The feature the body starts with: the first one the plan lists that is not its lead."""
    return next(feature.item_id for feature in plan.features if feature.item_id != plan.lead)


def _body(composed: PagePlan) -> list[Page]:
    return [page for page in composed.pages if page.role == "body"]


def _body_lines(composed: PagePlan) -> list[str]:
    return [
        line.text
        for page in _body(composed)
        for primitive in page.primitives
        for line in primitive.lines
    ]


def _pictures_of(composed: PagePlan, item_id: str) -> list[Any]:
    """Every picture the body prints of one item, so a repeated still is one assertion away."""
    return [
        primitive
        for page in _body(composed)
        for primitive in page.primitives
        if primitive.picture_item_id == item_id
    ]


def test_a_video_lead_prints_no_watch_page_in_the_body() -> None:
    """§8.0: the cover is the video lead's page, so the body opens the next section.

    What is left of such a lead still opens the body — its reasons' notes and its pairing line,
    which are not the video — and the next section follows it on that page. The video itself
    does not print there: the page features no lead, and prints no still of it.
    """
    plan, facts = video_lead()
    composed = compose(style=STYLE, plan=plan, facts=facts)
    body = _body(composed)
    assert not [page.n for page in body if plan.lead in page.feats], "the body features it"
    assert not _pictures_of(composed, str(plan.lead)), "the body prints its still"
    assert _next_feature(plan) in body[0].feats, "the next section opens the body"


def test_a_video_lead_s_page_is_the_cover() -> None:
    """The cover states the lead as the feature it prints, and the page it is on is 1.

    A page that prints a feature states it in `feats` — the critic reads a print from there — and
    the cover is page 1. The contents names the lead's page from the same map, so it says 1.
    """
    plan, facts = video_lead()
    composed = compose(style=STYLE, plan=plan, facts=facts)
    cover = composed.pages[0]
    assert cover.role == "cover" and cover.n == 1
    assert cover.feats == [plan.lead]
    # Re-pinned by the token sheet: the cover names the lead as its feature AND the contents
    # now names the lead's row, so two pages carry the ref — both point at page 1.
    printed = [page.refs[plan.lead] for page in composed.pages if plan.lead in page.refs]
    assert printed and set(printed) == {1}, "every page that names the lead says page 1"


def test_a_video_preview_prints_no_reader_tail() -> None:
    """§8.0: the still's badge carries the length, so no tail repeats it beside the still.

    A video that states a paragraph of its own prints its words after its card (`_mixed`), and
    the tail would name a length the badge already prints. An article keeps its tail, because
    the rule is the video's: its length is what the badge carries.
    """
    plan, facts = _source()
    article = facts[ARTICLE]
    told = dict(facts, **{VIDEO: facts[VIDEO].model_copy(update={"body": article.body[:1]})})
    composed = compose(style=STYLE, plan=plan, facts=told)
    lines = _body_lines(composed)
    # Amendment 12: the tail names the remainder, in whole minutes, only when it is
    # at least one minute. It never names the source's length as read time.
    ledger = composed.ledger
    key = f"item.{ARTICLE}.more"
    more = ledger.numbers[key].value if ledger is not None and key in ledger.numbers else 0
    if more >= 0.5:
        assert any(f"{int(more + 0.5)} {READER_TAIL}" in line for line in lines), (
            "an article keeps its tail"
        )
    else:
        assert not [line for line in lines if READER_TAIL in line]
    watch = str(length_label(STYLE, facts[VIDEO]))
    assert not [line for line in lines if line.startswith(watch) and READER_TAIL in line]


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


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_a_private_day_that_leads_with_a_video_prints_it_once() -> None:
    """The witness: every captured day whose lead is a video obeys the rule, without naming it."""
    days: list[tuple[str, EditorialPlan, dict[str, ItemFacts]]] = [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in _real_days()
        if plan.lead is not None
    ]
    leads = [
        (name, plan, facts)
        for name, plan, facts in days
        if plan.lead is not None and facts[plan.lead].kind == "video"
    ]
    assert leads, "no captured day leads with a video"
    for name, plan, facts in leads:
        lead = str(plan.lead)
        composed = compose(style=STYLE, plan=plan, facts=facts)
        assert not [page.n for page in _body(composed) if lead in page.feats], name
        assert not _pictures_of(composed, lead), name
        assert _next_feature(plan) in _body(composed)[0].feats, name
