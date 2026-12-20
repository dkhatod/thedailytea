"""Paper schedules: weekdays plus one local time (docs/composition-engine.md).

Pure and I/O-free. One module owns the schedule contract and the slot
computation: the schedule API validates with `parse_schedule`, the scheduler
and the composer call `compute_next_compose_at` (rule L).

A schedule is stored in the owner's timezone, so "07:00 on weekdays" is their
07:00 on both sides of a DST change:

- **Gap** (spring forward): a wall time that does not exist fires at the first
  valid instant after the gap, which is the transition instant.
- **Overlap** (fall back): a wall time that happens twice fires once, at its
  first occurrence.

Slots are returned in UTC. An ambiguous local datetime never compares equal to
another zone's (PEP 495), so a local slot would break `==` against stored
values.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

logger = logging.getLogger("app.core.schedule")

SCHEDULE_SCHEMA = 1

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


@dataclass(frozen=True)
class Schedule:
    days: frozenset[int]  # ISO weekdays, Monday=1
    time: time
    timezone: ZoneInfo

    def to_json(self) -> dict[str, Any]:
        return {
            "schema": SCHEDULE_SCHEMA,
            "days": sorted(self.days),
            "time": self.time.strftime("%H:%M"),
            "timezone": self.timezone.key,
        }


def parse_days(days: object) -> frozenset[int]:
    if not isinstance(days, (list, tuple)) or not days:
        raise ValueError("days must be a non-empty list of ISO weekdays (1-7)")
    if any(isinstance(d, bool) or not isinstance(d, int) for d in days):
        raise ValueError("days must be integers")
    parsed = frozenset(days)
    if not parsed <= set(range(1, 8)):
        raise ValueError("days must be ISO weekdays (1-7)")
    return parsed


def parse_time(value: object) -> time:
    match = _TIME_RE.match(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("time must be HH:MM, 24-hour")
    return time(int(match[1]), int(match[2]))


def parse_timezone(name: object) -> ZoneInfo:
    if not isinstance(name, str) or not name:
        raise ValueError("timezone must be an IANA name")
    try:
        return ZoneInfo(name)
    except Exception as exc:  # ZoneInfoNotFoundError, ValueError on bad keys
        raise ValueError("unknown timezone") from exc


def parse_schedule(raw: object) -> Schedule:
    """A stored schedule, validated. Raises `ValueError` on anything off."""
    if not isinstance(raw, dict):
        raise ValueError("schedule must be an object")
    return Schedule(
        days=parse_days(raw.get("days")),
        time=parse_time(raw.get("time")),
        timezone=parse_timezone(raw.get("timezone")),
    )


def _slot_on(day: date, at: time, tz: ZoneInfo) -> datetime:
    """The UTC instant `at` happens on local `day`, by the DST rules above."""
    wall = datetime.combine(day, at)
    first = wall.replace(tzinfo=tz, fold=0).astimezone(UTC)
    # A wall time that round-trips exists (fold=0 is its first occurrence in
    # an overlap). One that does not is in a gap.
    if first.astimezone(tz).replace(tzinfo=None) == wall:
        return first
    # In a gap, fold=0 reads the wall time with the old offset and fold=1 with
    # the new one; the transition lies between the two UTC instants. Bisect
    # to the second on the offset.
    lo = wall.replace(tzinfo=tz, fold=1).astimezone(UTC)
    hi = first
    lo, hi = min(lo, hi), max(lo, hi)
    before = lo.astimezone(tz).utcoffset()
    while hi - lo > timedelta(seconds=1):
        mid = lo + (hi - lo) / 2
        if mid.astimezone(tz).utcoffset() == before:
            lo = mid
        else:
            hi = mid
    return hi.replace(microsecond=0)


def next_slot(schedule: Schedule, now: datetime) -> datetime:
    """The first slot strictly after `now`, in UTC."""
    local_today = now.astimezone(schedule.timezone).date()
    # Eight look-ahead days always hold a later slot: `days` is non-empty, and
    # today's slot may already have passed.
    for offset in range(8):
        day = local_today + timedelta(days=offset)
        if day.isoweekday() not in schedule.days:
            continue
        slot = _slot_on(day, schedule.time, schedule.timezone)
        if slot > now:
            return slot
    raise AssertionError("unreachable: a non-empty schedule has a slot within 8 days")


def compute_next_compose_at(schedule: object, now: datetime) -> datetime | None:
    """The next slot of a stored schedule, or `None` if it is malformed.

    A bad timezone or a corrupt schedule returns `None`; the caller records
    why and moves on. One bad paper must not stop every other paper's
    editions (principle 4: fail small).
    """
    try:
        parsed = parse_schedule(schedule)
    except ValueError:
        logger.warning("next_compose_at: skipping malformed schedule %r", schedule)
        return None
    return next_slot(parsed, now)
