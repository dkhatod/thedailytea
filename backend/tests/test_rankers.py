"""MVP rankers (docs/composition.md §3).

**Written before the implementation** (TDD, TASK-DK0003). The ranker contract:

- A ranker **orders**. It does not filter: the output is a permutation of the
  input, nothing dropped, nothing added.
- A ranker **must return a reason for every item**. The contract test enforces
  this for every ranker in the registry.
- A ranker does no I/O: it reads its inputs and returns.

`newest_first`, `soonest_first` and `source_priority` are the MVP rankers.
`source_priority` orders by source priority descending, then newest.
`soonest_first` orders by the item's own time axis (an event's start,
ADR-0037).
"""

from __future__ import annotations

import dataclasses
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.composition.pipeline import ItemRef
from app.rankers import RankContext, Ranked, get_ranker
from app.rankers.registry import RANKERS

NOW = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
PROFILE = uuid.uuid4()


def ref(minutes_ago: int, alias: str, published: datetime | None = None) -> ItemRef:
    return ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url=f"https://example.com/{alias}/{minutes_ago}",
        published_at=published or (NOW - timedelta(minutes=minutes_ago)),
        first_seen_at=NOW - timedelta(minutes=minutes_ago),
        source_alias=alias,
        kind="article",
    )


def ctx(priorities: dict[str, int] | None = None) -> RankContext:
    return RankContext(
        section_key="lead",
        now=NOW,
        profile_id=PROFILE,
        source_priorities=priorities or {},
    )


async def rank_all(
    candidates: list[ItemRef], context: RankContext | None = None
) -> dict[str, list[Ranked]]:
    """Rank with every registered ranker; the contract test's subject."""
    context = context or ctx()
    return {name: await r.rank(candidates, context) for name, r in RANKERS.items()}


# --- Contract: orders, never filters ----------------------------------------


async def test_output_is_a_permutation_of_the_input() -> None:
    candidates = [ref(30, "a"), ref(10, "b"), ref(60, "c")]
    for ranked in (await rank_all(candidates)).values():
        ranked_ids = {r.item_version_id for r in ranked}
        candidate_ids = {c.item_version_id for c in candidates}
        assert ranked_ids == candidate_ids


async def test_every_ranked_item_has_a_non_empty_reason() -> None:
    candidates = [ref(30, "a"), ref(10, "b")]
    for ranked in (await rank_all(candidates)).values():
        assert ranked, "ranker returned no items"
        for item in ranked:
            assert item.reasons, f"ranker returned an item without a reason: {item}"


async def test_single_candidate_survives_with_a_reason() -> None:
    candidates = [ref(5, "solo")]
    for ranked in (await rank_all(candidates)).values():
        assert len(ranked) == 1
        assert ranked[0].reasons


# --- newest_first -----------------------------------------------------------


async def test_newest_first_orders_by_the_window_clock_descending() -> None:
    old, mid, new = ref(120, "old"), ref(60, "mid"), ref(5, "new")
    ranked = await get_ranker("newest_first").rank([old, mid, new], ctx())
    assert [r.item_version_id for r in ranked] == [
        new.item_version_id,
        mid.item_version_id,
        old.item_version_id,
    ]


async def test_newest_first_uses_published_at_over_first_seen() -> None:
    # The window clock is coalesce(published_at, first_seen_at).
    dated_late = ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url="https://example.com/dated",
        published_at=NOW - timedelta(minutes=1),
        first_seen_at=NOW - timedelta(days=3),
        source_alias="a",
        kind="article",
    )
    dated_early = ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url="https://example.com/early",
        published_at=NOW - timedelta(minutes=50),
        first_seen_at=NOW - timedelta(minutes=50),
        source_alias="a",
        kind="article",
    )
    ranked = await get_ranker("newest_first").rank([dated_early, dated_late], ctx())
    assert ranked[0].item_version_id == dated_late.item_version_id


