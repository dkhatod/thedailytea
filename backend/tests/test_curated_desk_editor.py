"""Desk-aware editor integrates the rules with the partition."""

from dataclasses import replace

from app.curated.editor import PRESETS
from app.curated.editor.modes import printed_cost
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts


def test_explicit_desks_classify_items_and_record_reasons() -> None:
    pool = [facts("short", minutes=4), facts("long", minutes=15), facts("video", kind="video")]
    plan = edit(replace(edition(*pool), source_desks={}))
    # Long reads is opt-in (ruling D131), so an unasked paper places no item on it.
    assert [d.desk_id for d in plan.desks] == [
        "news",
        "world",
        "local",
        "watching",
        "youtube",
        "listening",
        "more",
    ]
    assert {i: r.code for i, r in plan.desk_reasons.items()} == {
        "short": "desk.kind",
        "long": "desk.kind",
        "video": "desk.kind",
    }
    assert {i: d.desk_id for d in plan.desks for i in d.item_ids} == {
        "short": "news",
        "long": "news",
        "video": "youtube",
    }


def test_listening_desk_owns_listen_kinds_and_keeps_empty_desks() -> None:
    pool = [facts("pod", kind="podcast"), facts("album", kind="album"), facts("song", kind="track")]
    plan = edit(replace(edition(*pool), source_desks={}))
    assert [desk.desk_id for desk in plan.desks] == [
        "news",
        "world",
        "local",
        "watching",
        "youtube",
        "listening",
        "more",
    ]
    listening = next(desk for desk in plan.desks if desk.desk_id == "listening")
    assert listening.format == "digest"
    assert set(listening.item_ids) == {item.item_id for item in pool}
    assert all(desk.empty == "no_new_items" for desk in plan.desks if desk.desk_id != "listening")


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


def test_lead_can_exceed_cap_but_other_items_cannot_add_to_it() -> None:
    # ADR-0088 a10 §1: the ledger prints 0.75 min for the 50-minute brief, but the
    # selector reserves stated minutes, so the second item still exceeds the desk room.
    # Stories7 groups by title and deck: the two must read as two stories, not one (the
    # default fixture titles share three of four tokens and merge at 0.75 > MIN_SCORE).
    lead = facts("lead", title="Ferry strike ends", minutes=50)
    same_desk = facts("another", title="Library hours extended", minutes=15, source="src2")
    preset = PRESETS["Weekend"].model_copy(update={"articles": "full"})
    plan = edit(
        replace(
            edition(
                lead,
                same_desk,
                preset=preset,
                favourites=(["src1:ana-ruiz"], []),
                desk_rooms={"long_reads": "usual"},
            ),
            source_desks={},
        )
    )
    assert plan.lead == "lead"
    desk = next(d for d in plan.desks if d.desk_id == "long_reads")
    by_id = {item.item_id: item for item in (lead, same_desk)}
    assert desk.given_minutes == sum(
        printed_cost(by_id[item_id], mode, 238)
        for item_id, mode in ((f.item_id, f.mode) for f in plan.features)
        if item_id in desk.features
    )
    assert "another" not in desk.features


def test_unused_share_is_pooled_without_exceeding_desk_cap() -> None:
    # ADR-0088 a10 §1: state enough printed words to spend the room, so the unused
    # share really is pooled. A 200-word brief now costs 0.75 min, not its 4 source minutes.
    # Two reading desks: pooling needs a second desk with room to pool into (the Long reads
    # desk is opt-in, ruling D131, so the test asks for it).
    pool = [facts(f"short{i}", minutes=4, words=1000, ways=2) for i in range(20)]
    plan = edit(replace(edition(*pool, desk_rooms={"long_reads": "usual"}), source_desks={}))
    news = next(d for d in plan.desks if d.desk_id == "news")
    by_id = {item.item_id: item for item in pool}
    # ADR-0088 a10 §1: the desk's room holds the exact printed minutes, not the
    # selector's whole-minute reserve and not every desk's features added together.
    assert news.given_minutes == sum(
        printed_cost(by_id[f.item_id], f.mode, 238)
        for f in plan.features
        if plan.desk_reasons[f.item_id].params["desk"] == "news"
    )
    assert news.usual_minutes < news.given_minutes <= 36
    assert any(reason.code == "pooled" for reason in news.reasons)


def test_more_is_counted_by_source_and_fact_desk() -> None:
    pool = [facts(f"short{i}", minutes=4) for i in range(100)]
    pool += [facts(f"long{i}", minutes=15) for i in range(100)]
    plan = edit(replace(edition(*pool), source_desks={}))
    # ADR-0088 a10 §1: the ledger prints the shorter briefs' real cost, but the
    # selector reserves stated minutes, so News still has a remainder too.
    assert {entry.desk_id for entry in plan.rundown_more} == {"news"}
    for entry in plan.rundown_more:
        assert all(
            plan.desk_reasons[item].params["desk"] == entry.desk_id for item in entry.item_ids
        )
