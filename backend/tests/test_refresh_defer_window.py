"""A source deferral never outlives the source's own retention window (ADR-0091 am. 03 §2).

A feed keeps a fixed depth of items; the span they cover is the source's observable window.
A 300 s `next_fetch_at` on a source whose feed turns over in two minutes would silently lose
the items offered when the deadline cut it. So the window is estimated from the source's own
item history (published cadence x depth) and a deferral that would pass it becomes a priority
backfill: fetched at once, or (when the backfill is cut too) checked again inside the window.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Any, cast

from app.services import refresh_defer
from thedailytea_sdk import story_pending

NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)


def test_the_window_is_the_observed_span_plus_one_cadence() -> None:
    """Five items a minute apart: the feed's depth covers four minutes; one more gap is the edge."""
    moments = [NOW - dt.timedelta(minutes=n) for n in range(5)]
    window = story_pending.window_for_moments(moments)
    assert window == dt.timedelta(minutes=5)


def test_a_window_needs_two_dated_items_and_is_clamped() -> None:
    assert story_pending.window_for_moments([]) is None
    assert story_pending.window_for_moments([NOW]) is None
    seconds_apart = [NOW, NOW + dt.timedelta(seconds=20)]
    assert story_pending.window_for_moments(seconds_apart) == dt.timedelta(minutes=1)
    months_apart = [NOW, NOW + dt.timedelta(days=90)]
    assert story_pending.window_for_moments(months_apart) == dt.timedelta(days=30)


def test_a_deferral_inside_the_window_waits_the_normal_delay() -> None:
    plan = refresh_defer.deferral_plan(
        now=NOW, delay_s=refresh_defer.DEFER_AFTER_S, window_s=6 * 60 * 60.0
    )
    assert plan.next_check_at == NOW + dt.timedelta(seconds=refresh_defer.DEFER_AFTER_S)
    assert plan.reason == "deferred"
    assert plan.backfill is False


def test_a_deferral_past_the_window_backfills_now_with_priority() -> None:
    """A two-minute feed window cannot wait 300 s: the planned next check would lose the items."""
    plan = refresh_defer.deferral_plan(now=NOW, delay_s=refresh_defer.DEFER_AFTER_S, window_s=120.0)
    assert plan.next_check_at == NOW, "the source is due now, not in 300 s"
    assert plan.reason == "backfill_priority"
    assert plan.backfill is True


def test_an_unknown_window_keeps_the_plain_deferral() -> None:
    plan = refresh_defer.deferral_plan(now=NOW, delay_s=refresh_defer.DEFER_AFTER_S, window_s=None)
    assert plan.next_check_at == NOW + dt.timedelta(seconds=refresh_defer.DEFER_AFTER_S)
    assert plan.reason == "deferred"


def test_a_second_backfill_is_bounded_inside_the_window() -> None:
    """A backfill that is cut again must still check again before the items fall out."""
    plan = refresh_defer.deferral_plan(
        now=NOW,
        delay_s=refresh_defer.DEFER_AFTER_S,
        window_s=120.0,
        allow_backfill=False,
    )
    assert plan.next_check_at is not None
    assert NOW < plan.next_check_at <= NOW + dt.timedelta(seconds=120.0)
    assert plan.reason == "deferred_bounded"


def test_a_recut_backfill_waits_half_the_window() -> None:
    """The re-cut delay is min(300, window/2): a 120 s window waits 60 s, not 300 s."""
    plan = refresh_defer.deferral_plan(
        now=NOW,
        delay_s=refresh_defer.DEFER_AFTER_S,
        window_s=120.0,
        allow_backfill=False,
    )
    assert plan.next_check_at == NOW + dt.timedelta(seconds=60)
    assert plan.delay_s == 60.0
    assert plan.reason == "deferred_bounded"
    assert plan.backfill is False