async def test_newest_first_reason_is_rank_newest() -> None:
    ranked = await get_ranker("newest_first").rank([ref(5, "a")], ctx())
    assert any(r["code"] == "rank_newest" for r in ranked[0].reasons)


# --- source_priority --------------------------------------------------------


async def test_source_priority_orders_priority_descending_then_newest() -> None:
    low_new = ref(5, "low")
    low_old = ref(90, "low")
    high_old = ref(45, "high")
    ranked = await get_ranker("source_priority").rank(
        [low_old, low_new, high_old], ctx({"high": 5, "low": 1})
    )
    assert [r.item_version_id for r in ranked] == [
        high_old.item_version_id,
        low_new.item_version_id,
        low_old.item_version_id,
    ]


async def test_source_priority_treats_unknown_alias_as_priority_one() -> None:
    known = ref(50, "known")
    unknown = ref(10, "unknown")
    ranked = await get_ranker("source_priority").rank([unknown, known], ctx({"known": 3}))
    assert ranked[0].item_version_id == known.item_version_id


async def test_source_priority_reason_is_rank_priority() -> None:
    ranked = await get_ranker("source_priority").rank([ref(5, "a")], ctx({"a": 3}))
    assert any(r["code"] == "rank_priority" for r in ranked[0].reasons)


# --- soonest_first ----------------------------------------------------------


def event_ref(minutes_from_now: int, alias: str = "events") -> ItemRef:
    """An `event` candidate whose start is `minutes_from_now` away (negative: past)."""
    starts = NOW + timedelta(minutes=minutes_from_now)
    return ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url=f"https://example.com/event/{minutes_from_now}",
        published_at=None,
        first_seen_at=NOW - timedelta(hours=1),
        source_alias=alias,
        kind="event",
        event_at=starts,
    )


async def test_soonest_first_orders_by_the_events_own_start() -> None:
    later = event_ref(60 * 24 * 5)
    sooner = event_ref(60)
    soonest = event_ref(10)
    ranked = await get_ranker("soonest_first").rank([later, soonest, sooner], ctx())
    assert [r.item_version_id for r in ranked] == [
        soonest.item_version_id,
        sooner.item_version_id,
        later.item_version_id,
    ]


async def test_soonest_first_keeps_undated_items_after_dated_ones() -> None:
    # A mixed section stays stable: an item with no time axis cannot claim a
    # slot ahead of one that names its start.
    article = ref(5, "a")
    event = event_ref(60 * 24 * 30)
    ranked = await get_ranker("soonest_first").rank([article, event], ctx())
    assert [r.item_version_id for r in ranked] == [
        event.item_version_id,
        article.item_version_id,
    ]


async def test_soonest_first_reason_is_rank_soonest_with_the_start() -> None:
    ranked = await get_ranker("soonest_first").rank([event_ref(60)], ctx())
    reason = ranked[0].reasons[0]
    assert reason["code"] == "rank_soonest"
    assert reason["params"] == {
        "section": "lead",
        "starts_at": (NOW + timedelta(minutes=60)).isoformat(),
    }


async def test_newest_first_reads_the_events_own_time_axis() -> None:
    # The window clock is the time axis, so an event an hour away is "newer"
    # than one a month away, whatever the fetch order was.
    soon = event_ref(60)
    far = event_ref(60 * 24 * 30)
    soon = dataclasses.replace(soon, first_seen_at=NOW - timedelta(days=9))
    ranked = await get_ranker("newest_first").rank([far, soon], ctx())
    assert ranked[0].item_version_id == far.item_version_id
    assert ranked[1].item_version_id == soon.item_version_id


# --- Registry ----------------------------------------------------------------


def test_registry_contains_exactly_the_mvp_rankers() -> None:
    assert set(RANKERS) == {"newest_first", "soonest_first", "source_priority"}


def test_get_ranker_rejects_an_unknown_name() -> None:
    with pytest.raises(KeyError):
        get_ranker("decision_model")
