"""YouTube plugin: first-party, operator-trusted (docs/plugins.md, docs/adr/0046).

Follows one YouTube channel or playlist (`config["url"]`; a video link follows
the channel that posted it) and returns one `video@1` item per video. The
team's brief: pull **as much as YouTube says** about each video; what the
paper prints is decided later, in the layout, not here.

Two sources of data:

- **The public feed** (`/feeds/videos.xml`), no setup: the newest 15 videos
  with id, channel, title, description, thumbnail, publish and update times,
  view count and like count. YouTube's feed endpoint has known on-and-off
  periods of answering 404 to everyone (seen 2026-11-09), so a feed 404 is
  `unreachable` (tried again), never "this channel does not exist".
- **The YouTube Data API v3**, when the source has an `api_key` (a write-only
  secret, ADR-0014): everything above plus length, comments, tags, category,
  topics, language, live status and times, captions, licence, definition,
  made-for-kids, every thumbnail size and the channel's own stats, for up to
  50 videos. The key travels only in the `X-Goog-Api-Key` header, never in a
  URL, an item or a failure. A key Google refuses fails the run as
  `auth_required`; a spent quota or a Google outage falls back to the feed,
  so the paper still gets videos.

Whether a video is a Short is checked on both paths with one small request
(`HEAD /shorts/<id>`: 200 is a Short, a redirect is not), because the API has
no field for it.

A handle (`@name`), `/c/` or video link without a key is looked up from its
YouTube page once and its channel id kept in `ctx.state["channels"]`; the
lookup is retried when YouTube answers 404.

This module may import `app.plugins.*` (the SDK) and the standard library,
nothing else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import asyncio
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from app.plugins.feedparse import http_failure
from app.plugins.sdk import FetchResult, Item, TypedFailure

from .shorts import SHORTS_CONCURRENCY as SHORTS_CONCURRENCY
from .shorts import _mark_shorts
from .shorts import is_short as is_short

SITE = "https://www.youtube.com"
API = "https://www.googleapis.com/youtube/v3"
DEFAULT_LIMIT = 15
MAX_LIMIT = 50
#: How many watch pages the duration pass may read at once. Each one is ~1.4 MB, so the bound is
#: the configured `duration_limit` and the concurrency is small on purpose (TASK-DK0307).
DURATION_CONCURRENCY = 2
#: Where a length came from, recorded beside it. The watch page is YouTube's own HTML: no key, no
#: cookie, and it may change — which is why the number states its source.
DURATION_SOURCE = "watch-page"
_SUMMARY_MAX = 500

ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"
MEDIA = "{http://search.yahoo.com/mrss/}"

_CHANNEL_ID = r"UC[A-Za-z0-9_-]{22}"
_LINK = re.compile(
    r"^https://www\.youtube\.com/(?:"
    rf"channel/(?P<channel>{_CHANNEL_ID})"
    r"|@(?P<handle>[^/?#\s]{1,100})"
    r"|(?P<legacy>c|user)/(?P<name>[^/?#\s]{1,100})"
    r"|playlist\?list=(?P<playlist>[A-Za-z0-9_-]{10,64})"
    r"|watch\?v=(?P<video>[A-Za-z0-9_-]{11})"
    r")$"
)
_FEED_CHANNEL = re.compile(
    r'<link rel="alternate" type="application/rss\+xml"[^>]*?'
    rf'href="https://www\.youtube\.com/feeds/videos\.xml\?channel_id=({_CHANNEL_ID})"'
)
_EXTERNAL_ID = re.compile(rf'"externalId":"({_CHANNEL_ID})"')
_DURATION = re.compile(r"^P(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>\d+)S)?)?$")
_LIVE = {"none": "none", "upcoming": "upcoming", "live": "live"}
_THUMB_ORDER = ("maxres", "standard", "high", "medium", "default")

#: Every still size YouTube documents for a video, smallest first: the form's name and the pixels
#: YouTube publishes for it. A 4:3 form carries the 16:9 picture letterboxed inside it (45 px of
#: bar at each edge of a 360-high file), which `content_box` states as frame shares.
STILL_FORMS: tuple[tuple[str, int, int, tuple[float, float, float, float] | None], ...] = (
    ("mqdefault.jpg", 320, 180, None),
    ("hqdefault.jpg", 480, 360, (0.0, 0.125, 1.0, 0.875)),
    ("sddefault.jpg", 640, 480, (0.0, 0.125, 1.0, 0.875)),
    ("maxresdefault.jpg", 1280, 720, None),
)
#: The length YouTube's own player response states, in seconds. Read from the page, not an API.
_LENGTH_SECONDS = re.compile(r'"lengthSeconds":"(\d{1,6})"')

# Google's error reasons, by what they mean for the reader.
_KEY_REFUSED = frozenset(
    {
        "keyInvalid",
        "keyExpired",
        "accessNotConfigured",
        "ipRefererBlocked",
        "API_KEY_INVALID",
        "API_KEY_SERVICE_BLOCKED",
        "SERVICE_DISABLED",
    }
)
_QUOTA = frozenset(
    {
        "quotaExceeded",
        "dailyLimitExceeded",
        "rateLimitExceeded",
        "userRateLimitExceeded",
        "RATE_LIMIT_EXCEEDED",
    }
)


# --- Config ----------------------------------------------------------------------


@dataclass(frozen=True)
class Link:
    """What the source follows: one of channel, handle, c, user, playlist, video."""

    kind: str
    value: str


@dataclass(frozen=True)
class Config:
    link: Link
    limit: int
    api_key: str | None
    #: How many of the newest videos to read a watch page for. 0 is off, and off is the default:
    #: the pass costs ~1.4 MB a video (TASK-DK0307).
    duration_limit: int = 0


def parse_link(url: object) -> Link | None:
    """A canonical source address (see `config.schema.json`) as a `Link`."""
    if not isinstance(url, str):
        return None
    m = _LINK.match(url)
    if m is None:
        return None
    if m["channel"]:
        return Link("channel", m["channel"])
    if m["handle"]:
        return Link("handle", m["handle"])
    if m["legacy"]:
        return Link(m["legacy"], m["name"])
    if m["playlist"]:
        return Link("playlist", m["playlist"])
    return Link("video", m["video"])


def _config(config: dict[str, object]) -> Config | TypedFailure:
    link = parse_link(config.get("url"))
    if link is None:
        return TypedFailure(
            "schema_violation", "config.url is not a YouTube channel, playlist or video"
        )
    limit = config.get("limit", DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        return TypedFailure("schema_violation", "config.limit is out of range")
    key = config.get("api_key")
    if key is not None and not isinstance(key, str):
        return TypedFailure("schema_violation", "config.api_key is not text")
    key = key.strip() if isinstance(key, str) else ""
    if key and any(c.isspace() for c in key):
        return TypedFailure("schema_violation", "config.api_key is not an API key")
    duration_limit = config.get("duration_limit", 0)
    if (
        not isinstance(duration_limit, int)
        or isinstance(duration_limit, bool)
        or not 0 <= duration_limit <= MAX_LIMIT
    ):
        return TypedFailure("schema_violation", "config.duration_limit is out of range")
    return Config(link=link, limit=limit, api_key=key or None, duration_limit=duration_limit)


# --- Fetch -----------------------------------------------------------------------


class _Fallback(Exception):
    """The API cannot answer now (quota, outage): read the public feed instead."""


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    now = ctx.now()
    if clean.api_key:
        try:
            videos = await _via_api(ctx, clean, now)
        except _Fallback:
            videos = await _via_feed(ctx, clean, now)
    else:
        videos = await _via_feed(ctx, clean, now)
    if isinstance(videos, TypedFailure):
        return videos
    await _mark_shorts(ctx, videos)
    if clean.duration_limit:
        await read_durations(ctx, videos, clean.duration_limit)
    return [video_item(v) for v in videos]


# --- The public feed --------------------------------------------------------------


async def _via_feed(
    ctx, config: Config, now: datetime, *, retried: bool = False
) -> list[dict] | TypedFailure:
    key = _channel_cache_key(config.link)
    cached = key is not None and _cached_channel(ctx, config.link) is not None
    target = await _feed_url(ctx, config.link)
    if isinstance(target, TypedFailure):
        return target
    response = await ctx.http.get(target, headers={"Accept": "application/atom+xml"})
    if response.status_code == 404:
        if not retried and cached and key is not None:
            # A cached channel id can go stale: drop it and read the page once for the new id.
            ctx.state["channels"].pop(key, None)
            return await _via_feed(ctx, config, now, retried=True)
        # YouTube's feed endpoint answers 404 to everyone for hours at a time
        # (seen 2026-11-09, and reported since 2024): retry, never "not found".
        return TypedFailure("unreachable", "youtube feed answered 404")
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    videos = parse_youtube_feed(response.content, now)
    if isinstance(videos, TypedFailure):
        return videos
    return videos[: config.limit]


async def _feed_url(ctx, link: Link) -> str | TypedFailure:
    """The `videos.xml` address for a link, looking a page up when needed."""
    if link.kind == "channel":
        return f"{SITE}/feeds/videos.xml?channel_id={link.value}"
    if link.kind == "playlist":
        return f"{SITE}/feeds/videos.xml?playlist_id={link.value}"
    channel = await channel_from_page(ctx, link)
    if isinstance(channel, TypedFailure):
        return channel
    return f"{SITE}/feeds/videos.xml?channel_id={channel}"


def _channel_cache_key(link: Link) -> str | None:
    """The `ctx.state["channels"]` key for a link that needs a page lookup, else `None`."""
    if link.kind in ("channel", "playlist"):
        return None
    return f"{link.kind}:{link.value}"


def _cached_channel(ctx, link: Link) -> str | None:
    cache = ctx.state.get("channels")
    if not isinstance(cache, dict):
        return None
    remembered = cache.get(_channel_cache_key(link) or "")
    if isinstance(remembered, dict) and isinstance(remembered.get("id"), str):
        return str(remembered["id"])
    return None


async def channel_from_page(ctx, link: Link) -> str | TypedFailure:
    """The channel id behind a handle, `/c/` or `/user/` name or video, from its page.

    A `/user/` name has a feed of its own (`videos.xml?user=`), but it answers
    404 while channel feeds answer (checked 2026-11-09), so it goes through
    its page like the others. A cached id is returned at once; the feed path
    drops that cache entry and calls back here when its feed answers 404
    (`_via_feed`), so a stale id is refreshed.
    """
    cache = ctx.state.get("channels")
    if not isinstance(cache, dict):
        cache = {}
        ctx.state["channels"] = cache
    key = _channel_cache_key(link) or f"{link.kind}:{link.value}"
    remembered = _cached_channel(ctx, link)
    if remembered is not None:
        return remembered
    if link.kind == "video":
        url = f"{SITE}/watch?v={link.value}"
    elif link.kind == "handle":
        url = f"{SITE}/@{quote(link.value, safe='')}"
    else:
        url = f"{SITE}/{link.kind}/{quote(link.value, safe='')}"
    response = await ctx.http.get(url, headers={"Accept": "text/html"})
    if response.status_code == 404:
        cache.pop(key, None)
        return TypedFailure("not_found", f"youtube {link.kind} not found")
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    if urlsplit(str(response.url)).hostname not in (
        "www.youtube.com",
        "youtube.com",
        "m.youtube.com",
    ):
        return TypedFailure("parse_error", "youtube answered with a consent page; add an API key")
    page = response.text
    if link.kind == "video":
        found = re.search(
            rf'"videoDetails":\{{"videoId":"{re.escape(link.value)}".{{0,4000}}?"channelId":"({_CHANNEL_ID})"',
            page,
        )
    else:
        found = _FEED_CHANNEL.search(page) or _EXTERNAL_ID.search(page)
    if found is None:
        return TypedFailure("parse_error", "youtube page names no channel; add an API key")
    cache[key] = {"id": found.group(1), "at": ctx.now().isoformat()}
    return found.group(1)


def parse_youtube_feed(document: bytes, now: datetime) -> list[dict] | TypedFailure:
    """A channel or playlist feed as video records (see `empty_video`)."""
    if b"<!ENTITY" in document:
        return TypedFailure("parse_error", "feed declares entities")
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above
    except ET.ParseError:
        return TypedFailure("parse_error", "youtube feed is not well-formed XML")
    if root.tag != f"{ATOM}feed":
        return TypedFailure("parse_error", "youtube feed is not Atom")
    playlist = _text(root.find(f"{YT}playlistId")) or None
    videos = []
    for entry in root.findall(f"{ATOM}entry"):
        video_id = _text(entry.find(f"{YT}videoId"))
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            continue
        group = entry.find(f"{MEDIA}group")
        record = empty_video(video_id, source="feed")
        channel_id = _text(entry.find(f"{YT}channelId"))
        record.update(
            title=_text(entry.find(f"{ATOM}title")),
            published_at=_iso(_text(entry.find(f"{ATOM}published"))),
            updated_at=_iso(_text(entry.find(f"{ATOM}updated"))),
            description=_text(group.find(f"{MEDIA}description")) if group is not None else "",
            channel_id=channel_id if re.fullmatch(_CHANNEL_ID, channel_id) else None,
            channel_title=_text(entry.find(f"{ATOM}author/{ATOM}name")) or None,
            channel_url=_text(entry.find(f"{ATOM}author/{ATOM}uri")) or None,
            playlist_id=playlist,
        )
        if group is not None:
            thumb = group.find(f"{MEDIA}thumbnail")
            if thumb is not None and thumb.get("url", "").startswith("https://"):
                record["thumbnails"] = {
                    "high": {
                        "url": thumb.get("url"),
                        "width": _int(thumb.get("width")),
                        "height": _int(thumb.get("height")),
                    }
                }
            rating = group.find(f"{MEDIA}community/{MEDIA}starRating")
            stats = group.find(f"{MEDIA}community/{MEDIA}statistics")
            record["stats"] = {
                "views": _int(stats.get("views")) if stats is not None else None,
                # The feed's star rating is YouTube's like count.
                "likes": _int(rating.get("count")) if rating is not None else None,
                "comments": None,
                "as_of": now.isoformat(),
            }
        videos.append(record)
    return videos


# --- The YouTube Data API -------------------------------------------------------------


async def _api(ctx, method: str, params: dict[str, object], key: str) -> dict:
    """One Data API call's answer.

    Raises `_Fallback` when the API cannot answer now (spent quota, outage,
    network) and `_Refused` with the typed failure when the answer is final.
    """
    url = f"{API}/{method}?{urlencode(params)}"
    try:
        response = await ctx.http.get(
            url, headers={"Accept": "application/json", "X-Goog-Api-Key": key}
        )
    except Exception as exc:  # network trouble: the feed may still answer
        raise _Fallback() from exc
    try:
        body = json.loads(response.content)
    except ValueError:
        body = None
    if response.status_code >= 400:
        reasons = _error_reasons(body)
        if reasons & _QUOTA or response.status_code == 429:
            raise _Fallback()
        if (
            reasons & _KEY_REFUSED
            or response.status_code == 401
            or (response.status_code == 400 and _says_key(body))
        ):
            raise _Refused(TypedFailure("auth_required", "youtube api key rejected"))
        if response.status_code in (403, 404):
            # e.g. `playlistNotFound`, `playlistItemsNotAccessible` (private)
            raise _Refused(TypedFailure("not_found", "youtube says it is missing or private"))
        if response.status_code >= 500:
            raise _Fallback()
        raise _Refused(TypedFailure("parse_error", f"youtube api answered {response.status_code}"))
    if not isinstance(body, dict):
        raise _Refused(TypedFailure("parse_error", "youtube api answer is not JSON"))
    return body


class _Refused(Exception):
    def __init__(self, failure: TypedFailure) -> None:
        super().__init__(failure.kind)
        self.failure = failure


def _error_reasons(body: object) -> set[str]:
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return set()
    reasons = {str(e.get("reason")) for e in error.get("errors", []) if isinstance(e, dict)}
    for detail in error.get("details", []) if isinstance(error.get("details"), list) else []:
        if isinstance(detail, dict) and detail.get("reason"):
            reasons.add(str(detail["reason"]))
    if error.get("status"):
        reasons.add(str(error["status"]))
    return reasons


def _says_key(body: object) -> bool:
    error = body.get("error") if isinstance(body, dict) else None
    message = str(error.get("message", "")) if isinstance(error, dict) else ""
    return "api key" in message.lower()


_VIDEO_PARTS = (
    "snippet,contentDetails,statistics,status,liveStreamingDetails,topicDetails,recordingDetails"
)
_CHANNEL_PARTS = "snippet,statistics,contentDetails,brandingSettings"


async def _via_api(ctx, config: Config, now: datetime) -> list[dict] | TypedFailure:
    key = config.api_key or ""
    link = config.link
    try:
        channel: dict | None = None
        if link.kind == "playlist":
            uploads = link.value
        else:
            found = await _channel(ctx, link, key)
            if isinstance(found, TypedFailure):
                return found
            channel = found
            uploads = found.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
            if not isinstance(uploads, str):
                return TypedFailure("parse_error", "youtube channel has no uploads list")
        listing = await _api(
            ctx,
            "playlistItems",
            {"part": "contentDetails", "playlistId": uploads, "maxResults": config.limit},
            key,
        )
        ids = [
            it.get("contentDetails", {}).get("videoId")
            for it in listing.get("items", [])
            if isinstance(it, dict)
        ]
        ids = [i for i in ids if isinstance(i, str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", i)]
        if not ids:
            return []
        details = await _api(
            ctx, "videos", {"part": _VIDEO_PARTS, "id": ",".join(ids), "maxResults": 50}, key
        )
        raw = [v for v in details.get("items", []) if isinstance(v, dict)]
        categories = await _categories(ctx, raw, key)
    except _Refused as refused:
        return refused.failure
    by_id = {v.get("id"): v for v in raw}
    playlist = link.value if link.kind == "playlist" else None
    return [api_video(by_id[i], channel, categories, playlist, now) for i in ids if i in by_id]


async def _channel(ctx, link: Link, key: str) -> dict | TypedFailure:
    """The channel resource for a non-playlist link."""
    if link.kind == "channel":
        params: dict[str, object] = {"id": link.value}
    elif link.kind == "handle":
        params = {"forHandle": f"@{link.value}"}
    elif link.kind == "user":
        params = {"forUsername": link.value}
    elif link.kind == "video":
        found = await _api(ctx, "videos", {"part": "snippet", "id": link.value}, key)
        items = found.get("items") or []
        channel_id = items[0].get("snippet", {}).get("channelId") if items else None
        if not isinstance(channel_id, str):
            return TypedFailure("not_found", "youtube video not found")
        params = {"id": channel_id}
    else:  # `/c/` names have no API lookup
        channel_id = await channel_from_page(ctx, link)
        if isinstance(channel_id, TypedFailure):
            return channel_id
        params = {"id": channel_id}
    answer = await _api(ctx, "channels", {"part": _CHANNEL_PARTS, **params}, key)
    items = answer.get("items") or []
    if not items or not isinstance(items[0], dict):
        return TypedFailure("not_found", f"youtube {link.kind} not found")
    return items[0]


async def _categories(ctx, videos: list[dict], key: str) -> dict[str, str]:
    """`category id -> name`; empty when the lookup fails (names are a nicety)."""
    ids = sorted({str(v.get("snippet", {}).get("categoryId")) for v in videos} - {"None"})
    if not ids:
        return {}
    try:
        answer = await _api(ctx, "videoCategories", {"part": "snippet", "id": ",".join(ids)}, key)
    except (_Fallback, _Refused):
        return {}
    return {
        str(c.get("id")): str(c.get("snippet", {}).get("title"))
        for c in answer.get("items", [])
        if isinstance(c, dict) and c.get("snippet", {}).get("title")
    }


def api_video(
    raw: dict,
    channel: dict | None,
    categories: dict[str, str],
    playlist: str | None,
    now: datetime,
) -> dict:
    """One `videos.list` resource as a video record, keeping every useful field."""
    snippet = raw.get("snippet") or {}
    details = raw.get("contentDetails") or {}
    stats = raw.get("statistics") or {}
    status = raw.get("status") or {}
    live = raw.get("liveStreamingDetails") or {}
    topics = raw.get("topicDetails") or {}
    recording = raw.get("recordingDetails") or {}
    record = empty_video(str(raw.get("id")), source="api")
    channel_id = snippet.get("channelId")
    category_id = snippet.get("categoryId")
    record.update(
        title=str(snippet.get("title") or ""),
        published_at=_iso(snippet.get("publishedAt")),
        description=str(snippet.get("description") or ""),
        channel_id=channel_id,
        channel_title=snippet.get("channelTitle"),
        channel_url=f"{SITE}/channel/{channel_id}" if isinstance(channel_id, str) else None,
        playlist_id=playlist,
        duration_s=parse_duration(details.get("duration")),
        duration_source=(
            "data-api" if parse_duration(details.get("duration")) is not None else None
        ),
        live=_LIVE.get(str(snippet.get("liveBroadcastContent"))),
        scheduled_start=live.get("scheduledStartTime"),
        actual_start=live.get("actualStartTime"),
        actual_end=live.get("actualEndTime"),
        definition=details.get("definition"),
        dimension=details.get("dimension"),
        projection=details.get("projection"),
        captions=details.get("caption") == "true" if "caption" in details else None,
        licensed=details.get("licensedContent"),
        region_blocked=(details.get("regionRestriction") or {}).get("blocked"),
        license=status.get("license"),
        embeddable=status.get("embeddable"),
        made_for_kids=status.get("madeForKids"),
        privacy=status.get("privacyStatus"),
        tags=[t for t in snippet.get("tags", []) if isinstance(t, str)],
        category_id=category_id,
        category=categories.get(str(category_id)),
        topic_categories=[t for t in topics.get("topicCategories", []) if isinstance(t, str)],
        default_language=snippet.get("defaultLanguage"),
        default_audio_language=snippet.get("defaultAudioLanguage"),
        recording_date=recording.get("recordingDate"),
        recording_location=recording.get("location"),
        thumbnails={
            size: {"url": t.get("url"), "width": t.get("width"), "height": t.get("height")}
            for size, t in (snippet.get("thumbnails") or {}).items()
            if isinstance(t, dict) and str(t.get("url", "")).startswith("https://")
        },
        stats={
            "views": _int(stats.get("viewCount")),
            "likes": _int(stats.get("likeCount")),
            "comments": _int(stats.get("commentCount")),
            "as_of": now.isoformat(),
        },
    )
    if record["live"] == "none" and live.get("actualEndTime"):
        record["live"] = "completed"
    if channel is not None and channel.get("id") == channel_id:
        record["channel"] = channel_info(channel)
    return record


def channel_info(channel: dict) -> dict[str, object]:
    snippet = channel.get("snippet") or {}
    stats = channel.get("statistics") or {}
    branding = (channel.get("brandingSettings") or {}).get("channel") or {}
    return {
        "title": snippet.get("title"),
        "custom_url": snippet.get("customUrl"),
        "description": snippet.get("description"),
        "country": snippet.get("country") or branding.get("country"),
        "published_at": snippet.get("publishedAt"),
        "keywords": branding.get("keywords"),
        "subscribers": None
        if stats.get("hiddenSubscriberCount")
        else _int(stats.get("subscriberCount")),
        "videos": _int(stats.get("videoCount")),
        "views": _int(stats.get("viewCount")),
    }


def parse_duration(value: object) -> int | None:
    """ISO 8601 `PT1H2M3S` as seconds (3723); `None` when it is not one."""
    if not isinstance(value, str):
        return None
    m = _DURATION.match(value)
    if m is None or value in ("P", "PT"):
        return None
    d, h, mi, s = (int(m[g] or 0) for g in ("d", "h", "m", "s"))
    return ((d * 24 + h) * 60 + mi) * 60 + s


# --- Shorts (the fan-out lives in `shorts.py`) -----------------------------------------


# --- Duration, without a key ------------------------------------------------------------


def parse_length(text: str) -> int | None:
    """The length a watch page states, in seconds; `None` when it states none.

    The player response carries `"lengthSeconds":"465"` beside the video id. It is YouTube's own
    HTML, so the pattern is stated here and a page that does not match says nothing rather than
    zero: a live or an unlisted video has no length, and so has a consent page.
    """
    found = _LENGTH_SECONDS.search(text or "")
    return None if found is None else int(found.group(1))


async def watch_length(ctx, video_id: str) -> tuple[int | None, str]:
    """(seconds, why not) for one video's watch page. The reason is a typed word, never content."""
    try:
        response = await ctx.http.get(f"{SITE}/watch?v={video_id}", headers={"Accept": "text/html"})
    except Exception as error:  # a plugin may not raise at the ingest for one row
        return None, type(error).__name__.lower()
    if response.status_code != 200:
        return None, f"http_{response.status_code}"
    host = urlsplit(str(response.url)).hostname
    if host not in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        return None, "consent-page"
    seconds = parse_length(response.text)
    return (seconds, "") if seconds is not None else (None, "no-length-on-page")


