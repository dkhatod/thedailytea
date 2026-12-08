"""Every Google News section has a desk that claims it (ADR-0134 §1.1): the paper prints a
followed Technology feed in a Technology room, not in the general flow.

The topic list is the plugin's own (`TOPICS`); the desk rows are style data. The test reads both,
so adding a section to the plugin without a desk row, or a desk row with a mistyped word, is red.
Second consumer: a style row added by data alone claims a topic no code names.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from app.plugins.host import PluginHost
from tests.feeds import REPO_ROOT


def _topics() -> tuple[str, ...]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    module = next(p for p in loaded if p.manifest.id == "google_news").module
    return tuple(module.TOPICS)


def _wire(topic: str) -> StoredVersion:
    payload: dict[str, object] = {
        "title": f"A {topic} story",
        "url": "https://news.google.com/rss/articles/CBMi",
        "summary": "From The Wire.",
        "topics": [topic],
        "coverage": {"outlets": ["The Wire", "The Post"]},
    }
    return StoredVersion(
        item_id=f"i-{topic}",
        version_id=f"v-{topic}",
        source_id="Google News",
        plugin_id="google_news",
        type="article",
        payload=payload,
        title=str(payload["title"]),
        url=str(payload["url"]),
        outlet="The Wire",
    )


@pytest.mark.parametrize("topic", _topics())
def test_each_google_news_section_has_its_own_desk(topic: str) -> None:
    style = load_style("magazine")
    desk, reason = desk_for(build_facts(_wire(topic.lower())), {}, HOUSE_RULE, style)
    assert (desk, reason.code) == (topic.lower(), "desk.topic")
    row = style.desk_row(desk)
    assert row is not None and not row.hidden
    assert row.parent == "news"


def test_an_empty_topic_room_is_not_named_on_the_quiet_line() -> None:
    """Second consumer: the mute is a row flag, so the quiet line stays short by data alone."""
    from app.curated.contracts.editorial import DeskPlan, EditorialPlan
    from app.curated.flow.furniture.desk_contents import quiet_sentence

    style = load_style("magazine")
    empty = [
        DeskPlan.model_construct(desk_id=d, name=d.title(), format="wire", empty="no_new_items")
        for d in ("news", "technology")
    ]
    plan = EditorialPlan.model_construct(desks=empty)
    assert quiet_sentence(style, plan) == "News is quiet today."
    # A style can mute another section without changing the renderer.
    rows = tuple(
        row.model_copy(update={"mute_when_quiet": True}) if row.id == "news" else row
        for row in style.desks
    )
    assert quiet_sentence(style.model_copy(update={"desks": rows}), plan) == ""


def test_naming_an_opt_in_desk_for_a_source_opens_that_desk() -> None:
    """A reader's Section choice for a source is a request for the room, not a hint to ignore."""
    from app.curated.editor.desks import stated_rooms

    style = load_style("magazine")
    row = next(r for r in style.desks if r.id == "long_reads")
    assert row.hidden, "this test needs an opt-in desk"
    item = build_facts(_wire("world"))
    source_desks = {item.source_id: "long_reads"}
    ignored, _ = desk_for(item, source_desks, HOUSE_RULE, style)
    opened, reason = desk_for(
        item, source_desks, HOUSE_RULE, style, rooms=stated_rooms(source_desks)
    )
    assert ignored != "long_reads"
    assert (opened, reason.code) == ("long_reads", "desk.stated")
