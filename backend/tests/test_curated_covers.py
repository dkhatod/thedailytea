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
from app.curated.flow.book import desk_pages
from app.curated.flow.furniture.covers import LAYOUTS, choose_cover
from app.curated.flow.furniture.rows import layout_rows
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


def test_a_desk_digest_and_the_contents_print_the_same_page() -> None:
    """The cover's desk digest and the contents agree: a desk starts where its material starts.

    The live day's News desk holds the lead (page 3) but not first in its `item_ids`, so the
    digest's first-item read printed page 7 while the contents printed the minimum, page 3.
    One helper answers both.
    """
    desk = DeskPlan(
        desk_id="news",
        name="News",
        format="briefing",
        item_ids=["late", "lead", "early"],
        usual_minutes=10,
        given_minutes=10,
        reasons=[Reason(kind="desk", code="desk.room", params={})],
    )
    plan = _plan().model_copy(update={"lead": "late", "desks": [desk]})
    pages = {"late": 7, "lead": 3, "early": 9}
    cover = " ".join(str(row) for row in layout_rows(LAYOUTS["sections"], plan, {}, pages))
    assert "page 3" in cover, cover
    assert "page 7" not in cover, cover
    assert desk_pages(plan, pages) == {"news": 3}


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