async def read_durations(ctx, videos: list[dict], limit: int) -> dict[str, int]:
    """Fill `duration_s` for the newest `limit` videos, and say how it went.

    **Opt-in and bounded**, because a watch page is ~1.4 MB: only the newest `limit` videos are
    asked, at `DURATION_CONCURRENCY` at a time, and nothing else is fetched. A video whose length
    cannot be read keeps **no** `duration_s` key — not `null`, not zero — and its row prints
    without it; the reason is logged as a typed word so the report can name it and the ingest
    still succeeds (TASK-DK0307).
    """
    gate = asyncio.Semaphore(DURATION_CONCURRENCY)
    asked = {"asked": 0, "found": 0, "missing": 0}
    reasons: dict[str, int] = {}

    async def one(video: dict) -> None:
        async with gate:
            asked["asked"] += 1
            seconds, why = await watch_length(ctx, str(video["id"]))
            if seconds is None:
                asked["missing"] += 1
                reasons[why] = reasons.get(why, 0) + 1
                return
            video["duration_s"] = seconds
            video["duration_source"] = DURATION_SOURCE
            asked["found"] += 1

    await asyncio.gather(*(one(video) for video in videos[:limit]))
    if asked["missing"]:
        ctx.log(
            "warning",
            "duration pass: %s of %s watch pages gave no length (%s); those rows print without it",
            asked["missing"],
            asked["asked"],
            ", ".join(f"{why}={count}" for why, count in sorted(reasons.items())),
        )
    return asked


