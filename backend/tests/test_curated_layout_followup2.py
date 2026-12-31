"""Witnesses for the PR #461 followup: continued pages, cover claims, band fallback."""

from __future__ import annotations

from types import SimpleNamespace

from app.curated.editor.edition_plan import make_plan
from app.curated.flow.book_furniture import _cover_claim
from app.curated.flow.pages import page_end
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import HOUSE_RULE, edition, facts
from tests.test_page_end_hole import CUTS, _briefing_paper, _briefing_plan, _known
from tests.wall_fixtures import FORM_DESK, videos, walled_style


def test_a_continued_page_keeps_its_desk_section_and_running_head() -> None:
    """A page the pour opened by overflow states the same desk and section as its first page."""
    style = load_style()
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    others = [
        facts("two", minutes=4, words=500, source="src1", title="Ferry timetable changes"),
        facts("three", minutes=3, words=400, source="src2", title="Library hours extended"),
    ]
    plan = make_plan(
        edition(lead, *others, source_desks={"src1": "news", "src2": "news"}),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    pool = {one.item_id: one for one in (lead, *others)}
    paper = compose_plans(style=style, editorial=plan, facts=pool).lead_frame
    body = [
        page
        for page in paper.pages
        if page.role == "body" and page.section not in ("more", "colophon")
    ]
    assert len(body) > 1
    names = {desk.desk_id: desk.name for desk in plan.desks}
    for page in body:
        assert page.section, page.n
        assert page.desk, page.n
        head = next(
            (
                " ".join(line.text for line in one.lines).strip()
                for one in page.primitives
                if (one.group_id or "") == "head:page" and one.role == "label"
            ),
            "",
        )
        if head:
            assert head == names.get(page.desk, head), (page.n, page.desk, head)


def test_a_refused_cover_lead_claims_no_picture() -> None:
    """A cover whose lead desk the style refuses draws no lead still, so claims none."""
    style = walled_style(FORM_DESK)
    items = videos(3)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    assert _cover_claim(style, plan, {one.item_id: one for one in items}) == set()


def test_a_hole_whose_desk_has_nothing_left_draws_the_band_from_more() -> None:
    """When the page's desk has no unprinted story left, More still fills its hole."""
    paper = _briefing_paper()
    known = _known()
    base = _briefing_plan()
    plan = base.model_copy(
        update={
            "desks": [
                SimpleNamespace(desk_id="news", name="News", item_ids=["onpage"]),
                SimpleNamespace(desk_id="other", name="Other", item_ids=["foreign"]),
            ]
        }
    )
    closed = page_end.fill_last_page(paper, plan, load_style(), known, CUTS)
    printed = {
        one.item_id
        for one in closed.pages[0].primitives
        if "band:desk:news" in (one.group_id or "") and one.item_id
    }
    assert "foreign" in printed


def test_a_feature_page_without_a_tape_centres_its_band_in_the_room() -> None:
    """A feature page whose tape would duplicate pictures centres its band in the room."""
    from tests.test_curated_desk_forms import _paper
    from tests.wall_fixtures import FORM_DESK, videos

    paper = _paper(videos(7), desks=(FORM_DESK,))
    feature = next(
        page
        for page in paper.pages
        if any(str(one.group_id or "").startswith("feature:") for one in page.primitives)
    )
    frame = next(one for one in load_style().frames if one.frame_id == "a4")
    foot = frame.height_px - frame.margin_bottom_px
    band = next(
        one
        for one in feature.primitives
        if one.type == "rule" and one.tone == "stock" and one.h_px > 40
    )
    assert band.y_px + band.h_px >= foot - 0.18 * frame.height_px, (
        band.y_px,
        band.h_px,
        foot,
    )


def test_the_colophon_desk_chart_reserves_room_for_the_longest_desk_name() -> None:
    """A phone chart names Space Exploration without a bar printing over its letters."""
    import re
    import urllib.parse

    from app.curated.flow.colophon_facts import ColophonBar
    from app.curated.flow.furniture.colophon import _desk_chart

    frame = next(one for one in load_style().frames if one.frame_id == "phone")
    chart = _desk_chart(
        frame,
        [ColophonBar("Space Exploration", 4, 15), ColophonBar("News", 9, 20)],
        "#111111",
        "#ffffff",
    )
    assert chart is not None and chart.src is not None
    svg = urllib.parse.unquote(chart.src.split(",", 1)[1])
    for name in ("Space Exploration", "News"):
        m = re.search(rf'font-size="14"[^>]*>{name}</text><rect x="(\d+)"', svg)
        assert m is not None, name
        assert int(m.group(1)) >= len(name) * 7, (name, m.group(1))


def test_a_continuation_mark_is_only_a_continued_story_body() -> None:
    """A new story card or another story's body never claims Continued from the page before."""
    from app.curated.contracts.page_plan import Primitive
    from app.curated.flow.columns import Item
    from app.curated.flow.pour.pour_section import _is_continuation
    from app.curated.flow.pour.pour_state import _PageState

    previous = _PageState(
        n=3,
        y=0,
        primitives=[
            Primitive(
                type="rule",
                role="rule",
                x_px=0,
                y_px=0,
                w_px=100,
                h_px=1,
                item_id="story-a",
                group_id="body:4",
            )
        ],
    )
    assert _is_continuation(
        previous, Item(kind="line", height_px=20, item_id="story-a", group_id="body:5")
    )
    assert not _is_continuation(
        previous, Item(kind="box", height_px=20, item_id="story-a", group_id="card")
    )
    assert not _is_continuation(
        previous, Item(kind="line", height_px=20, item_id="story-b", group_id="body:1")
    )
    opened = _PageState(
        n=3,
        y=0,
        primitives=[
            Primitive(
                type="rule",
                role="rule",
                x_px=0,
                y_px=0,
                w_px=100,
                h_px=1,
                open_item_id="story-c",
                group_id=None,
            )
        ],
    )
    assert _is_continuation(
        opened, Item(kind="box", height_px=20, item_id="story-c", group_id="card")
    )
    assert _is_continuation(
        opened, Item(kind="line", height_px=20, item_id="story-c", group_id="body:1")
    )
