"""Keyless iCalendar (RFC 5545) reading for calendar: watches."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.plugins.feedparse import http_failure
from app.plugins.sdk import FetchResult, Item, TypedFailure

from .common import PAST_GRACE, contains_phrase, split_location, text_field

ACCEPT = "text/calendar, */*"
DEFAULT_SOURCE = "Calendar"


@dataclass(frozen=True)
class CalendarEvent:
    uid: str
    title: str
    start: datetime
    timezone: str
    location: str | None
    venue: str | None
    address: str | None
    url: str | None


@dataclass(frozen=True)
class CalendarFeed:
    source_name: str | None
    events: tuple[CalendarEvent, ...]
    cancelled: int
    recurring: int
    undated: int
    duplicate: int


def match_calendar_url(value: str) -> str | None:
    """A bare https iCalendar URL, or None when the value is not one."""
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or any(ch.isspace() for ch in url):
        return None
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        return None
    if not parts.path.lower().endswith(".ics"):
        return None
    return url


def _unfold(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    unfolded: list[str] = []
    for line in text.split("\n"):
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    return unfolded


def _split_content_line(line: str) -> tuple[str, dict[str, str], str] | None:
    if ":" not in line:
        return None
    left, value = line.split(":", 1)
    segments = left.split(";")
    name = segments[0].strip().upper()
    params: dict[str, str] = {}
    for segment in segments[1:]:
        if "=" not in segment:
            continue
        key, raw = segment.split("=", 1)
        params[key.strip().upper()] = raw.strip().strip('"')
    return name, params, value


def _unescape(value: str) -> str:
    out: list[str] = []
    index = 0
    while index < len(value):
        ch = value[index]
        if ch == "\\" and index + 1 < len(value):
            nxt = value[index + 1]
            if nxt in ("n", "N"):
                out.append(" ")
            elif nxt in (",", ";", "\\"):
                out.append(nxt)
            else:
                out.append(nxt)
            index += 2
            continue
        out.append(ch)
        index += 1
    return "".join(out)


def _parse_start(raw: str, params: dict[str, str]) -> tuple[datetime, str] | None:
    value = raw.strip()
    if not value or len(value) == 8 or params.get("VALUE", "").upper() == "DATE":
        return None
    utc = value.endswith(("Z", "z"))
    if utc:
        value = value[:-1]
    for fmt in ("%Y%m%dT%H%M%S", "%Y%m%dT%H%M"):
        try:
            naive = datetime.strptime(value, fmt)
            break
        except ValueError:
            naive = None
    if naive is None:
        return None
    if utc:
        return naive.replace(tzinfo=UTC), "UTC"
    tzid = params.get("TZID")
    if not tzid:
        return None
    try:
        zone = ZoneInfo(tzid)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return naive.replace(tzinfo=zone), tzid


def _safe_url(raw: str) -> str | None:
    url = raw.strip()
    if not url:
        return None
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return url


def parse_calendar(document: bytes) -> CalendarFeed | TypedFailure:
    """A venue or festival iCalendar document as events, or a parse_error."""
    text = document.decode("utf-8", errors="replace")
    upper = text.upper()
    if "BEGIN:VCALENDAR" not in upper or "END:VCALENDAR" not in upper:
        return TypedFailure("parse_error", "document is not an iCalendar feed")
    source_name: str | None = None
    current: dict[str, object] | None = None
    current_params: dict[str, dict[str, str]] = {}
    in_alarm = False
    events: list[CalendarEvent] = []
    seen: set[str] = set()
    cancelled = recurring = undated = duplicate = 0
    for line in _unfold(text):
        if not line.strip():
            continue
        content = _split_content_line(line)
        if content is None:
            continue
        name, params, raw = content
        if name == "BEGIN" and raw.strip().upper() == "VEVENT":
            current = {}
            current_params = {}
            in_alarm = False
            continue
        if name == "BEGIN" and raw.strip().upper() == "VALARM":
            in_alarm = True
            continue
        if name == "END" and raw.strip().upper() == "VALARM":
            in_alarm = False
            continue
        if name == "END" and raw.strip().upper() == "VEVENT":
            if current is not None:
                parsed = _event(current, current_params)
                if parsed is None:
                    undated += 1
                elif parsed[0] == "cancelled":
                    cancelled += 1
                elif parsed[0] == "recurring":
                    recurring += 1
                else:
                    event = parsed[1]
                    if event.uid in seen:
                        duplicate += 1
                    else:
                        seen.add(event.uid)
                        events.append(event)
            current = None
            current_params = {}
            in_alarm = False
            continue
        if current is None:
            if name == "X-WR-CALNAME" and source_name is None:
                label = text_field(_unescape(raw))
                source_name = label[:120] if label else None
            continue
        if in_alarm:
            continue
        if name not in current:
            current[name] = raw
            current_params[name] = params
    return CalendarFeed(
        source_name=source_name,
        events=tuple(events),
        cancelled=cancelled,
        recurring=recurring,
        undated=undated,
        duplicate=duplicate,
    )


def _event(
    props: dict[str, object], params: dict[str, dict[str, str]]
) -> tuple[str, CalendarEvent] | tuple[str, None] | None:
    uid = text_field(_unescape(str(props.get("UID", ""))))
    title = text_field(_unescape(str(props.get("SUMMARY", ""))))
    start_raw = props.get("DTSTART")
    if not uid or not title or not isinstance(start_raw, str):
        return None
    parsed_start = _parse_start(start_raw, params.get("DTSTART", {}))
    if parsed_start is None:
        return None
    status = str(props.get("STATUS", "")).strip().upper()
    if status in ("CANCELLED", "CANCELED"):
        return ("cancelled", None)
    if "RRULE" in props:
        return ("recurring", None)
    location = text_field(_unescape(str(props["LOCATION"]))) if "LOCATION" in props else None
    venue, address = split_location(location) if location else (None, None)
    url = _safe_url(str(props.get("URL", ""))) if "URL" in props else None
    start, timezone = parsed_start
    return (
        "event",
        CalendarEvent(
            uid=uid,
            title=title,
            start=start,
            timezone=timezone,
            location=location,
            venue=venue,
            address=address,
            url=url,
        ),
    )


def _source_name(feed: CalendarFeed, url: str) -> str:
    if feed.source_name:
        return feed.source_name
    host = urlsplit(url).hostname
    return host or DEFAULT_SOURCE


def _item(event: CalendarEvent, *, source_name: str, feed_url: str) -> tuple[Item, datetime]:
    payload: dict[str, object] = {
        "starts_at": event.start.isoformat(),
        "timezone": event.timezone,
        "open_at": "source",
        "source_name": source_name,
    }
    if event.location:
        payload["location"] = event.location
    if event.venue:
        payload["venue"] = event.venue
    if event.address:
        payload["address"] = event.address
    item = Item(
        type="event",
        schema_version=1,
        external_id=event.uid,
        title=event.title,
        url=event.url or feed_url,
        published_at=None,
        payload=payload,
    )
    return item, event.start


async def fetch_calendar(
    ctx,
    *,
    url: str,
    now: datetime,
    days_ahead: int,
    limit: int,
    artists_filter: tuple[str, ...],
) -> FetchResult:
    """Fetch one iCalendar feed and keep the upcoming events it states."""
    response = await ctx.http.get(url, headers={"Accept": ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    feed = parse_calendar(response.content)
    if isinstance(feed, TypedFailure):
        return feed
    source_name = _source_name(feed, url)
    window_end = now + timedelta(days=days_ahead)
    kept: list[tuple[Item, datetime]] = []
    past = outside = filtered = 0
    for event in feed.events:
        if event.start < now - PAST_GRACE:
            past += 1
            continue
        if event.start > window_end:
            outside += 1
            continue
        if artists_filter and not any(contains_phrase(event.title, p) for p in artists_filter):
            filtered += 1
            continue
        kept.append(_item(event, source_name=source_name, feed_url=url))
    kept.sort(key=lambda pair: (pair[1], pair[0]["external_id"]))
    ctx.log(
        "info",
        "concerts.calendar cancelled=%d recurring=%d undated=%d duplicate=%d "
        "past=%d outside=%d filtered=%d",
        feed.cancelled,
        feed.recurring,
        feed.undated,
        feed.duplicate,
        past,
        outside,
        filtered,
    )
    return [item for item, _ in kept[:limit]]
