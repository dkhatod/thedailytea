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
