"""Desk-aware editor integrates the rules with the partition."""

from dataclasses import replace

from app.curated.editor import edit
from app.curated.editor.modes import read_cost
from tests.test_curated_editor import edition, facts


def test_explicit_desks_classify_items_and_record_reasons() -> None:
    pool = [facts("short", minutes=4), facts("long", minutes=15), facts("video", kind="video")]
    plan = edit(replace(edition(*pool), source_desks={}))
    assert [d.desk_id for d in plan.desks] == ["news", "local", "watching", "long_reads", "more"]
    assert {i: r.code for i, r in plan.desk_reasons.items()} == {
        "short": "desk.kind",
        "long": "desk.length",
        "video": "desk.kind",
    }
    assert {i: d.desk_id for d in plan.desks for i in d.item_ids} == {
        "short": "news",
        "long": "long_reads",
        "video": "watching",
    }


def test_excerpt_is_not_a_feature_and_pairings_stay_within_their_desks() -> None:
    pool = [
        facts("excerpt", minutes=10, extent="excerpt", picture=True),
        facts("long", minutes=15),
        facts("short", minutes=4),
    ]
    plan = edit(replace(edition(*pool), source_desks={}))
    assert "excerpt" not in {f.item_id for f in plan.features}
    owners = {item: desk.desk_id for desk in plan.desks for item in desk.item_ids}
    for pairing in plan.pairings:
        assert all(owners[item] == owners[pairing.feature_id] for item in pairing.item_ids)


def test_unused_share_is_pooled_without_exceeding_desk_cap() -> None:
    pool = [facts(f"short{i}", minutes=4) for i in range(20)]
    plan = edit(replace(edition(*pool), source_desks={}))
    news = next(d for d in plan.desks if d.desk_id == "news")
    by_id = {item.item_id: item for item in pool}
    assert news.given_minutes == sum(read_cost(by_id[f.item_id], f.mode) for f in plan.features)
    assert news.usual_minutes < news.given_minutes <= 36
    assert any(reason.code == "pooled" for reason in news.reasons)


def test_more_is_counted_by_source_and_fact_desk() -> None:
    pool = [facts(f"short{i}", minutes=4) for i in range(100)]
    pool += [facts(f"long{i}", minutes=15) for i in range(100)]
    plan = edit(replace(edition(*pool), source_desks={}))
    assert {entry.desk_id for entry in plan.rundown_more} == {"news", "long_reads"}
    for entry in plan.rundown_more:
        assert all(
            plan.desk_reasons[item].params["desk"] == entry.desk_id for item in entry.item_ids
        )
