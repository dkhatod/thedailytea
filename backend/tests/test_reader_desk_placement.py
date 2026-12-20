"""A hidden section's winning claim is placed on More, never promoted (roadmap #129 item 2).

Assignment precedes claims: an open source desk stands, a hidden source desk goes to More, and a
stale or never-opened one claims nothing. Otherwise claims are compared before visibility, so a
hidden winner lands on the residual desk, a hidden loser leaves the open winner eligible, and a
story excluded before routing never enters any desk.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for, desk_items
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_reader_desk_choices import STYLE
from tests.test_reader_desk_choices import topic_story as _topic_story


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
