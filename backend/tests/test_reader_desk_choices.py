"""A reader states a section's room, whether it prints, and its order (ADR-0138).

The engine already read `desk_rooms`; hiding and order are the new halves. These tests use the
real style and the real editor, so a red test names one rule and no network day.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for, desk_items, open_desks
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts

STYLE = load_style("magazine")


def _topic_story(topic: str):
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
    item = _topic_story("technology")
    shown, _ = desk_for(item, {}, HOUSE_RULE, STYLE)
    assert shown == "technology"
    desk, reason = desk_for(item, {}, HOUSE_RULE, STYLE, hidden={"technology"})
    assert desk == "more"
    assert (reason.kind, reason.code) == ("desk", "desk.hidden")
    assert reason.params == {"desk": "technology", "into": "more"}


def test_a_hidden_winner_with_no_runner_up_goes_to_more() -> None:
    item = facts("v", kind="video", minutes=4)
    desk, reason = desk_for(item, {}, HOUSE_RULE, STYLE, hidden={"youtube"})
    assert (desk, reason.code) == ("more", "desk.hidden")
    assert reason.params == {"desk": "youtube", "into": "more"}


def test_a_hidden_losing_claim_leaves_the_open_winner_eligible() -> None:
    item = _topic_story("technology")
    desk, reason = desk_for(item, {}, HOUSE_RULE, STYLE, hidden={"news"})
    assert (desk, reason.code) == ("technology", "desk.topic")
    assert "into" not in reason.params


def test_a_valid_open_source_assignment_beats_a_hidden_topical_match() -> None:
    item = _topic_story("technology")
    desk, reason = desk_for(
        item, {item.source_id: "news"}, HOUSE_RULE, STYLE, hidden={"technology"}
    )
    assert (desk, reason.code) == ("news", "desk.stated")
    assert reason.params == {"desk": "news"}


def test_a_source_assigned_to_a_hidden_desk_goes_to_more_even_with_an_open_match() -> None:
    item = _topic_story("technology")
    desk, reason = desk_for(
        item, {item.source_id: "technology"}, HOUSE_RULE, STYLE, hidden={"technology"}
    )
    assert (desk, reason.code) == ("more", "desk.hidden")
    assert reason.params == {"desk": "technology", "into": "more"}


def test_a_hidden_source_assignment_goes_to_more_even_when_its_desk_claims_nothing() -> None:
    item = facts("a", kind="article", minutes=4)
    desk, reason = desk_for(item, {"src1": "technology"}, HOUSE_RULE, STYLE, hidden={"technology"})
    assert (desk, reason.code) == ("more", "desk.hidden")
    assert reason.params == {"desk": "technology", "into": "more"}


def test_unset_and_stale_source_assignments_leave_the_open_claim_in_place() -> None:
    item = _topic_story("technology")
    for source_desks in ({}, {item.source_id: None}):
        desk, reason = desk_for(item, source_desks, HOUSE_RULE, STYLE)
        assert (desk, reason.code) == ("technology", "desk.topic")
    stale, stale_reason = desk_for(item, {item.source_id: "no_such_desk"}, HOUSE_RULE, STYLE)
    assert (stale, stale_reason.code) == ("technology", "desk.fallback")
    assert stale_reason.params == {"stated": "no_such_desk", "desk": "technology"}


def test_a_source_assigned_to_a_never_opened_opt_in_desk_keeps_the_open_claim() -> None:
    item = facts("lr", kind="article", minutes=16)
    desk, reason = desk_for(item, {"src1": "long_reads"}, HOUSE_RULE, STYLE)
    assert (desk, reason.code) == ("news", "desk.fallback")
    assert reason.params == {"stated": "long_reads", "desk": "news"}
    opened, opened_reason = desk_for(
        item, {"src1": "long_reads"}, HOUSE_RULE, STYLE, rooms={"long_reads": "usual"}
    )
    assert (opened, opened_reason.code) == ("long_reads", "desk.stated")


def test_another_hidden_desk_and_residual_id_take_the_same_rule_from_style_data() -> None:
    template = next(row for row in STYLE.desks if row.id == "technology")
    other = template.model_copy(
        update={
            "id": "craft_room",
            "name": "Craft room",
            "claim": (template.claim[0].model_copy(update={"value": "craft"}),),
        }
    )
    residual = next(row for row in STYLE.desks if row.fallback).model_copy(
        update={"id": "the_rest"}
    )
    style = STYLE.model_copy(
        update={
            "desks": tuple(
                residual if row.fallback else other if row.id == "technology" else row
                for row in STYLE.desks
            )
        }
    )
    item = _topic_story("craft")
    desk, reason = desk_for(item, {}, HOUSE_RULE, style, hidden={"craft_room"})
    assert (desk, reason.code) == ("the_rest", "desk.hidden")
    assert reason.params == {"desk": "craft_room", "into": "the_rest"}
    assigned, assigned_reason = desk_for(
        item, {item.source_id: "craft_room"}, HOUSE_RULE, style, hidden={"craft_room"}
    )
    assert (assigned, assigned_reason.code) == ("the_rest", "desk.hidden")
    assert assigned_reason.params == {"desk": "craft_room", "into": "the_rest"}
    open_assigned, open_reason = desk_for(
        item, {item.source_id: "news"}, HOUSE_RULE, style, hidden={"craft_room"}
    )
    assert (open_assigned, open_reason.code) == ("news", "desk.stated")


def test_the_plan_places_a_hidden_winner_in_more_and_not_in_an_open_desk() -> None:
    hidden_item = _topic_story("technology")
    kept = facts("kept", kind="article", minutes=4, source="src2")
    base = replace(edition(hidden_item, kept), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
    by_desk = {desk.desk_id: list(desk.item_ids) for desk in plan.desks}
    assert hidden_item.item_id in by_desk["more"]
    assert hidden_item.item_id not in by_desk["news"]
    assert hidden_item.item_id not in [feature.item_id for feature in plan.features]
    assert kept.item_id in by_desk["news"]


def test_hiding_routes_to_more_while_an_excluded_item_is_never_routed() -> None:
    hidden_item = _topic_story("technology")
    kept = facts("kept", kind="article", minutes=4, source="src2")
    excluded = facts("excluded", kind="article", minutes=4, source="src3")
    pool = [hidden_item, kept]
    routing = {
        "source_desks": {},
        "cut_rule": HOUSE_RULE,
        "style": STYLE,
        "rooms": {},
        "hidden": {"technology"},
        "order": {},
    }
    more = desk_items(pool, desk="more", **routing)
    assert hidden_item.item_id in more
    assert kept.item_id not in more
    every: set[str] = set()
    for row in STYLE.desks:
        every |= set(desk_items(pool, desk=row.id, **routing))
    assert every == {hidden_item.item_id, kept.item_id}
    assert excluded.item_id not in every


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
