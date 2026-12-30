"""A continuation page names the section it continues: a head with a rule and no words is the
ghost test's `ghost.absent` (art-direction §4: "a thin running head after")."""

from __future__ import annotations

from app.curated.contracts.page_plan import Page
from app.curated.flow import cuts_for
from app.curated.flow.furniture.head import RUNNING_HEAD_GROUP, furnish_run
from app.curated.styles import load_style
from tests.curated_editor_fixtures import PRESETS, edit, edition, facts


def _head_words(page: Page) -> str:
    return " ".join(
        line.text
        for one in page.primitives
        if one.group_id == RUNNING_HEAD_GROUP and one.role == "label"
        for line in one.lines
    ).strip()


def test_a_page_that_names_no_section_takes_the_name_of_the_page_before_it() -> None:
    style = load_style()
    pool = [facts("a1"), facts("a2", source="s2")]
    plan = edit(edition(*pool, preset=PRESETS["Morning tea"]), style=style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    named = Page(n=3, role="body", section="news", slack_px=0, feats=["a1"])
    unnamed = Page(n=4, role="body", section="", slack_px=0)
    run = furnish_run(
        style, plan, {item.item_id: item for item in pool}, cuts_for(style), frame, [named, unnamed]
    )
    assert _head_words(run[0]), "the first page names its own section"
    assert _head_words(run[1]) == _head_words(run[0]), "its continuation names the same one"


def test_a_page_that_names_its_own_section_keeps_it() -> None:
    style = load_style()
    pool = [facts("a1")]
    plan = edit(edition(*pool, preset=PRESETS["Morning tea"]), style=style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    first = Page(n=3, role="body", section="news", slack_px=0, feats=["a1"])
    second = Page(n=4, role="body", section="essays", slack_px=0, feats=["a1"])
    run = furnish_run(style, plan, {"a1": pool[0]}, cuts_for(style), frame, [first, second])
    assert _head_words(run[1]) != "" and _head_words(run[1]) != _head_words(run[0])


def test_a_continuation_page_names_the_article_it_continues() -> None:
    """A body continued across pages says the story and the page it came from (F-009/10)."""
    from app.curated.flow import compose
    from tests.curated_editor_fixtures import edition, facts

    style = load_style()
    lead = facts("long", words=2200, minutes=14, title="The long vote on Big Tech")
    plan = edit(edition(lead), style=style)
    composed = compose(
        style=style,
        plan=plan,
        facts={"long": lead},
        cuts=cuts_for(style),
        frame_id="a4",
    )
    body_pages = [
        page
        for page in composed.pages
        if any(
            one.item_id == "long" and (one.group_id or "").startswith("body:")
            for one in page.primitives
        )
    ]
    assert len(body_pages) >= 2, [page.n for page in body_pages]
    first = body_pages[0].n
    later = body_pages[1]
    mark = [
        one
        for one in later.primitives
        if (one.group_id or "") == "continuation:mark"
    ]
    assert len(mark) == 1, [one.group_id for one in later.primitives]
    said = " ".join(line.text for line in mark[0].lines)
    assert "The long vote on Big Tech" in said
    assert f"Continued from page {first}" in said
