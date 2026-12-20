"""A page opens what it prints: observed target identities prove the title names its story."""

from __future__ import annotations

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import EditorialPlan
from app.curated.flow.book import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_fixture.semantic import (
    observation_opens,
    observe,
    open_target_problems,
    page_identities,
)

STYLE = load_style()
FRAMES = ("a4", "phone")


def _pool():
    """A day with a lead, a second read and one video: the three ways a page opens a story."""
    return [
        facts("a1", minutes=6, source="src1"),
        facts("a2", minutes=3, source="src2"),
        facts("v1", kind="video", source="src3"),
    ]


def _plan() -> EditorialPlan:
    pool = _pool()
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "news", "src3": "watching"}))


def _facts_by_id() -> dict:
    return {item.item_id: item for item in _pool()}


def _opens_on_a_head(page) -> bool:
    """Whether the page's own signature says it opens a story on a head."""
    parts = (page.shape or "").split("|")
    return parts[0] == "reading" and len(parts) > 2 and parts[2] == "head"


@pytest.mark.parametrize("frame_id", FRAMES)
def test_a_page_that_opens_on_a_head_names_the_story_it_opens(frame_id: str) -> None:
    """A reader presses a title to open its story, so that title must name the story."""
    plan = _plan()
    composed = compose(style=STYLE, plan=plan, facts=_facts_by_id(), frame_id=frame_id)
    observation = observe(composed, _facts_by_id())
    opened = [
        (identity, page)
        for identity, page in page_identities(composed).items()
        if _opens_on_a_head(page) and len(page.feats) == 1
    ]
    assert opened, f"the fixture day opens no head page at {frame_id}"
    blind = [
        (identity, page.feats[0], observation_opens(observation, identity))
        for identity, page in opened
        if page.feats[0] not in observation_opens(observation, identity)
    ]
    assert blind == [], f"a head page opens a story its own title cannot open: {blind}"
    assert not open_target_problems(composed)


def test_a_feature_pages_title_card_names_the_film_it_opens() -> None:
    """The watch feature prints a title card: that card opens the film, so it names it.

    A second consumer of the one rule a head states, in another form: the feature page draws
    its display type by hand (`feature_page._text`) where a head renders a style block.
    """
    from app.curated.editor.edition_plan import make_plan
    from app.services.curated_compose import compose_plans
    from tests.wall_fixtures import FORM_DESK, videos, walled_style

    style = walled_style(FORM_DESK)
    items = videos(9)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    paper = compose_plans(
        style=style, editorial=plan, facts={one.item_id: one for one in items}
    ).lead_frame
    cards = [
        page
        for page in paper.pages
        if any((one.group_id or "").startswith("feature:") for one in page.primitives)
    ]
    assert cards, "the fixture day prints no feature page"
    observation = observe(paper, {one.item_id: one for one in items})
    identities = {page.n: identity for identity, page in page_identities(paper).items()}
    for page in cards:
        identity = identities[page.n]
        printed = [one for one in page.primitives if one.role == "title" and one.type == "text"]
        assert printed, f"the feature page {identity} prints no title"
        labels = {" ".join(line.text for line in one.lines) for one in printed}
        opens = observation_opens(observation, identity)
        assert opens, f"the feature page {identity} prints a title that opens no item"
        assert any(
            one.source_page == identity and one.label in labels for one in observation.targets
        ), f"the feature page {identity} prints no target for its title"
    assert not open_target_problems(paper)
