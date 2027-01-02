"""`next_compose_at` owner (docs/composition-engine.md; TASK-0006 rule L).

**Written before the implementation** (TDD, TASK-DK0003). One function owns
the computation (`app.curated.contracts.schedule`): the scheduler and every schedule write call
it. Schedules are stored in the owner's timezone ("7am on weekdays" means
their 7am). A bad timezone is skipped and logged, not a crash (principle 4:
fail small) — the function returns `None` and the caller records why.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.curated.contracts.schedule import compute_next_compose_at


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
    slot = compute_next_compose_at(schedule(days=[1, 2, 3, 4, 5, 6, 7], time="02:30"), now)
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


# why: DST gap and overlap resolve to the first valid instant · docs/composition-engine.md
# Gap: a wall time that does not exist fires at the first valid instant after
# the gap, which is the transition instant itself. Overlap: a wall time that
# happens twice fires once, at its first occurrence (fold=0).
#
# The oracle below scans UTC offsets hour by hour and bisects to the second,
# so it is independent of the fold arithmetic the implementation uses.


def _transitions(tz_name: str, year: int) -> list[tuple[datetime, timedelta]]:
    """(instant, offset change) for every offset change of `tz_name` in `year`."""
    tz = ZoneInfo(tz_name)
    out: list[tuple[datetime, timedelta]] = []
    t = datetime(year, 1, 1, tzinfo=UTC)
    end = datetime(year + 1, 1, 1, tzinfo=UTC)
    step = timedelta(hours=1)
    while t < end:
        before, after = t.astimezone(tz).utcoffset(), (t + step).astimezone(tz).utcoffset()
        assert before is not None and after is not None
        if before != after:
            lo, hi = t, t + step
            while hi - lo > timedelta(seconds=1):
                mid = lo + (hi - lo) / 2
                if mid.astimezone(tz).utcoffset() == before:
                    lo = mid
                else:
                    hi = mid
            out.append((hi, after - before))
        t += step
    return out


DST_ZONES = [
    "America/New_York",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Australia/Sydney",  # southern hemisphere: springs forward in October
    "Australia/Lord_Howe",  # 30-minute shift
    "America/Santiago",
]


def _all_days(**overrides: object) -> dict[str, object]:
    return schedule(days=[1, 2, 3, 4, 5, 6, 7], **overrides)


def test_dst_gap_fires_at_transition_new_york() -> None:
    # 2026-03-08 02:00 EST -> 03:00 EDT; 02:30 does not exist. Transition 07:00Z.
    slot = compute_next_compose_at(_all_days(time="02:30"), datetime(2026, 3, 8, 5, 0, tzinfo=UTC))
    assert slot == datetime(2026, 3, 8, 7, 0, tzinfo=UTC)


def test_dst_overlap_fires_once_at_first_occurrence_new_york() -> None:
    # 2026-11-01 01:30 happens at 05:30Z (EDT) and 06:30Z (EST).
    now = datetime(2026, 11, 1, 4, 0, tzinfo=UTC)
    slot = compute_next_compose_at(_all_days(time="01:30"), now)
    assert slot is not None
    assert slot == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    # Asked again right after it fired, the next slot is the next day, not the
    # second 01:30.
    again = compute_next_compose_at(_all_days(time="01:30"), slot)
    assert again == datetime(2026, 11, 2, 6, 30, tzinfo=UTC)


@pytest.mark.parametrize("tz_name", DST_ZONES)
def test_every_2026_transition(tz_name: str) -> None:
    tz = ZoneInfo(tz_name)
    transitions = _transitions(tz_name, 2026)
    assert transitions, f"{tz_name} has no 2026 transitions; pick another zone"
    for instant, change in transitions:
        # Wall time just before the transition, read in the old offset.
        wall_before = (instant - timedelta(seconds=1)).astimezone(tz)
        wall_at = instant.astimezone(tz)
        if change > timedelta(0):
            # Gap: a wall time inside the gap fires at the transition.
            missing = (wall_before + timedelta(seconds=1) + change / 2).replace(tzinfo=None)
            hhmm = f"{missing.hour:02d}:{missing.minute:02d}"
            slot = compute_next_compose_at(
                _all_days(timezone=tz_name, time=hhmm), instant - timedelta(hours=6)
            )
            assert slot == instant, (tz_name, hhmm, slot, instant)
        else:
            # Overlap: a repeated wall time fires at its first occurrence,
            # which is before the transition.
            repeated = wall_at.replace(tzinfo=None) - change / 2
            hhmm = f"{repeated.hour:02d}:{repeated.minute:02d}"
            slot = compute_next_compose_at(
                _all_days(timezone=tz_name, time=hhmm), instant - timedelta(hours=6)
            )
            assert slot is not None and slot < instant, (tz_name, hhmm, slot, instant)
            local = slot.astimezone(UTC).astimezone(tz)
            assert (local.hour, local.minute) == (repeated.hour, repeated.minute)


@pytest.mark.parametrize("tz_name", [*DST_ZONES, "UTC", "Asia/Kolkata", "Asia/Kathmandu"])
def test_slots_over_a_year_keep_wall_time_and_days(tz_name: str) -> None:
    # Walk a whole year slot by slot (Sundays included: most transitions fall
    # on one). Every slot is in the future, on a chosen
    # day, at the chosen wall time (or at a transition instant for a gap).
    tz = ZoneInfo(tz_name)
    gaps = {i for i, c in _transitions(tz_name, 2026) if c > timedelta(0)}
    sched = schedule(timezone=tz_name, days=[1, 3, 6, 7], time="02:30")
    now = datetime(2026, 1, 1, tzinfo=UTC)
    count = 0
    while now < datetime(2027, 1, 1, tzinfo=UTC):
        slot = compute_next_compose_at(sched, now)
        assert slot is not None and slot > now
        local = slot.astimezone(UTC).astimezone(tz)
        assert local.isoweekday() in {1, 3, 6, 7}
        assert (local.hour, local.minute) == (2, 30) or slot in gaps
        assert slot - now <= timedelta(days=7)
        now = slot
        count += 1
    assert 205 <= count <= 212  # 4 days a week, once each


def test_result_is_utc() -> None:
    # PEP 495: an ambiguous local time never compares equal across zones, so a
    # slot returned in local time would break `==` against stored UTC values.
    slot = compute_next_compose_at(_all_days(time="01:30"), datetime(2026, 11, 1, 4, 0, tzinfo=UTC))
    assert slot is not None and slot.tzinfo is UTC
