"""The edition's calendar day and the paper's authoritative calendar zone.

D2-A: a scheduled or catch-up edition belongs to the paper-local calendar day
of its intended slot; a manual edition belongs to its compose instant's
paper-local day. I1/I8: a malformed stored zone is a typed unavailable
refusal, never a silent UTC date for a new publication.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import AppError
from app.curated.contracts.schedule import parse_timezone


class EditionDateUnavailable(AppError):
    """The paper's stored calendar zone or intended slot cannot date an edition."""

    code = "edition_date_unavailable"
    http_status = 409


def paper_timezone(schedule: object) -> str | None:
    """The valid IANA timezone snapshot a paper schedule stores, else None."""
    if not isinstance(schedule, Mapping):
        return None
    try:
        return parse_timezone(schedule.get("timezone")).key
    except ValueError:
        return None


def paper_local_date(now: datetime, schedule: object) -> date | None:
    """The paper-local calendar date at `now`, or None for a malformed zone."""
    zone = paper_timezone(schedule)
    if zone is None:
        return None
    try:
        tz = ZoneInfo(zone)
    except ZoneInfoNotFoundError:
        return None
    return now.astimezone(tz).date()


def local_date(
    *,
    now: datetime,
    schedule: object,
    trigger: str,
    slot: datetime | None = None,
    pinned_timezone: str | None = None,
) -> date:
    """D2-A edition date: intended-slot day for schedule/catchup, compose day for manual."""
    raw_zone = pinned_timezone
    if raw_zone is None and isinstance(schedule, Mapping):
        raw_zone = schedule.get("timezone")
    try:
        tz = parse_timezone(raw_zone)
    except ValueError:
        raise EditionDateUnavailable("paper timezone unavailable") from None
    if trigger in ("schedule", "catchup"):
        if not isinstance(slot, datetime) or slot.tzinfo is None:
            raise EditionDateUnavailable("intended slot unavailable")
        instant = slot
    elif trigger in ("manual", "preview"):
        instant = now
    else:
        raise EditionDateUnavailable("unknown edition trigger")
    return instant.astimezone(tz).date()
