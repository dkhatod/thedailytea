"""A reader states a section's room, whether it prints, and its order (ADR-0138).

The engine already read `desk_rooms`; hiding and order are the new halves. These tests use the
real style and the real editor, so a red test names one rule and no network day.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for, open_desks
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts

STYLE = load_style("magazine")


def topic_story(topic: str):
    return build_facts(
        StoredVersion(
            item_id=f"i-{topic}",
            version_id=f"v-{topic}",
            source_id="Google News",
            plugin_id="google_news",
            type="article",
            payload={
                "title": f"A {topic} story",
                "url": "https://news.google.com/rss/articles/CBMi",
                "summary": "From The Wire.",
                "topics": [topic],
            },
            title=f"A {topic} story",
            url="https://news.google.com/rss/articles/CBMi",
            outlet="The Wire",
        )
    )


def test_a_hidden_section_is_not_an_open_desk() -> None:
    assert "technology" in {row.id for row in open_desks(STYLE)}
    hidden = {row.id for row in open_desks(STYLE, hidden={"technology"})}
    assert "technology" not in hidden


def test_the_fallback_desk_cannot_be_hidden() -> None:
    fallback = next(row.id for row in STYLE.desks if row.fallback)
    assert fallback in {row.id for row in open_desks(STYLE, hidden={fallback})}


def test_a_readers_order_moves_a_section_and_the_rest_keep_the_styles_order() -> None:
    base = [row.id for row in open_desks(STYLE)]
    moved = [row.id for row in open_desks(STYLE, order={"listening": 0})]
    assert moved[0] == "listening"
    assert [one for one in moved if one != "listening"] == [
        one for one in base if one != "listening"
    ]


def test_a_hidden_sections_story_goes_strictly_to_more_and_says_why() -> None:
    item = topic_story("technology")
    shown, _ = desk_for(item, {}, HOUSE_RULE, STYLE)
    assert shown == "technology"
    desk, reason = desk_for(item, {}, HOUSE_RULE, STYLE, hidden={"technology"})
    assert desk == "more"
    assert (reason.kind, reason.code) == ("desk", "desk.hidden")
    assert reason.params == {"desk": "technology", "into": "more"}


def test_an_opted_in_section_opens_for_a_reader_who_shows_it() -> None:
    """Long reads ships hidden; a reader's room for it is the choice that opens it."""
    assert "long_reads" not in {row.id for row in open_desks(STYLE)}
    assert "long_reads" in {row.id for row in open_desks(STYLE, {"long_reads": "usual"})}


def test_the_plan_prints_no_hidden_desk_and_follows_the_readers_order() -> None:
    pool = [facts("short", minutes=4), facts("video", kind="video")]
    base = replace(edition(*pool), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"youtube"}), desk_order={"listening": 0}))
    ids = [d.desk_id for d in plan.desks]
    assert "youtube" not in ids
    assert ids[0] == "listening"


# --- the service: what a reader may state, and what the editor reads ------------------


def test_choices_become_the_editors_rooms_hides_and_order() -> None:
    from app.repositories.profile_desks import DeskChoice
    from app.services.paper_desks import editor_choices

    got = editor_choices(
        [
            DeskChoice("technology", "more", False, 1),
            DeskChoice("world", "usual", True, None),
            DeskChoice("long_reads", "usual", False, 0),
        ]
    )
    assert got.rooms == {"technology": "more", "long_reads": "usual"}
    assert got.hidden == frozenset({"world"})
    assert got.order == {"technology": 1, "long_reads": 0}


def test_a_choice_the_style_cannot_honour_is_refused_with_a_fix() -> None:
    import pytest

    from app.repositories.profile_desks import DeskChoice
    from app.services.paper_desks import validate

    fallback = next(row.id for row in STYLE.desks if row.fallback)
    for bad, words in [
        (DeskChoice("no_such_desk", "usual", False, None), "unknown section"),
        (DeskChoice("news", "loads", False, None), "is not one of"),
        (DeskChoice(fallback, "usual", True, None), "cannot be hidden"),
    ]:
        with pytest.raises(ValueError, match=words):
            validate([bad], STYLE)
    with pytest.raises(ValueError, match="twice"):
        validate([DeskChoice("news", "usual", False, 0)] * 2, STYLE)


def test_a_new_style_desk_is_a_valid_choice_with_no_code_change() -> None:
    """Second consumer: the section list is the style's, so data alone makes a section choosable."""
    from app.repositories.profile_desks import DeskChoice
    from app.services.paper_desks import validate

    for row in STYLE.desks:
        assert validate([DeskChoice(row.id, "less", False, None)], STYLE)
