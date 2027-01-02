"""YouTube channel search, canonical URL detection and API error mapping."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlencode, urlsplit

from thedailytea_sdk.sdk import SearchCandidate, SearchQuery, TypedFailure, UrlMatch

SITE = "https://www.youtube.com"
API = "https://www.googleapis.com/youtube/v3"
_CHANNEL_ID = r"UC[A-Za-z0-9_-]{22}"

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


def _canonical(raw: str) -> str | None:
    value = raw.strip()
    if not value:
        return None
    if value.startswith("@"):
        value = f"{SITE}/{value}"
    elif "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if host in ("youtu.be", "www.youtu.be"):
        video = segments[0] if segments else ""
        return f"{SITE}/watch?v={video}" if re.fullmatch(r"[A-Za-z0-9_-]{11}", video) else None
    if host not in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        return None
    first = segments[0] if segments else ""
    second = segments[1] if len(segments) > 1 else ""
    if first.startswith("@") and re.fullmatch(r"[^/?#\s]{2,101}", first):
        return f"{SITE}/{first.lower()}"
    if first == "channel" and re.fullmatch(_CHANNEL_ID, second):
        return f"{SITE}/channel/{second}"
    if first in ("c", "user") and second and not re.search(r"[/?#\s]", second):
        return f"{SITE}/{first}/{second}"
    if first == "playlist":
        playlist = parse_qs(parts.query).get("list", [""])[0]
        return (
            f"{SITE}/playlist?list={playlist}"
            if re.fullmatch(r"[A-Za-z0-9_-]{10,64}", playlist)
            else None
        )
    if first == "watch":
        video = parse_qs(parts.query).get("v", [""])[0]
        return f"{SITE}/watch?v={video}" if re.fullmatch(r"[A-Za-z0-9_-]{11}", video) else None
    if first in ("shorts", "live", "embed") and re.fullmatch(r"[A-Za-z0-9_-]{11}", second):
        return f"{SITE}/watch?v={second}"
    if first == "feeds" and len(segments) > 1 and segments[1] == "videos.xml":
        channel = parse_qs(parts.query).get("channel_id", [""])[0]
        if re.fullmatch(_CHANNEL_ID, channel):
            return f"{SITE}/channel/{channel}"
    return None


def match_url(value: str) -> UrlMatch | None:
    """A YouTube channel, playlist or video address as the plugin's canonical URL."""
    canonical = _canonical(value)
    if canonical is None:
        return None
    path = canonical.removeprefix(SITE)
    name = (
        path[1:]
        if path.startswith("/@")
        else ("YouTube playlist" if path.startswith("/playlist") else "YouTube channel")
    )
    return UrlMatch(
        config={"url": canonical},
        source_name=name[:100],
        canonical_url=canonical,
    )


async def search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure:
    """Channel lookup through the YouTube Data API; needs a configured key."""
    key = query.credentials.get("api_key")
    text = query.text.strip()
    if not key:
        return TypedFailure("auth_required", "youtube api key required")
    if not text:
        return TypedFailure("schema_violation", "search query is empty")
    limit = max(1, min(query.limit, 10))
    params = {"part": "snippet", "type": "channel", "q": text, "maxResults": limit}
    url = f"{API}/search?{urlencode(params)}"
    response = await ctx.http.get(
        url, headers={"Accept": "application/json", "X-Goog-Api-Key": key}
    )
    try:
        body = json.loads(response.content)
    except ValueError:
        body = None
    if response.status_code >= 400:
        reasons = _error_reasons(body)
        if reasons & _QUOTA or response.status_code == 429:
            return TypedFailure("rate_limited", "youtube api rate limited")
        if (
            reasons & _KEY_REFUSED
            or response.status_code == 401
            or (response.status_code == 400 and _says_key(body))
        ):
            return TypedFailure("auth_required", "youtube api key rejected")
        if response.status_code == 404:
            return TypedFailure("not_found", "youtube search not found")
        if response.status_code >= 500:
            return TypedFailure("unreachable", f"http {response.status_code}")
        return TypedFailure("refused", f"http {response.status_code}")
    if not isinstance(body, dict):
        return TypedFailure("parse_error", "youtube search answer is not JSON")
    items = body.get("items")
    if not isinstance(items, list):
        return TypedFailure("parse_error", "youtube search answer has no items")
    found: list[SearchCandidate] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        identifier = item.get("id")
        channel_id = identifier.get("channelId") if isinstance(identifier, dict) else None
        snippet = item.get("snippet")
        if not isinstance(channel_id, str) or not re.fullmatch(_CHANNEL_ID, channel_id):
            continue
        title = snippet.get("title") if isinstance(snippet, dict) else None
        if not isinstance(title, str) or not title.strip():
            continue
        thumbnails = snippet.get("thumbnails") if isinstance(snippet, dict) else None
        image = None
        if isinstance(thumbnails, dict):
            for size in ("high", "medium", "default"):
                entry = thumbnails.get(size)
                if (
                    isinstance(entry, dict)
                    and isinstance(entry.get("url"), str)
                    and entry["url"].startswith("https://")
                ):
                    image = entry["url"]
                    break
        canonical = f"{SITE}/channel/{channel_id}"
        found.append(
            {
                "id": channel_id,
                "display_name": title.strip()[:100],
                "source_name": title.strip()[:100],
                "config": {"url": canonical},
                "avatar_url": image,
                "url": canonical,
            }
        )
        if len(found) >= limit:
            break
    return found