# --- The item -------------------------------------------------------------------------


def empty_video(video_id: str, *, source: str) -> dict[str, Any]:
    """Every field a video record has; `None` means YouTube did not say."""
    return {
        "id": video_id,
        "source": source,
        "title": "",
        "description": "",
        "published_at": None,
        "updated_at": None,
        "channel_id": None,
        "channel_title": None,
        "channel_url": None,
        "playlist_id": None,
        "duration_s": None,
        "duration_source": None,
        "is_short": None,
        "live": None,
        "scheduled_start": None,
        "actual_start": None,
        "actual_end": None,
        "definition": None,
        "dimension": None,
        "projection": None,
        "captions": None,
        "licensed": None,
        "region_blocked": None,
        "license": None,
        "embeddable": None,
        "made_for_kids": None,
        "privacy": None,
        "tags": [],
        "category_id": None,
        "category": None,
        "topic_categories": [],
        "default_language": None,
        "default_audio_language": None,
        "recording_date": None,
        "recording_location": None,
        "thumbnails": {},
        "stats": {"views": None, "likes": None, "comments": None, "as_of": None},
        "channel": None,
    }


def video_item(record: dict) -> Item:
    """A video record as `video@1`.

    The content fields (title, body, summary, url, published_at) are the same
    from the feed and the API, so adding a key never forks an item. Counts
    live under `video.stats` with the time they were read: they are not
    content (`composition/versions.py`), so they never write a new version.
    """
    video_id = record["id"]
    url = f"{SITE}/watch?v={video_id}"
    title = record["title"] or f"YouTube video {video_id}"
    body = description_blocks(record["description"])
    published = record["published_at"]
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": str(body[0]["text"])[:_SUMMARY_MAX] if body else "",
    }
    if body:
        payload["body"] = body
    if published is not None:
        payload["published_at"] = published.isoformat()
    if record["channel_title"]:
        payload["author"] = record["channel_title"]
        # The channel's own name, for the host to lift onto the source (ADR-0095 §2).
        payload["source_name"] = record["channel_title"]
    thumb = best_thumbnail(record["thumbnails"])
    if thumb is not None:
        payload["image"] = {
            **thumb,
            "alt": f"Thumbnail of {title}",
            "renditions": still_renditions(record["thumbnails"], str(thumb["url"])),
        }
    video = {k: v for k, v in record.items() if k not in ("title", "description", "published_at")}
    if video.get("duration_s") is None:
        # A length nobody read is **absent**, not zero and not `null`: the row prints without it,
        # and no shape may gate on it (TASK-DK0307). The source goes with the number it names.
        video.pop("duration_s", None)
        video.pop("duration_source", None)
    if isinstance(video.get("updated_at"), datetime):
        video["updated_at"] = video["updated_at"].isoformat()
    payload["video"] = video
    return Item(
        type="video",
        schema_version=1,
        external_id=f"yt:video:{video_id}",
        title=title,
        url=url,
        published_at=published,
        payload=payload,
    )


