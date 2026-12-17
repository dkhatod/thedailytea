"""The edition's calendar day, split from `edition_header` to hold its budget."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime

from app.core.schedule import parse_timezone


def local_date(now: datetime, schedule: Mapping[str, object]) -> date:
    """The edition's `local_date`: the owner's calendar day, UTC on failure.

    The schedule contract (parsing, DST rules, slot math) is `app.core.schedule`
    (rule L); here only the calendar day is needed.
    """
    try:
        tz = parse_timezone(schedule["timezone"])
    except (KeyError, ValueError):
        return now.astimezone(UTC).date()
    return now.astimezone(tz).date()
