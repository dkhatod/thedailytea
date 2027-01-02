"""Spotify plugin: first-party, operator-trusted (docs/plugins.md, docs/plugins.md).

Reads one connected Spotify account through Spotify's Web API. The host signs
the plugin in: `config["access_token"]` is a token for the source's
`connection_id`, good for this one fetch. The plugin never sees the refresh
token or the app's secret, and it does not store the token.

Two parts, each turned on by a setting:

- **New releases** (`new_releases`): the artists the account follows
  (`GET /v1/me/following?type=artist`), then each one's albums and singles
  (`GET /v1/artists/{id}/albums`) released in the last `release_days`. One
  `article@1` item per release, "New from <artist>: <title>", published on its
  release date.
- **New episodes** (`new_episodes`): the podcasts the account has saved
  (`GET /v1/me/shows`), then each one's newest episodes
  (`GET /v1/shows/{id}/episodes`) from the last `episode_days`. One `article@1`
  item per episode, "<show>: <episode>".

Every item links to its `open.spotify.com` page (Spotify's platform rules).
Items are `article@1` for the reason ADR-0045 gives: the default feed filter
would drop a type it does not know.

A problem reading the account's own lists (a refused token, a rate limit)
fails the run, so the source shows it. One artist or show that cannot be read
is left out when the rest came through.

Requests are capped: at most `max_artists` artists and 50 saved shows, four
requests at a time, so a fetch stays inside the timeout and Spotify's rate
limit.

This module may import `app.plugins.*` (the SDK) and the standard library,
nothing else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import REFUSED_401_DETAIL, FetchResult, Item, TypedFailure

API = "https://api.spotify.com/v1"
SITE = "https://open.spotify.com/"

PAGE_SIZE = 50
# Followed artists come 50 to a page; two pages is the 100-artist cap.
MAX_ARTIST_PAGES = 2
MAX_SHOWS = 50
PARALLEL = 4
ALBUMS_PER_ARTIST = 10
EPISODES_PER_SHOW = 5
_SUMMARY_MAX = 500

DEFAULTS: dict[str, object] = {
    "new_releases": True,
    "release_days": 14,
    "max_artists": 100,
    "new_episodes": True,
    "episode_days": 14,
}

_DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")


@dataclass(frozen=True)
class Config:
    token: str
    new_releases: bool
    release_days: int
    max_artists: int
    new_episodes: bool
    episode_days: int


def _int_in(value: object, low: int, high: int) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if low <= value <= high else None


def _config(config: dict[str, object]) -> Config | TypedFailure:
    token = config.get("access_token")
    if not isinstance(token, str) or not token:
        return TypedFailure("auth_required", "no access token")
    merged = {**DEFAULTS, **{k: v for k, v in config.items() if k in DEFAULTS}}
    flags = {}
    for name in ("new_releases", "new_episodes"):
        if not isinstance(merged[name], bool):
            return TypedFailure("schema_violation", f"{name} must be true or false")
        flags[name] = merged[name]
    release_days = _int_in(merged["release_days"], 1, 30)
    episode_days = _int_in(merged["episode_days"], 1, 30)
    max_artists = _int_in(merged["max_artists"], 1, 100)
    if release_days is None or episode_days is None or max_artists is None:
        return TypedFailure("schema_violation", "a number setting is out of range")
    return Config(
        token=token,
        new_releases=bool(flags["new_releases"]),
        release_days=release_days,
        max_artists=max_artists,
        new_episodes=bool(flags["new_episodes"]),
        episode_days=episode_days,
    )


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    now = ctx.now()
    gate = asyncio.Semaphore(PARALLEL)
    items: dict[str, Item] = {}
    failures: list[TypedFailure] = []

    if clean.new_releases:
        releases = await _releases(ctx, clean, now, gate)
        if isinstance(releases, TypedFailure):
            return releases  # the account's own list: a problem here must show
        found, missed = releases
        items.update(found)
        failures.extend(missed)

    if clean.new_episodes:
        episodes = await _episodes(ctx, clean, now, gate)
        if isinstance(episodes, TypedFailure):
            return episodes
        found, missed = episodes
        items.update(found)
        failures.extend(missed)

    if failures and not items:
        return failures[0]  # nothing that was asked for came through
    return list(items.values())


# --- Spotify requests -----------------------------------------------------------


async def _get(ctx, token: str, path: str, params: dict[str, object]) -> dict | TypedFailure:
    """One GET: its JSON object, or the typed reason there is none."""
    response = await ctx.http.get(
        f"{API}{path}",
        params=params,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    if response.status_code == 401:
        return TypedFailure("auth_required", REFUSED_401_DETAIL)
    if response.status_code == 429:
        wait = response.headers.get("retry-after", "")
        return TypedFailure("rate_limited", f"http 429 retry-after {wait}".strip())
    if response.status_code == 403:
        return TypedFailure("auth_required", "http 403: account not allowed for this app")
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    try:
        document = json.loads(response.content)
    except ValueError:
        return TypedFailure("parse_error", "spotify answer is not JSON")
    if not isinstance(document, dict):
        return TypedFailure("parse_error", "spotify answer is not an object")
    return document


async def _gated(gate: asyncio.Semaphore, call):
    async with gate:
        return await call


def _rows(document: dict, key: str) -> list[dict]:
    rows = document.get(key)
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


# --- new releases ------------------------------------------------------------------


async def _followed_artists(ctx, token: str, limit: int) -> list[dict] | TypedFailure:
    artists: list[dict] = []
    after: str | None = None
    for _ in range(MAX_ARTIST_PAGES):
        params: dict[str, object] = {"type": "artist", "limit": PAGE_SIZE}
        if after:
            params["after"] = after
        page = await _get(ctx, token, "/me/following", params)
        if isinstance(page, TypedFailure):
            return page
        block = page.get("artists")
        if not isinstance(block, dict):
            return TypedFailure("parse_error", "followed artists have no list")
        artists.extend(_rows(block, "items"))
        cursors = block.get("cursors")
        after = cursors.get("after") if isinstance(cursors, dict) else None
        if not after or len(artists) >= limit:
            break
    return artists[:limit]


async def _releases(
    ctx, config: Config, now: datetime, gate: asyncio.Semaphore
) -> tuple[dict[str, Item], list[TypedFailure]] | TypedFailure:
    artists = await _followed_artists(ctx, config.token, config.max_artists)
    if isinstance(artists, TypedFailure):
        return artists
    since = (now - timedelta(days=config.release_days)).date()

    async def one(artist: dict) -> list[Item] | TypedFailure:
        artist_id, name = artist.get("id"), artist.get("name")
        if not isinstance(artist_id, str) or not isinstance(name, str) or not name:
            return []
        page = await _get(
            ctx,
            config.token,
            f"/artists/{artist_id}/albums",
            {"include_groups": "album,single", "limit": ALBUMS_PER_ARTIST},
        )
        if isinstance(page, TypedFailure):
            return page
        found = (release_item(row, name, since) for row in _rows(page, "items"))
        return [item for item in found if item is not None]

    results = await asyncio.gather(*(_gated(gate, one(artist)) for artist in artists))
    items: dict[str, Item] = {}
    failures: list[TypedFailure] = []
    for result in results:
        if isinstance(result, TypedFailure):
            failures.append(result)
        else:
            for item in result:
                items.setdefault(item["external_id"], item)
    return items, failures


def release_item(album: dict, artist: str, since: date) -> Item | None:
    """One release as `article@1`, or `None` if it is old or unusable."""
    album_id, name = album.get("id"), album.get("name")
    url = _spotify_url(album)
    released = release_date(album)
    if not isinstance(album_id, str) or not isinstance(name, str) or not name:
        return None
    if url is None or released is None or released.date() < since:
        return None
    kind = "Single" if album.get("album_type") == "single" else "Album"
    tracks = album.get("total_tracks")
    detail = f" ({tracks} tracks)" if isinstance(tracks, int) and tracks > 1 else ""
    title = f"New from {artist}: {name}"
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": f"{kind} by {artist}{detail}, released {released.strftime('%d %b %Y')}.",
        "published_at": released.isoformat(),
    }
    image = cover_of(album, f"Cover of {name}")
    if image is not None:
        payload["image"] = image
    return Item(
        type="article",
        schema_version=1,
        external_id=f"release:{album_id}",
        title=title,
        url=url,
        published_at=released,
        payload=payload,
    )


# --- new episodes -------------------------------------------------------------------


async def _episodes(
    ctx, config: Config, now: datetime, gate: asyncio.Semaphore
) -> tuple[dict[str, Item], list[TypedFailure]] | TypedFailure:
    page = await _get(ctx, config.token, "/me/shows", {"limit": MAX_SHOWS})
    if isinstance(page, TypedFailure):
        return page
    shows = [
        row["show"]
        for row in _rows(page, "items")
        if isinstance(row.get("show"), dict) and isinstance(row["show"].get("id"), str)
    ]
    since = (now - timedelta(days=config.episode_days)).date()

    async def one(show: dict) -> list[Item] | TypedFailure:
        name = show.get("name")
        if not isinstance(name, str) or not name:
            return []
        listing = await _get(
            ctx,
            config.token,
            f"/shows/{show['id']}/episodes",
            {"limit": EPISODES_PER_SHOW, "market": "from_token"},
        )
        if isinstance(listing, TypedFailure):
            return listing
        found = (episode_item(row, show, name, since) for row in _rows(listing, "items"))
        return [item for item in found if item is not None]

    results = await asyncio.gather(*(_gated(gate, one(show)) for show in shows))
    items: dict[str, Item] = {}
    failures: list[TypedFailure] = []
    for result in results:
        if isinstance(result, TypedFailure):
            failures.append(result)
        else:
            for item in result:
                items.setdefault(item["external_id"], item)
    return items, failures


def episode_item(episode: dict, show: dict, show_name: str, since: date) -> Item | None:
    """One podcast episode as `article@1`, or `None` if it is old or unusable."""
    episode_id, name = episode.get("id"), episode.get("name")
    url = _spotify_url(episode)
    released = release_date(episode)
    if not isinstance(episode_id, str) or not isinstance(name, str) or not name:
        return None
    if url is None or released is None or released.date() < since:
        return None
    title = f"{show_name}: {name}"
    description = episode.get("description")
    text = description.strip() if isinstance(description, str) else ""
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": text[:_SUMMARY_MAX] or f"New episode of {show_name}.",
        "published_at": released.isoformat(),
    }
    if text:
        payload["body"] = [
            {"kind": "paragraph", "text": paragraph.strip()}
            for paragraph in text.split("\n")
            if paragraph.strip()
        ]
    image = cover_of(episode, f"Cover of {name}") or cover_of(show, f"Cover of {show_name}")
    if image is not None:
        payload["image"] = image
    return Item(
        type="article",
        schema_version=1,
        external_id=f"episode:{episode_id}",
        title=title,
        url=url,
        published_at=released,
        payload=payload,
    )


# --- shared ---------------------------------------------------------------------------


def _spotify_url(row: dict) -> str | None:
    urls = row.get("external_urls")
    url = urls.get("spotify") if isinstance(urls, dict) else None
    return url if isinstance(url, str) and url.startswith(SITE) else None


def release_date(row: dict) -> datetime | None:
    """Spotify's `release_date` ("2026", "2026-11" or "2026-11-05") as a UTC moment."""
    text = row.get("release_date")
    match = _DATE.match(text) if isinstance(text, str) else None
    if match is None:
        return None
    year, month, day = (int(part) if part else 1 for part in match.groups())
    try:
        return datetime(year, month, day, tzinfo=UTC)
    except ValueError:
        return None


def cover_of(row: dict, alt: str) -> dict[str, object] | None:
    images = row.get("images")
    first = images[0] if isinstance(images, list) and images else None
    url = first.get("url") if isinstance(first, dict) else None
    if isinstance(url, str) and url.startswith("https://"):
        return {"url": url, "alt": alt}
    return None
