"""Concerts & live shows plugin: keyless calendars and optional-key artist watch."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from thedailytea_sdk.sdk import FetchResult, TypedFailure

from .calendar import fetch_calendar, match_calendar_url
from .common import MAX_LOCATIONS, Location, collapse
from .common import PAST_GRACE as PAST_GRACE
from .ticketmaster import fetch_artist, fetch_follows
from .ticketmaster import search_artist_candidates as search_artist_candidates

DEFAULT_DAYS_AHEAD = 180
MAX_DAYS_AHEAD = 365
DEFAULT_LIMIT = 20
MAX_LIMIT = 50
DEFAULT_MAX_ARTISTS = 10
MAX_MAX_ARTISTS = 50
_MAX_FILTER = 1000
_LOCATION_LIMITS = {"label": 40, "city": 100, "region": 50, "country": 2, "postal_code": 20}
_LOCATION_KEYS = frozenset(_LOCATION_LIMITS)
_ARTIST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_COUNTRY = re.compile(r"^[A-Za-z]{2}$")


@dataclass(frozen=True)
class Config:
    """The validated configuration one fetch uses."""

    kind: str
    target: str
    api_key: str | None
    locations: tuple[Location, ...]
    artists_filter: tuple[str, ...]
    days_ahead: int
    limit: int
    max_artists: int = DEFAULT_MAX_ARTISTS


def _parse_locations(raw: object) -> tuple[Location, ...] | TypedFailure:
    if raw is None:
        return ()
    if not isinstance(raw, list) or len(raw) > MAX_LOCATIONS:
        return TypedFailure("schema_violation", "config.locations must be a bounded list")
    parsed: list[Location] = []
    for entry in raw:
        if not isinstance(entry, Mapping) or not entry or not set(entry) <= _LOCATION_KEYS:
            return TypedFailure("schema_violation", "config.locations entry is invalid")
        fields: dict[str, str] = {}
        for key, value in entry.items():
            if not isinstance(key, str) or not isinstance(value, str):
                return TypedFailure("schema_violation", "config.locations fields must be strings")
            cleaned = collapse(value)
            if not cleaned or len(cleaned) > _LOCATION_LIMITS[key]:
                return TypedFailure("schema_violation", "config.locations field is out of range")
            if key == "country":
                if not _COUNTRY.fullmatch(cleaned):
                    return TypedFailure(
                        "schema_violation", "config.locations country must be two letters"
                    )
                cleaned = cleaned.upper()
            fields[key] = cleaned
        location = Location(**fields)
        if not location.has_filter():
            return TypedFailure("schema_violation", "config.locations entry needs a place")
        parsed.append(location)
    return tuple(parsed)


def _parse_filter(raw: object) -> tuple[str, ...] | TypedFailure:
    if raw is None:
        return ()
    if not isinstance(raw, str) or len(raw) > _MAX_FILTER:
        return TypedFailure("schema_violation", "config.artists_filter is not usable")
    phrases = []
    for part in re.split(r"[\n,]", raw):
        phrase = collapse(part).casefold()
        if phrase and phrase not in phrases:
            phrases.append(phrase)
    return tuple(phrases)


def _config(config: Mapping[str, object]) -> Config | TypedFailure:
    if not isinstance(config, Mapping):
        return TypedFailure("schema_violation", "config is not an object")
    watch = config.get("watch")
    if not isinstance(watch, str) or not watch or len(watch) > 512:
        return TypedFailure("schema_violation", "config.watch is missing or too long")
    if watch == "follows:artists":
        kind = "follows"
        target = "artists"
    elif watch.startswith("calendar:"):
        kind = "calendar"
        url = match_calendar_url(watch[len("calendar:") :])
        if url is None:
            return TypedFailure("schema_violation", "config.watch is not an https .ics calendar")
        target = url
    elif watch.startswith("artist:"):
        kind = "artist"
        target = watch[len("artist:") :]
        if target.startswith("tm:"):
            if not _ARTIST_ID.fullmatch(target[3:]):
                return TypedFailure("schema_violation", "config.watch has an invalid artist id")
        elif (
            not target
            or len(target) > 200
            or target != target.strip()
            or any(ord(ch) < 32 for ch in target)
        ):
            return TypedFailure("schema_violation", "config.watch has an invalid artist name")
    else:
        return TypedFailure("schema_violation", "config.watch is not a calendar or artist watch")

    api_key = config.get("api_key")
    if api_key is not None and (not isinstance(api_key, str) or not 1 <= len(api_key) <= 200):
        return TypedFailure("schema_violation", "config.api_key is not usable")

    locations = _parse_locations(config.get("locations"))
    if isinstance(locations, TypedFailure):
        return locations
    artists_filter = _parse_filter(config.get("artists_filter"))
    if isinstance(artists_filter, TypedFailure):
        return artists_filter

    days_ahead = config.get("days_ahead", DEFAULT_DAYS_AHEAD)
    if (
        not isinstance(days_ahead, int)
        or isinstance(days_ahead, bool)
        or not 1 <= days_ahead <= MAX_DAYS_AHEAD
    ):
        return TypedFailure("schema_violation", "config.days_ahead is out of range")
    limit = config.get("limit", DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        return TypedFailure("schema_violation", "config.limit is out of range")
    max_artists = config.get("max_artists", DEFAULT_MAX_ARTISTS)
    if (
        not isinstance(max_artists, int)
        or isinstance(max_artists, bool)
        or not 1 <= max_artists <= MAX_MAX_ARTISTS
    ):
        return TypedFailure("schema_violation", "config.max_artists is out of range")
    return Config(
        kind=kind,
        target=target,
        api_key=api_key,
        locations=locations,
        artists_filter=artists_filter,
        days_ahead=days_ahead,
        limit=limit,
        max_artists=max_artists,
    )


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    """Read one calendar feed or one Ticketmaster artist watch."""
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    now: datetime = ctx.now()
    if clean.kind == "follows":
        return await fetch_follows(
            ctx,
            follows=tuple(ctx.follows),
            api_key=clean.api_key,
            locations=clean.locations,
            limit=clean.limit,
            days_ahead=clean.days_ahead,
            max_artists=clean.max_artists,
            now=now,
        )
    if clean.kind == "calendar":
        return await fetch_calendar(
            ctx,
            url=clean.target,
            now=now,
            days_ahead=clean.days_ahead,
            limit=clean.limit,
            artists_filter=clean.artists_filter,
        )
    return await fetch_artist(
        ctx,
        target=clean.target,
        api_key=clean.api_key,
        locations=clean.locations,
        limit=clean.limit,
        days_ahead=clean.days_ahead,
        now=now,
    )