def test_a_recut_backfill_keeps_the_five_second_floor() -> None:
    """Half of a tiny window would be a busy loop: the floor is MIN_BOUNDED_DELAY_S."""
    plan = refresh_defer.deferral_plan(
        now=NOW,
        delay_s=refresh_defer.DEFER_AFTER_S,
        window_s=4.0,
        allow_backfill=False,
    )
    assert plan.next_check_at == NOW + dt.timedelta(seconds=refresh_defer.MIN_BOUNDED_DELAY_S)
    assert plan.delay_s == refresh_defer.MIN_BOUNDED_DELAY_S


@dataclass
class _Source:
    id: uuid.UUID
    enabled: bool = True


@dataclass
class _Linked:
    source: _Source
    alias: str = ""
    muted: bool = False
    last_run_status: str | None = None
    last_run_at: dt.datetime | None = None
    last_success_at: dt.datetime | None = None


def test_due_sources_are_ordered_oldest_owed_first() -> None:
    """Fair ordering: the source unfetched longest is scheduled first, not whichever came first."""
    recent, old, never = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    linked = [
        _Linked(_Source(recent), "recent", last_success_at=NOW - dt.timedelta(minutes=5)),
        _Linked(_Source(old), "old", last_success_at=NOW - dt.timedelta(days=3)),
        _Linked(_Source(never), "never", last_success_at=None),
    ]
    due = refresh_defer.due_source_ids(cast(Any, linked), None, now=NOW, not_before={})
    assert due == [old, recent, never]


async def test_record_deferrals_bounds_a_short_window_and_names_the_backfill(monkeypatch) -> None:
    recorded: list[tuple[uuid.UUID, dt.datetime]] = []
    repo = _FakeRepo(recorded)
    source_id = uuid.uuid4()
    # Five items thirty seconds apart: the window is 150 s, shorter than the 300 s delay.
    repo.moments[source_id] = [NOW - dt.timedelta(seconds=30 * n) for n in range(5)]
    monkeypatch.setattr(refresh_defer, "SourceDeferRepository", lambda *a, **k: repo)
    backfill = await refresh_defer.record_deferrals(
        cast(Any, lambda: _FakeSession()),
        user_id=uuid.uuid4(),
        source_ids=[source_id],
        now=NOW,
    )
    assert backfill == [source_id]
    assert recorded == [(source_id, NOW)], "a deferral past the window must be due now"


async def test_record_deferrals_keeps_the_delay_when_the_window_is_long(monkeypatch) -> None:
    recorded: list[tuple[uuid.UUID, dt.datetime]] = []
    repo = _FakeRepo(recorded)
    source_id = uuid.uuid4()
    repo.moments[source_id] = [NOW - dt.timedelta(hours=n) for n in range(8)]
    monkeypatch.setattr(refresh_defer, "SourceDeferRepository", lambda *a, **k: repo)
    backfill = await refresh_defer.record_deferrals(
        cast(Any, lambda: _FakeSession()),
        user_id=uuid.uuid4(),
        source_ids=[source_id],
        now=NOW,
    )
    assert backfill == []
    assert recorded == [(source_id, NOW + dt.timedelta(seconds=refresh_defer.DEFER_AFTER_S))]


class _FakeRepo:
    def __init__(self, recorded: list[tuple[uuid.UUID, dt.datetime]]) -> None:
        self.recorded = recorded
        self.moments: dict[uuid.UUID, list[dt.datetime]] = {}

    async def recent_published(
        self, source_ids: list[uuid.UUID], limit: int = 50
    ) -> dict[uuid.UUID, list[dt.datetime]]:
        return {sid: self.moments.get(sid, [])[:limit] for sid in source_ids}

    async def set_next_fetch_at(self, source_id: uuid.UUID, when: dt.datetime | None) -> None:
        assert when is not None
        self.recorded.append((source_id, when))


class _FakeSession:
    async def __aenter__(self) -> _FakeSession:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def commit(self) -> None:
        return None
