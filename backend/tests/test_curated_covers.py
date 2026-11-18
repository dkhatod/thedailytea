"""The day's shape picks the day's cover, and the cover says which rule picked it.

The owner approved six covers (plan §8.0). A cover that is chosen but not recorded is an
opinion; a cover whose rule cannot be read is a guess. These tests read the rule: each of the
six day shapes gets its approved cover, and the plan carries the choice as a `layout` reason.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan, RundownGroup
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.dev.review import CORPUS
from app.curated.flow.book import cuts_for, desk_pages
from app.curated.flow.furniture.cover import cover_page
from app.curated.flow.furniture.covers import LAYOUTS, choose_cover
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import editorial_of, facts_of


def _plan(**updates: object) -> EditorialPlan:
    """A small edition, changed into the day shape a rule reads."""
    return editorial_of().model_copy(update=updates)


def _lead(kind: str = "article", *, picture: bool = False) -> dict[str, ItemFacts]:
    """The facts of a lead, with a half-page picture or none."""
    facts = facts_of("lead-1", kind=kind)
    if picture:
        facts = facts.model_copy(
            update={
                "picture": Picture(
                    kind="photograph",
                    aspect="3:2",
                    url="https://images.example.com/a.jpg",
                    px_w=1600,
                    px_h=1067,
                    sharpness=0.8,
                    contrast=0.6,
                )
            }
        )
    return {"lead-1": facts}


def _with_lead(**updates: object) -> EditorialPlan:
    """An edition whose lead is `lead-1` and that has enough features not to be a quiet day."""
    plan = _plan(lead="lead-1", **updates)
    if len(plan.features) >= 3:
        return plan
    first = plan.features[0]
    extra = [first.model_copy(update={"item_id": f"extra-{index}"}) for index in (1, 2)]
    return plan.model_copy(update={"features": [*plan.features, *extra]})


def test_a_picture_lead_gets_the_picture_cover() -> None:
    """The lead has a picture that can carry the cover: the picture leads."""
    assert choose_cover(_with_lead(), _lead(picture=True)).name == "picture-lead"


def test_a_lead_without_a_dominating_picture_gets_the_type_only_cover() -> None:
    """No picture, or one too small to carry a cover: the type leads."""
    assert choose_cover(_with_lead(), _lead()).name == "type-only"


def test_a_video_lead_gets_the_video_cover() -> None:
    """A video's still prints with its play mark: the video cover."""
    assert choose_cover(_with_lead(), _lead("video", picture=True)).name == "video-lead"


def test_a_rundown_edition_gets_the_quiet_cover() -> None:
    """No lead and no features: nothing to shout about, so the quiet cover."""
    quiet = editorial_of().model_copy(update={"lead": None, "features": []})
    assert choose_cover(quiet, {}).name == "quiet"


def test_a_news_heavy_day_gets_the_briefing_cover() -> None:
    """A day of many briefs is a briefing: the cover prints the briefs themselves."""
    plan = _with_lead()
    heavy = plan.model_copy(
        update={
            "rundown": [
                RundownGroup.model_construct(group_id="news", item_ids=[f"b{i}" for i in range(9)])
            ]
        }
    )
    assert choose_cover(heavy, _lead(picture=True)).name == "briefing"


def test_a_paper_with_sections_gets_the_contents_cover() -> None:
    """Desks print as light departments: the cover leads with where things are."""
    desk = DeskPlan.model_construct(desk_id="news", name="News", format="feature")
    plan = _with_lead().model_copy(
        update={
            "desks": [
                desk,
                DeskPlan.model_construct(desk_id="watch", name="Watching", format="watch_grid"),
            ]
        }
    )
    assert choose_cover(plan, _lead(picture=True)).name == "sections"


def _sections_plan():
    """A desk paper: one lead and three picks, the lead not first in its desk's ids."""
    plan = editorial_of(features=dict.fromkeys(("a1", "a2", "a3", "a4"), "full"))
    desks = [
        DeskPlan(
            desk_id=desk_id,
            name=name,
            format="briefing",
            item_ids=ids,
            usual_minutes=10,
            given_minutes=10,
            reasons=[Reason(kind="desk", code="desk.room", params={})],
        )
        for desk_id, name, ids in (
            ("news", "News", ["a2", "a1"]),
            ("local", "Local", ["a3", "a4"]),
        )
    ]
    return plan.model_copy(update={"desks": desks})


