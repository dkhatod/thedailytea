"""Ticketmaster Discovery client and event@1 mapping for artist: watches."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import FetchResult, Item, TypedFailure

from .common import PAST_GRACE, Location, fold_phrase, text_field

API_BASE = "https://app.ticketmaster.com/discovery/v2"
REQUEST_INTERVAL_S = 0.6
SOURCE_NAME = "Ticketmaster"


@dataclass(frozen=True)
class Attraction:
    id: str
    name: str
    url: str | None


class _Pace:
    """One fetch's request pacing, below Ticketmaster's lower stated rate."""

    def __init__(self) -> None:
        self.calls = 0

    async def wait(self) -> None:
        if self.calls and REQUEST_INTERVAL_S > 0:
            await asyncio.sleep(REQUEST_INTERVAL_S)
        self.calls += 1


def _safe_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    url = value.strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return url


async def _get_json(
    ctx, path: str, params: dict[str, str], pace: _Pace | None
) -> dict[str, object] | TypedFailure:
    if pace is not None:
        await pace.wait()
    response = await ctx.http.get(f"{API_BASE}{path}", params=params)
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    try:
        data = response.json()
    except ValueError:
        return TypedFailure("parse_error", "ticketmaster returned invalid json")
    if not isinstance(data, dict):
        return TypedFailure("parse_error", "ticketmaster returned unexpected json")
    return data


def _attraction_rows(doc: dict[str, object]) -> list[dict[str, object]]:
    embedded = doc.get("_embedded")
    if not isinstance(embedded, dict):
        return []
    rows = embedded.get("attractions")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _parse_attractions(doc: dict[str, object]) -> list[Attraction]:
    attractions: list[Attraction] = []
    for row in _attraction_rows(doc):
        ident = text_field(row.get("id"))
        name = text_field(row.get("name"))
        if ident and name:
            attractions.append(Attraction(id=ident, name=name, url=_safe_url(row.get("url"))))
    return attractions


async def _fetch_attractions(
    ctx, api_key: str, text: str, limit: int
) -> list[Attraction] | TypedFailure:
    params = {
        "keyword": text,
        "classificationName": "music",
        "sort": "relevance,desc",
        "size": str(min(max(limit, 1), 20)),
        "apikey": api_key,
    }
    doc = await _get_json(ctx, "/attractions.json", params, _Pace())
    if isinstance(doc, TypedFailure):
        return doc
    return _parse_attractions(doc)


async def search_artist_candidates(
    ctx, api_key: str, text: str, limit: int = 10
) -> list[dict[str, object]] | TypedFailure:
    """Plain candidate rows for a future host name_search adapter."""
    if not api_key:
        return TypedFailure("auth_required", "ticketmaster api key is required")
    attractions = await _fetch_attractions(ctx, api_key, text, limit)
    if isinstance(attractions, TypedFailure):
        return attractions
    return [
        {
            "id": attraction.id,
            "display_name": attraction.name,
            "source_name": SOURCE_NAME,
            "config": {"watch": f"artist:tm:{attraction.id}"},
            "url": attraction.url,
        }
        for attraction in attractions
    ]


async def _resolve_artist(
    ctx, api_key: str, name: str, state: dict[str, object], pace: _Pace
) -> tuple[str, str] | TypedFailure | None:
    key = f"artist_id:{fold_phrase(name)}"
    cached = state.get(key)
    if isinstance(cached, str) and cached:
        return cached, name
    params = {
        "keyword": name,
        "classificationName": "music",
        "sort": "relevance,desc",
        "size": "5",
        "apikey": api_key,
    }
    doc = await _get_json(ctx, "/attractions.json", params, pace)
    if isinstance(doc, TypedFailure):
        return doc
    attractions = _parse_attractions(doc)
    target = fold_phrase(name)
    matches = [a for a in attractions if fold_phrase(a.name) == target]
    if len(matches) != 1:
        ctx.log(
            "warning",
            "concerts.ticketmaster artist %s",
            "ambiguous" if len(matches) > 1 else "unmatched",
        )
        return None
    match = matches[0]
    state[key] = match.id
    return match.id, match.name


def _events_rows(doc: dict[str, object]) -> list[dict[str, object]] | TypedFailure:
    embedded = doc.get("_embedded")
    if embedded is None:
        return []
    if not isinstance(embedded, dict):
        return TypedFailure("parse_error", "ticketmaster events shape is invalid")
    rows = embedded.get("events")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return TypedFailure("parse_error", "ticketmaster events shape is invalid")
    return [row for row in rows if isinstance(row, dict)]


def _parse_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(UTC)


def _zone_name(venue: dict[str, object], dates: dict[str, object]) -> str | None:
    for candidate in (venue.get("timezone"), dates.get("timezone")):
        if not isinstance(candidate, str) or not candidate.strip():
            continue
        name = candidate.strip()
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            continue
        return name
    return None


def _named(obj: object) -> str | None:
    if not isinstance(obj, dict):
        return None
    return text_field(obj.get("name"))


def _location_text(venue: dict[str, object]) -> str | None:
    city = _named(venue.get("city"))
    state = venue.get("state") if isinstance(venue.get("state"), dict) else {}
    region = text_field(state.get("stateCode")) or text_field(state.get("name"))
    parts = [part for part in (city, region) if part]
    return ", ".join(parts) if parts else None


def _address_text(venue: dict[str, object]) -> str | None:
    address = venue.get("address") if isinstance(venue.get("address"), dict) else {}
    line1 = text_field(address.get("line1"))
    if not line1:
        return None
    city = _named(venue.get("city"))
    state = venue.get("state") if isinstance(venue.get("state"), dict) else {}
    region = text_field(state.get("stateCode")) or text_field(state.get("name"))
    postal = text_field(venue.get("postalCode"))
    region_postal = " ".join(part for part in (region, postal) if part) or None
    parts = [part for part in (line1, city, region_postal) if part]
    return ", ".join(parts)


def _number(value: object) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


def _price_text(event: dict[str, object]) -> str | None:
    ranges = event.get("priceRanges")
    if not isinstance(ranges, list):
        return None
    for row in ranges:
        if not isinstance(row, dict):
            continue
        low = _number(row.get("min"))
        high = _number(row.get("max"))
        if low is None and high is None:
            continue
        currency = text_field(row.get("currency"))
        if low is not None and high is not None and low != high:
            amount = f"{low}-{high}"
        else:
            amount = low or high or ""
        return f"{amount} {currency}".strip() if currency else amount
    return None


def _artist_payload(
    event: dict[str, object], artist_id: str, fallback_name: str | None
) -> dict[str, object]:
    name = fallback_name
    embedded = event.get("_embedded")
    attractions = embedded.get("attractions") if isinstance(embedded, dict) else None
    if isinstance(attractions, list):
        for row in attractions:
            if isinstance(row, dict) and text_field(row.get("id")) == artist_id:
                name = text_field(row.get("name")) or name
                break
    payload: dict[str, object] = {"provider": "ticketmaster", "id": artist_id}
    if name:
        payload["name"] = name
    return payload


def _map_event(
    event: dict[str, object],
    *,
    now: datetime,
    window_end: datetime,
    artist_id: str,
    artist_name: str | None,
    location: Location | None,
) -> tuple[tuple[Item, datetime] | None, str | None]:
    ident = text_field(event.get("id"))
    title = text_field(event.get("name"))
    if not ident or not title:
        return None, "undated"
    url = _safe_url(event.get("url"))
    if url is None:
        return None, "nourl"
    dates = event.get("dates") if isinstance(event.get("dates"), dict) else {}
    status_obj = dates.get("status") if isinstance(dates.get("status"), dict) else {}
    status = (text_field(status_obj.get("code")) or "").lower()
    if status in ("canceled", "cancelled"):
        return None, "cancelled"
    start_obj = dates.get("start") if isinstance(dates.get("start"), dict) else {}
    if any(start_obj.get(flag) is True for flag in ("dateTBA", "dateTBD", "timeTBA")):
        return None, "undated"
    start = _parse_datetime(start_obj.get("dateTime"))
    if start is None:
        return None, "undated"
    if start < now - PAST_GRACE:
        return None, "past"
    if start > window_end:
        return None, "outside"
    embedded = event.get("_embedded") if isinstance(event.get("_embedded"), dict) else {}
    venues = embedded.get("venues") if isinstance(embedded.get("venues"), list) else []
    venue = venues[0] if venues and isinstance(venues[0], dict) else {}
    payload: dict[str, object] = {
        "starts_at": start.isoformat(),
        "open_at": "source",
        "source_name": SOURCE_NAME,
        "artist": _artist_payload(event, artist_id, artist_name),
    }
    zone = _zone_name(venue, dates)
    if zone:
        payload["timezone"] = zone
    venue_name = text_field(venue.get("name"))
    if venue_name:
        payload["venue"] = venue_name
    place = _location_text(venue)
    if place:
        payload["location"] = place
    address = _address_text(venue)
    if address:
        payload["address"] = address
    price = _price_text(event)
    if price:
        payload["price"] = price
    if status in ("rescheduled", "postponed"):
        payload["status"] = status
    if location and location.tag():
        payload["location_label"] = location.tag()
    item = Item(
        type="event",
        schema_version=1,
        external_id=ident,
        title=title,
        url=url,
        published_at=None,
        payload=payload,
    )
    return (item, start), None


def _utc_param(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def fetch_artist(
    ctx,
    *,
    target: str,
    api_key: str | None,
    locations: tuple[Location, ...],
    limit: int,
    days_ahead: int,
    now: datetime,
) -> FetchResult:
    """Fetch upcoming Ticketmaster shows for one artist across the chosen places."""
    if not api_key:
        return TypedFailure("auth_required", "ticketmaster api key is required")
    pace = _Pace()
    artist_name: str | None = None
    if target.startswith("tm:"):
        artist_id = target[3:]
    else:
        resolved = await _resolve_artist(ctx, api_key, target, ctx.state, pace)
        if isinstance(resolved, TypedFailure):
            return resolved
        if resolved is None:
            return []
        artist_id, artist_name = resolved
    window_end = now + timedelta(days=days_ahead)
    places: tuple[Location | None, ...] = locations if locations else (None,)
    base_params = {
        "attractionId": artist_id,
        "apikey": api_key,
        "size": str(min(limit, 20)),
        "sort": "date,asc",
        "startDateTime": _utc_param(now),
        "endDateTime": _utc_param(window_end),
    }
    counts = {"cancelled": 0, "undated": 0, "past": 0, "outside": 0, "nourl": 0, "duplicate": 0}
    seen: set[str] = set()
    kept: list[tuple[Item, datetime]] = []
    for place in places:
        params = dict(base_params)
        if place is not None:
            if place.city:
                params["city"] = place.city
            if place.region:
                params["stateCode"] = place.region
            if place.country:
                params["countryCode"] = place.country.upper()
            if place.postal_code:
                params["postalCode"] = place.postal_code
        doc = await _get_json(ctx, "/events.json", params, pace)
        if isinstance(doc, TypedFailure):
            return doc
        rows = _events_rows(doc)
        if isinstance(rows, TypedFailure):
            return rows
        for event in rows:
            ident = text_field(event.get("id"))
            if ident and ident in seen:
                counts["duplicate"] += 1
                continue
            pair, skip = _map_event(
                event,
                now=now,
                window_end=window_end,
                artist_id=artist_id,
                artist_name=artist_name,
                location=place,
            )
            if skip is not None:
                counts[skip] += 1
                continue
            if pair is None:
                counts["undated"] += 1
                continue
            if ident:
                seen.add(ident)
            kept.append(pair)
    kept.sort(key=lambda pair: (pair[1], pair[0]["external_id"]))
    ctx.log(
        "info",
        "concerts.ticketmaster cancelled=%d undated=%d past=%d outside=%d nourl=%d duplicate=%d",
        counts["cancelled"],
        counts["undated"],
        counts["past"],
        counts["outside"],
        counts["nourl"],
        counts["duplicate"],
    )
    return [item for item, _ in kept[:limit]]


async def fetch_follows(
    ctx,
    *,
    follows: tuple,
    api_key: str | None,
    locations: tuple[Location, ...],
    limit: int,
    days_ahead: int,
    max_artists: int,
    now: datetime,
) -> FetchResult:
    """Fetch upcoming Ticketmaster shows for the reader's injected follows."""
    if not api_key:
        return TypedFailure("auth_required", "ticketmaster api key is required")
    if not follows:
        return []
    selected = [
        follow
        for follow in follows
        if isinstance(getattr(follow, "name", None), str) and follow.name.strip()
    ][:max_artists]
    if not selected:
        return []
    pace = _Pace()
    window_end = now + timedelta(days=days_ahead)
    places: tuple[Location | None, ...] = locations if locations else (None,)
    counts = {"cancelled": 0, "undated": 0, "past": 0, "outside": 0, "nourl": 0, "duplicate": 0}
    seen: set[str] = set()
    kept: list[tuple[Item, datetime]] = []
    for follow in selected:
        resolved = await _resolve_artist(ctx, api_key, follow.name.strip(), ctx.state, pace)
        if isinstance(resolved, TypedFailure):
            return resolved
        if resolved is None:
            continue
        artist_id, artist_name = resolved
        base_params = {
            "attractionId": artist_id,
            "apikey": api_key,
            "size": str(min(limit, 20)),
            "sort": "date,asc",
            "startDateTime": _utc_param(now),
            "endDateTime": _utc_param(window_end),
        }
        for place in places:
            params = dict(base_params)
            if place is not None:
                if place.city:
                    params["city"] = place.city
                if place.region:
                    params["stateCode"] = place.region
                if place.country:
                    params["countryCode"] = place.country.upper()
                if place.postal_code:
                    params["postalCode"] = place.postal_code
            doc = await _get_json(ctx, "/events.json", params, pace)
            if isinstance(doc, TypedFailure):
                return doc
            rows = _events_rows(doc)
            if isinstance(rows, TypedFailure):
                return rows
            for event in rows:
                ident = text_field(event.get("id"))
                if ident and ident in seen:
                    counts["duplicate"] += 1
                    continue
                pair, skip = _map_event(
                    event,
                    now=now,
                    window_end=window_end,
                    artist_id=artist_id,
                    artist_name=artist_name,
                    location=place,
                )
                if skip is not None:
                    counts[skip] += 1
                    continue
                if pair is None:
                    counts["undated"] += 1
                    continue
                if ident:
                    seen.add(ident)
                kept.append(pair)
    kept.sort(key=lambda pair: (pair[1], pair[0]["external_id"]))
    ctx.log(
        "info",
        "concerts.follows artists=%d cancelled=%d undated=%d past=%d outside=%d "
        "nourl=%d duplicate=%d",
        len(selected),
        counts["cancelled"],
        counts["undated"],
        counts["past"],
        counts["outside"],
        counts["nourl"],
        counts["duplicate"],
    )
    return [item for item, _ in kept[:limit]]
