"""Proof 3 press-clock contract: instants, paper calendar dates, scheduler policy."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from pydantic import SecretStr

from app.config import Settings
from app.core.scheduler_policy import (
    DEFAULT_GRACE_FLOOR,
    DEFAULT_LEAD,
    SchedulerPolicy,
)
from app.main import create_app
from app.services.clock import SYSTEM_CLOCK, Clock, resolve_now, utcnow
from app.services.edition_day import (
    EditionDateUnavailable,
    local_date,
    paper_local_date,
    paper_timezone,
)
from tests.clock_fakes import FixedClock, SteppingClock
from tests.test_main import make_settings

NY = {"schema": 1, "days": [1, 2, 3, 4, 5], "time": "23:59", "timezone": "America/New_York"}
TOKYO = {"schema": 1, "days": [1, 2, 3, 4, 5], "time": "07:00", "timezone": "Asia/Tokyo"}


def test_system_clock_and_resolve_now_are_aware_utc() -> None:
    assert SYSTEM_CLOCK.now().tzinfo is UTC
    assert utcnow().tzinfo is UTC
    fixed = FixedClock(datetime(2026, 10, 13, tzinfo=UTC))
    assert resolve_now(None).tzinfo is UTC
    assert resolve_now(fixed.now()) == datetime(2026, 10, 13, tzinfo=UTC)


def test_fixed_and_stepping_clocks_return_the_injected_instants() -> None:
    first = datetime(2026, 10, 13, 6, 59, 30, tzinfo=UTC)
    second = datetime(2026, 10, 14, 6, 59, 30, tzinfo=UTC)
    fixed: Clock = FixedClock(first)
    assert fixed.now() == first
    stepping = SteppingClock(first, second)
    assert [stepping.now(), stepping.now(), stepping.now()] == [first, second, second]
    with pytest.raises(ValueError):
        SteppingClock()


def test_paper_timezone_is_the_valid_schedule_snapshot_or_none() -> None:
    assert paper_timezone(NY) == "America/New_York"
    assert paper_timezone({"timezone": "Mars/Olympus"}) is None
    assert paper_timezone({}) is None


def test_paper_local_date_is_none_for_a_malformed_zone_not_utc() -> None:
    now = datetime(2026, 10, 13, 6, 59, 30, tzinfo=UTC)
    assert paper_local_date(now, NY) == date(2026, 10, 13)
    assert paper_local_date(now, {"timezone": "Mars/Olympus"}) is None


def test_scheduled_and_catchup_dates_use_the_intended_slot_day_across_midnight() -> None:
    # why: 23:59 Oct 13 slot composes at 00:10 Oct 14 in New York · proof3
    slot = datetime(2026, 10, 14, 3, 59, tzinfo=UTC)
    composed = datetime(2026, 10, 14, 4, 10, tzinfo=UTC)
    assert local_date(now=composed, schedule=NY, trigger="schedule", slot=slot) == date(
        2026, 10, 13
    )
    assert local_date(now=composed, schedule=NY, trigger="catchup", slot=slot) == date(2026, 10, 13)


def test_manual_date_uses_the_composed_instant_not_the_slot() -> None:
    composed = datetime(2026, 10, 14, 4, 10, tzinfo=UTC)
    slot = datetime(2026, 10, 14, 3, 59, tzinfo=UTC)
    assert local_date(now=composed, schedule=NY, trigger="manual") == date(2026, 10, 14)
    assert local_date(now=composed, schedule=NY, trigger="manual", slot=slot) == date(2026, 10, 14)


def test_dst_gap_and_fold_slots_keep_their_papers_calendar_day() -> None:
    # why: NY 02:30 gap fires at transition; 01:30 fold fires at first occurrence · proof3
    gap = datetime(2026, 3, 8, 7, 0, tzinfo=UTC)
    fold = datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    assert local_date(now=gap + timedelta(hours=2), schedule=NY, trigger="schedule", slot=gap) == (
        date(2026, 3, 8)
    )
    assert local_date(
        now=fold + timedelta(hours=2), schedule=NY, trigger="schedule", slot=fold
    ) == date(2026, 11, 1)


def test_malformed_zone_and_missing_slot_raise_typed_unavailable() -> None:
    now = datetime(2026, 10, 13, 6, 59, 30, tzinfo=UTC)
    with pytest.raises(EditionDateUnavailable) as malformed:
        local_date(now=now, schedule={"timezone": "Mars/Olympus"}, trigger="manual")
    assert malformed.value.code == "edition_date_unavailable"
    with pytest.raises(EditionDateUnavailable):
        local_date(now=now, schedule=NY, trigger="schedule", slot=None)


def test_pinned_timezone_keeps_a_running_jobs_old_zone_day() -> None:
    slot = datetime(2026, 10, 13, 22, 30, tzinfo=UTC)
    composed = datetime(2026, 10, 13, 23, 0, tzinfo=UTC)
    assert local_date(
        now=composed,
        schedule=TOKYO,
        trigger="schedule",
        slot=slot,
        pinned_timezone="America/New_York",
    ) == date(2026, 10, 13)
    assert local_date(now=composed, schedule=TOKYO, trigger="schedule", slot=slot) == date(
        2026, 10, 14
    )


def test_scheduler_policy_defaults_and_grace_floor() -> None:
    policy = SchedulerPolicy()
    assert policy.lead == DEFAULT_LEAD == timedelta(minutes=15)
    assert policy.grace_floor == DEFAULT_GRACE_FLOOR == timedelta(minutes=5)
    assert policy.grace == timedelta(minutes=15)
    assert SchedulerPolicy(lead=timedelta(0)).grace == timedelta(minutes=5)
    assert SchedulerPolicy(lead=timedelta(minutes=3)).grace == timedelta(minutes=5)
    assert SchedulerPolicy(lead=timedelta(minutes=20)).grace == timedelta(minutes=20)


def test_on_time_boundary_is_exact_and_one_second_past_is_catchup() -> None:
    policy = SchedulerPolicy()
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    assert policy.is_on_time(slot, slot + policy.grace)
    assert policy.effective_trigger("schedule", slot=slot, now=slot + policy.grace) == "schedule"
    late = slot + policy.grace + timedelta(seconds=1)
    assert not policy.is_on_time(slot, late)
    assert policy.effective_trigger("schedule", slot=slot, now=late) == "catchup"
    assert policy.effective_trigger("catchup", slot=slot, now=slot) == "catchup"
    assert policy.effective_trigger("manual", slot=None, now=late) == "manual"


def test_scheduler_policy_is_typed_settings_plumbing() -> None:
    defaults = Settings(
        database_url="postgresql://user:pw@localhost:5432/dailytea",
        secrets_key=SecretStr("k" * 32),
    )
    assert defaults.ingest_lead_time_minutes == 15
    assert defaults.catchup_grace_minutes == 5
    tuned = Settings(
        database_url="postgresql://user:pw@localhost:5432/dailytea",
        secrets_key=SecretStr("k" * 32),
        ingest_lead_time_minutes=2,
        catchup_grace_minutes=7,
    )
    policy = SchedulerPolicy.from_settings(tuned)
    assert policy.lead == timedelta(minutes=2)
    assert policy.grace == timedelta(minutes=7)
    longer = Settings(
        database_url="postgresql://user:pw@localhost:5432/dailytea",
        secrets_key=SecretStr("k" * 32),
        ingest_lead_time_minutes=20,
        catchup_grace_minutes=10,
    )
    assert SchedulerPolicy.from_settings(longer).grace == timedelta(minutes=20)


def test_create_app_carries_an_injected_clock() -> None:
    clock = FixedClock(datetime(2026, 10, 13, tzinfo=UTC))
    app = create_app(make_settings(), clock=clock)
    assert app.state.clock is clock
