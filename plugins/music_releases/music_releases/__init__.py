from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import FetchResult, FollowedArtist, Item, TypedFailure

LISTENBRAINZ_FRESH = "https://api.listenbrainz.org/1/explore/fresh-releases/"
MUSICBRAINZ_GROUPS = "https://musicbrainz.org/ws/2/release-group"
MUSICBRAINZ_GROUP_URL = "https://musicbrainz.org/release-group/"
USER_AGENT = "TheDailyTea/1.0 (https://github.com/dkhatod/thedailytea)"
MUSICBRAINZ_INTERVAL_S = 1.0
MAX_FETCH_SECONDS = 45.0
DEFAULT_FRESH_DAYS = 14
DEFAULT_MAX_ARTISTS = 25
DEFAULT_LIMIT = 50
DEFAULT_TYPES = ("album", "single", "ep")
KNOWN_TYPES = frozenset(DEFAULT_TYPES)
MBID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class Config:
    fresh_days: int
    max_artists: int
    include_types: tuple[str, ...]
    limit: int


class _Pacer:
    def __init__(
        self,
        interval_s: float = MUSICBRAINZ_INTERVAL_S,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._interval_s = interval_s
        self._monotonic = monotonic
        self._sleep = sleep
        self._last: float | None = None

    async def wait(self) -> None:
        if self._last is not None:
            delay = self._interval_s - (self._monotonic() - self._last)
            if delay > 0:
                await self._sleep(delay)
        self._last = self._monotonic()


_MUSICBRAINZ_PACER = _Pacer(MUSICBRAINZ_INTERVAL_S)


def _int_in(value: object, low: int, high: int, default: int) -> int | None:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        return None
    return value


def _config(config: Mapping[str, object]) -> Config | TypedFailure:
    if not isinstance(config, Mapping):
        return TypedFailure("schema_violation", "config is not an object")
    if config.get("follows", "default") != "default":
        return TypedFailure("schema_violation", "config.follows must be default")
    fresh_days = _int_in(config.get("fresh_days"), 1, 90, DEFAULT_FRESH_DAYS)
    max_artists = _int_in(config.get("max_artists"), 1, 200, DEFAULT_MAX_ARTISTS)
    limit = _int_in(config.get("limit"), 1, 100, DEFAULT_LIMIT)
    if fresh_days is None or max_artists is None or limit is None:
        return TypedFailure("schema_violation", "a numeric setting is out of range")
    raw_types = config.get("include_types", list(DEFAULT_TYPES))
    if not isinstance(raw_types, list) or not raw_types:
        return TypedFailure("schema_violation", "config.include_types is not a list")
    include: list[str] = []
    for value in raw_types:
        if not isinstance(value, str) or value not in KNOWN_TYPES or value in include:
            return TypedFailure("schema_violation", "config.include_types has an unknown type")
        include.append(value)
    return Config(
        fresh_days=fresh_days,
        max_artists=max_artists,
        include_types=tuple(include),
        limit=limit,
    )


def _stated_date(value: object) -> tuple[str, datetime] | None:
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value, datetime(parsed.year, parsed.month, parsed.day, tzinfo=UTC)


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    trimmed = " ".join(value.split())
    return trimmed or None


def _numbered(value: object) -> str | None:
    return value if isinstance(value, str) and MBID.fullmatch(value) else None


async def _get_json(
    ctx,
    url: str,
    params: dict[str, str],
    *,
    pacer: _Pacer | None,
) -> dict[str, object] | TypedFailure:
    if pacer is not None:
        await pacer.wait()
    response = await ctx.http.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    try:
        document = response.json()
    except ValueError:
        return TypedFailure("parse_error", "music source returned invalid json")
    if not isinstance(document, dict):
        return TypedFailure("parse_error", "music source returned unexpected json")
    return document


def _item(
    *,
    title: str,
    rg_mbid: str,
    artist: str,
    artist_mbids: Sequence[str],
    primary_type: str,
    secondary_types: Sequence[str],
    date_text: str,
    published_at: datetime,
    source_name: str,
    release_mbid: str | None = None,
    first_release_date: str | None = None,
) -> tuple[Item, datetime]:
    payload: dict[str, object] = {
        "artist": artist,
        "artist_mbids": list(artist_mbids),
        "release_group_mbid": rg_mbid,
        "primary_type": primary_type,
        "secondary_types": list(secondary_types),
        "release_date": date_text,
        "source_name": source_name,
        "open_at": "source",
    }
    if release_mbid is not None:
        payload["release_mbid"] = release_mbid
    if first_release_date is not None:
        payload["first_release_date"] = first_release_date
    item = Item(
        type="album",
        schema_version=1,
        external_id=rg_mbid,
        title=title,
        url=f"{MUSICBRAINZ_GROUP_URL}{rg_mbid}",
        published_at=published_at,
        payload=payload,
    )
    return item, published_at


def _recent_items(
    document: Mapping[str, object],
    follows: Mapping[str, FollowedArtist],
    include_types: frozenset[str],
) -> list[tuple[Item, datetime]]:
    payload = document.get("payload")
    if not isinstance(payload, Mapping):
        return []
    rows = payload.get("releases")
    if not isinstance(rows, list):
        return []
    items: list[tuple[Item, datetime]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        raw_mbids = row.get("artist_mbids")
        if not isinstance(raw_mbids, list):
            continue
        matched = [
            mbid
            for mbid in (value.lower() if isinstance(value, str) else None for value in raw_mbids)
            if mbid is not None and mbid in follows
        ]
        if not matched:
            continue
        rg_mbid = _numbered(row.get("release_group_mbid"))
        title = _clean(row.get("release_name"))
        primary = _clean(row.get("release_group_primary_type"))
        dated = _stated_date(row.get("release_date"))
        if rg_mbid is None or title is None or primary is None or dated is None:
            continue
        if primary.casefold() not in include_types:
            continue
        artist = _clean(row.get("artist_credit_name")) or follows[matched[0]].name
        date_text, published_at = dated
        items.append(
            _item(
                title=title,
                rg_mbid=rg_mbid,
                artist=artist,
                artist_mbids=matched,
                primary_type=primary,
                secondary_types=[],
                date_text=date_text,
                published_at=published_at,
                source_name="ListenBrainz",
                release_mbid=_numbered(row.get("release_mbid")),
            )
        )
    return items


def _group_items(
    document: Mapping[str, object],
    follow: FollowedArtist,
    include_types: frozenset[str],
) -> list[tuple[Item, datetime]]:
    rows = document.get("release-groups")
    if not isinstance(rows, list):
        return []
    items: list[tuple[Item, datetime]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        rg_mbid = _numbered(row.get("id"))
        title = _clean(row.get("title"))
        primary = _clean(row.get("primary-type"))
        dated = _stated_date(row.get("first-release-date"))
        if rg_mbid is None or title is None or primary is None or dated is None:
            continue
        if primary.casefold() not in include_types:
            continue
        raw_secondary = row.get("secondary-types")
        secondary = (
            [value for value in raw_secondary if isinstance(value, str) and value.strip()]
            if isinstance(raw_secondary, list)
            else []
        )
        credits = row.get("artist-credit")
        matched: list[str] = []
        artist_name: str | None = None
        if isinstance(credits, list):
            for credit in credits:
                if not isinstance(credit, Mapping):
                    continue
                artist = credit.get("artist")
                artist_id = _numbered(artist.get("id")) if isinstance(artist, Mapping) else None
                if artist_id is not None and artist_id in {follow.mbid}:
                    matched.append(artist_id)
                    artist_label = (
                        _clean(artist.get("name")) if isinstance(artist, Mapping) else None
                    )
                    artist_name = _clean(credit.get("name")) or artist_label or artist_name
        if not matched:
            continue
        date_text, published_at = dated
        items.append(
            _item(
                title=title,
                rg_mbid=rg_mbid,
                artist=artist_name or follow.name,
                artist_mbids=matched,
                primary_type=primary,
                secondary_types=secondary,
                date_text=date_text,
                published_at=published_at,
                source_name="MusicBrainz",
                first_release_date=date_text,
            )
        )
    return items


def _follow_list(ctx) -> list[FollowedArtist]:
    raw = ctx.follows
    follows: list[FollowedArtist] = []
    seen: set[str] = set()
    if not isinstance(raw, tuple):
        return follows
    for value in raw:
        if not isinstance(value, FollowedArtist):
            continue
        mbid = _numbered(value.mbid)
        if mbid is None or mbid in seen:
            continue
        seen.add(mbid)
        follows.append(
            FollowedArtist(mbid=mbid, name=value.name, disambiguation=value.disambiguation)
        )
    return follows


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    follows = _follow_list(ctx)
    if not follows:
        return []
    by_mbid = {follow.mbid: follow for follow in follows}
    include = frozenset(clean.include_types)
    items: list[tuple[Item, datetime]] = []
    recent_failure = await _get_json(
        ctx,
        LISTENBRAINZ_FRESH,
        {"days": str(clean.fresh_days)},
        pacer=None,
    )
    if isinstance(recent_failure, TypedFailure):
        ctx.log("warning", "music_releases.listenbrainz %s", recent_failure.kind)
    else:
        items.extend(_recent_items(recent_failure, by_mbid, include))
    cursor = ctx.state.get("cursor")
    if (
        isinstance(cursor, bool)
        or not isinstance(cursor, int)
        or cursor < 0
        or cursor >= len(follows)
    ):
        cursor = 0
    pacer = _MUSICBRAINZ_PACER
    started = time.monotonic()
    processed = 0
    while processed < clean.max_artists and cursor < len(follows):
        if time.monotonic() - started > MAX_FETCH_SECONDS:
            break
        follow = follows[cursor]
        document = await _get_json(
            ctx,
            MUSICBRAINZ_GROUPS,
            {
                "artist": follow.mbid,
                "fmt": "json",
                "inc": "artist-credits",
                "type": "|".join(clean.include_types),
                "limit": "100",
            },
            pacer=pacer,
        )
        if isinstance(document, TypedFailure):
            ctx.state["cursor"] = cursor
            return document
        items.extend(_group_items(document, follow, include))
        cursor += 1
        processed += 1
        ctx.state["cursor"] = cursor if cursor < len(follows) else 0
    deduped: dict[str, tuple[Item, datetime]] = {}
    for item, published_at in items:
        deduped.setdefault(item["external_id"], (item, published_at))
    ordered = sorted(
        deduped.values(),
        key=lambda pair: (pair[1], pair[0]["external_id"]),
        reverse=True,
    )
    kept = ordered[: clean.limit]
    ctx.log(
        "info",
        "music_releases artists=%d kept=%d",
        processed,
        len(kept),
    )
    return [item for item, _ in kept]
