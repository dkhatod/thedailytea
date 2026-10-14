"""`next_compose_at` owner (docs/composition.md §7; TASK-0006 rule L).

**Written before the implementation** (TDD, TASK-DK0003). One function owns
the computation: the composer and any future schedule/timezone write both call
it. Schedules are stored in the owner's timezone ("7am on weekdays" means
their 7am). A bad timezone is skipped and logged, not a crash (principle 4:
fail small) — the function returns `None` and the caller records why.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.services.compose import compute_next_compose_at


def schedule(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema": 1,
        "days": [1, 2, 3, 4, 5],  # ISO weekdays: Monday=1
        "time": "07:00",
        "timezone": "America/New_York",
    }
    base.update(overrides)
    return base


def test_next_slot_today_when_still_before_local_time() -> None:
    # 06:00 UTC on a Tuesday is 01:00 in New York: today's 07:00 slot is ahead.
    now = datetime(2026, 10, 13, 6, 0, tzinfo=UTC)  # a Tuesday
    slot = compute_next_compose_at(schedule(), now)
    assert slot is not None
    assert slot.astimezone(UTC).hour == 11  # 07:00 EDT = 11:00 UTC
    assert slot.astimezone(UTC).day == 13


def test_next_slot_tomorrow_when_local_time_has_passed() -> None:
    # 12:00 UTC on a Tuesday is 08:00 in New York: today's slot is gone.
    now = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
    slot = compute_next_compose_at(schedule(), now)
    assert slot is not None
    assert slot.astimezone(UTC).day == 14


def test_weekend_is_skipped() -> None:
    # Friday 12:00 UTC, weekdays-only schedule: next slot is Monday.
    now = datetime(2026, 10, 16, 12, 0, tzinfo=UTC)  # a Friday
    slot = compute_next_compose_at(schedule(days=[1, 2, 3, 4, 5]), now)
    assert slot is not None
    assert slot.astimezone(UTC).astimezone().weekday() == 0  # Monday


def test_invalid_timezone_is_none_not_raised() -> None:
    # One bad paper must not stop every other paper's editions.
    now = datetime(2026, 10, 13, 6, 0, tzinfo=UTC)
    slot = compute_next_compose_at(schedule(timezone="Not/AZone"), now)
    assert slot is None


def test_unknown_timezone_name_is_none_not_raised() -> None:
    now = datetime(2026, 10, 13, 6, 0, tzinfo=UTC)
    slot = compute_next_compose_at(schedule(timezone="Mars/Olympus"), now)
    assert slot is None


def test_dst_gap_day_does_not_crash() -> None:
    # 2026-03-08: springs forward at 02:00 in New York. A 02:30 slot does not
    # exist; the computation must return a valid UTC instant, not raise.
    now = datetime(2026, 3, 7, 12, 0, tzinfo=UTC)  # a Saturday
    slot = compute_next_compose_at(
        schedule(days=[1, 2, 3, 4, 5, 6, 7], time="02:30"), now
    )
    assert slot is not None
    assert slot.tzinfo is not None


def test_malformed_schedule_is_none_not_raised() -> None:
    # A corrupt schedule row is a layout bug: skip and log, like a bad timezone.
    now = datetime(2026, 10, 13, 6, 0, tzinfo=UTC)
    assert compute_next_compose_at({"schema": 1, "time": "nope"}, now) is None
    assert compute_next_compose_at({"schema": 1}, now) is None


@pytest.mark.parametrize("tz", ["America/New_York", "UTC", "Asia/Kolkata"])
def test_result_is_aware_utc_compatible(tz: str) -> None:
    slot = compute_next_compose_at(
        schedule(timezone=tz, days=[1, 2, 3, 4, 5, 6, 7]),
        datetime(2026, 10, 13, 6, 0, tzinfo=UTC),
    )
    assert slot is not None
    slot.astimezone(UTC)  # must not raise