def description_blocks(text: str) -> list[dict[str, object]]:
    """The description as paragraphs: blank lines split them, line breaks join."""
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text or "")]
    return [{"kind": "paragraph", "text": p} for p in paragraphs if p]


def best_thumbnail(thumbnails: dict) -> dict[str, object] | None:
    for size in (*_THUMB_ORDER, *thumbnails):
        thumb = thumbnails.get(size)
        if isinstance(thumb, dict) and thumb.get("url"):
            return {k: thumb[k] for k in ("url", "width", "height") if thumb.get(k) is not None}
    return None


def still_renditions(thumbnails: dict, url: str) -> list[dict[str, object]]:
    """Every size this video's still is offered at, smallest first (ADR-0116 amendment 01).

    The API's `snippet.thumbnails` is the source's own list of sizes with the pixels YouTube
    states for each, in a response already paid for: it costs no extra request, and a size it
    omits is one YouTube does not offer. The public feed states one size (480x360), so the four
    forms YouTube documents are stated from the video id the feed already carries: a player asks
    `i.ytimg.com/vi/<id>/<form>.jpg`. `maxresdefault` is only generated for a video uploaded in
    HD, so the flow asks for it only when a box needs it, and a form that is absent is the warm
    step's report, never a smaller file printed in its place.
    """
    stated = [
        one
        for one in thumbnails.values()
        if isinstance(one, dict) and str(one.get("url", "")).startswith("https://")
    ]
    if len(stated) > 1:
        return sorted((_rendition(one) for one in stated), key=_rendition_width)
    base = url.rsplit("/", 1)[0]
    return [
        {
            "url": f"{base}/{name}",
            "w_px": width,
            "h_px": height,
            **({"content_box": list(box)} if box is not None else {}),
        }
        for name, width, height, box in STILL_FORMS
    ]


def _rendition_width(one: dict[str, object]) -> int:
    """A rendition's width, for the smallest-first order the contract states."""
    return int(str(one["w_px"]))


def _rendition(thumb: dict) -> dict[str, object]:
    """One stated thumbnail as a rendition: its url, its pixels and the box a 4:3 file carries."""
    width = _int(thumb.get("width")) or 0
    height = _int(thumb.get("height")) or 0
    one: dict[str, object] = {"url": thumb.get("url"), "w_px": width, "h_px": height}
    if width and height and abs(width / height - 4 / 3) < 0.01:
        one["content_box"] = [0.0, 0.125, 1.0, 0.875]
    return one


# --- Small parsers --------------------------------------------------------------------


def _text(node: ET.Element | None) -> str:
    return (node.text or "").strip() if node is not None else ""


def _int(value: object) -> int | None:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def _iso(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
