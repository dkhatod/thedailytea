"""A hidden section's winning claim is placed on More, never promoted (roadmap #129 item 2).

Assignment precedes claims: an open source desk stands, a hidden source desk goes to More, and a
stale or never-opened one claims nothing. Otherwise claims are compared before visibility, so a
hidden winner lands on the residual desk, a hidden loser leaves the open winner eligible. Exclusions
and source mutes are applied first: their items have no desk, never More, and are never hidden.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.core.item_ref import ItemRef
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for, desk_items
from app.curated.editor.types import EditError
from app.repositories.edition_pool import PoolCandidate
from app.repositories.edition_sources import Source
from app.services.source_cap import SOURCE_POOL_CAP, cap_source_pool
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


def test_exclusion_and_mute_have_no_home_while_hiding_goes_to_more() -> None:
    hidden_item = _topic_story("technology")
    kept = facts("kept", kind="article", minutes=4, source="src2")
    excluded = facts("excluded", kind="article", minutes=4, source="src3")
    same_source = facts("same_source", kind="article", minutes=4, source="src3")
    muted = facts("muted", kind="article", minutes=4, source="src4")
    muted_peer = facts("muted_peer", kind="article", minutes=4, source="src4")
    routing = {
        "source_desks": {},
        "cut_rule": HOUSE_RULE,
        "style": STYLE,
        "rooms": {},
        "hidden": {"technology"},
        "order": {},
        "excluded": {excluded.item_id},
        "muted_sources": {muted.source_id},
    }
    assert [desk_for(item, {}, HOUSE_RULE, STYLE)[0] for item in (excluded, muted)] == [
        "news",
        "news",
    ]
    items = [hidden_item, kept, excluded, same_source, muted, muted_peer]
    more = desk_items(items, desk="more", **routing)
    assert hidden_item.item_id in more
    assert kept.item_id not in more
    every: set[str] = set()
    for row in STYLE.desks:
        every |= set(desk_items(items, desk=row.id, **routing))
    assert every == {hidden_item.item_id, kept.item_id, same_source.item_id}
    assert excluded.item_id not in every
    assert muted.item_id not in every
    assert muted_peer.item_id not in every
    assert desk_for(hidden_item, {}, HOUSE_RULE, STYLE, hidden={"technology"})[0] == "more"
    with pytest.raises(EditError):
        desk_for(excluded, {}, HOUSE_RULE, STYLE, excluded={excluded.item_id})
    with pytest.raises(EditError):
        desk_for(muted, {}, HOUSE_RULE, STYLE, muted_sources={muted.source_id})


def test_a_hidden_assignment_whose_claim_loses_to_the_open_winner_still_goes_to_more() -> None:
    item = _topic_story("technology")
    desk, reason = desk_for(item, {item.source_id: "news"}, HOUSE_RULE, STYLE, hidden={"news"})
    assert (desk, reason.code) == ("more", "desk.hidden")
    assert reason.params == {"desk": "news", "into": "more"}


def test_plan_keeps_a_capped_excluded_item_out_of_every_desk_including_more() -> None:
    now = datetime(2026, 11, 15, 7, 0, tzinfo=UTC)
    source_id = uuid.uuid4()
    ids = {"hidden": uuid.uuid4(), "kept": uuid.uuid4(), "excluded": uuid.uuid4()}
    hidden_item = _topic_story("technology").model_copy(update={"item_id": str(ids["hidden"])})
    kept = facts(str(ids["kept"]), kind="article", minutes=4, source="src2")
    excluded = facts(str(ids["excluded"]), kind="article", minutes=4, source="src2")
    source = Source(source_id, "Source", "a", 1, ())

    def candidate(item_id: uuid.UUID, age: timedelta) -> PoolCandidate:
        ref = ItemRef(item_id, uuid.uuid4(), None, now - age, now, "a", "article")
        return PoolCandidate(ref, source_id, "x", None, {}, content_hash=b"\x03" * 32)

    candidates = [
        candidate(ids["excluded"], timedelta(days=2)),
        *(candidate(uuid.uuid4(), timedelta(minutes=n)) for n in range(SOURCE_POOL_CAP)),
        candidate(ids["kept"], timedelta(minutes=1)),
        candidate(ids["hidden"], timedelta(0)),
    ]
    capped, left_out = cap_source_pool(candidates, [source])
    assert str(ids["excluded"]) in {str(entry["item_id"]) for entry in left_out}
    reasons = [entry["reason"] for entry in left_out]
    assert all(
        isinstance(reason, dict) and reason.get("code") == "pool.source_cap" for reason in reasons
    )
    kept_ids = {str(one.ref.item_id) for one in capped}
    routed = [item for item in (hidden_item, kept, excluded) if item.item_id in kept_ids]
    base = replace(edition(*routed), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
    by_desk = {desk.desk_id: list(desk.item_ids) for desk in plan.desks}
    assert hidden_item.item_id in by_desk["more"]
    assert hidden_item.item_id not in by_desk["news"]
    assert kept.item_id in by_desk["news"]
    placed = set().union(*by_desk.values()) | {feature.item_id for feature in plan.features}
    assert excluded.item_id not in placed