def test_the_sections_cover_leads_with_one_display_story_then_ranked_picks() -> None:
    """The owner's hierarchy: a display lead, numbered row picks, then one quiet desk line.

    The live cover read as an inventory: masthead, summary, six same-weight desk-count lines,
    then numbered stories. This fails while the desk digests print as six same-weight rows.
    """
    plan = _sections_plan()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    refs = {"a1": 3, "a2": 7, "a3": 9, "a4": 11, "_contents": 2}
    page = cover_page(style, plan, facts, cuts_for(style), frame, refs=refs)
    texts = [
        (primitive, " ".join(line.text for line in primitive.lines))
        for primitive in page.primitives
        if primitive.type == "text"
    ]
    # A display lead: the plan's lead story, set at display weight, not a row.
    display = [
        (primitive, words)
        for primitive, words in texts
        if (primitive.size_px or 0) >= 38 and facts["a1"].title in words
    ]
    assert display, "the sections cover prints no display-weight lead"
    # Ranked picks at row weight, numbered from 2.
    picks = [
        words
        for primitive, words in texts
        if primitive.group_id == "cover:list" and (primitive.size_px or 0) == 24
    ]
    assert picks and all(words.split()[0].isdigit() for words in picks), picks
    # One quiet furniture line for the desks, and no same-weight desk row.
    desk_lines = [words for _primitive, words in texts if words.startswith("Desks ")]
    assert len(desk_lines) == 1, desk_lines
    assert "News 2" in desk_lines[0], desk_lines[0]
    tall_desk = [
        words
        for primitive, words in texts
        if (primitive.size_px or 0) >= 24 and "News" in words
    ]
    assert tall_desk == [], tall_desk


def test_a_phone_sections_cover_demotes_the_lead_when_its_title_cannot_fit() -> None:
    """A narrow frame: the display lead gives way to the compact block, with a reason."""
    plan = _sections_plan()
    long_title = "A universal cross-site scripting hole " * 12
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    facts["a1"] = facts["a1"].model_copy(update={"title": long_title})
    style = load_style()
    phone = next(one for one in style.frames if one.frame_id == "phone")
    page = cover_page(
        style,
        plan,
        facts,
        cuts_for(style),
        phone,
        refs={"a1": 3, "a2": 7, "a3": 9, "a4": 11, "_contents": 2},
    )
    assert page.finding is not None
    assert page.finding.code == "fit.cover_lead_cut", page.finding
    deepest = max(p.y_px + p.h_px for p in page.primitives if p.role != "folio")
    assert deepest <= phone.height_px - 30, deepest


def test_a_desk_starts_where_its_material_starts() -> None:
    """The contents' desk page is the min over its items, not its first item's page."""
    plan = _sections_plan()
    pages = {"a2": 7, "a1": 3, "a3": 9, "a4": 11}
    assert desk_pages(plan, pages) == {"news": 3, "local": 9}


def test_the_six_covers_draw_six_different_shapes() -> None:
    """A cover that drew the same blocks as another would not be a different cover."""
    shapes = {
        (one.lead_block, one.picture, one.list_rows, one.contents) for one in LAYOUTS.values()
    }
    assert len(shapes) == len(LAYOUTS) == 6


# --- the real days: which cover each one's own material chooses -------------------------

CORPUS_MARK = "the private corpus is not here"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=CORPUS_MARK)
def test_every_real_day_gets_the_cover_its_shape_chooses() -> None:
    """The station's days, each read by the rule: the names are the answer, not a mock."""
    from app.curated.dev.review import _real_days

    chosen = {}
    for name, plan, pool in _real_days():
        chosen[name] = choose_cover(plan, {item.item_id: item for item in pool}).name
    assert len(chosen) >= 5, chosen
    assert len(set(chosen.values())) >= 2, f"every day got the same cover: {chosen}"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=CORPUS_MARK)
def test_a_real_days_picture_lead_chooses_the_picture_cover() -> None:
    """Where a corpus day's lead picture can dominate, the picture cover is the rule's answer."""
    from app.curated.dev.review import _real_days
    from app.curated.facts.pictures import can_dominate

    picks = []
    for name, plan, pool in _real_days():
        facts = {item.item_id: item for item in pool}
        lead = facts.get(plan.lead or "")
        if lead is None or lead.picture is None or not can_dominate(lead.picture):
            continue
        picks.append((name, choose_cover(plan, facts).name))
    assert all(
        name in ("picture-lead", "video-lead", "briefing", "sections") for _day, name in picks
    )
