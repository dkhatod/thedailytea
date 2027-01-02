"""Google News topic/search identity lookup and URL detection."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, quote, urlsplit

from thedailytea_sdk.sdk import SearchCandidate, SearchQuery, TypedFailure, UrlMatch

from .related import SITE

TOPICS = (
    "WORLD",
    "NATION",
    "BUSINESS",
    "TECHNOLOGY",
    "ENTERTAINMENT",
    "SPORTS",
    "SCIENCE",
    "HEALTH",
)
EDITIONS = ("US:en", "GB:en", "CA:en", "AU:en", "IN:en", "IE:en", "NZ:en", "SG:en")
DEFAULT_EDITION = "US:en"
DEFAULT_LIMIT = 15
MAX_LIMIT = 50

_FEED = re.compile(
    rf"^(?:topic:(?P<topic>{'|'.join(TOPICS)})"
    r"|topic-id:(?P<topic_id>[A-Za-z0-9_-]{10,200})"
    r"|search:(?P<search>\S.{0,199}))$"
)
_FEED_ACCEPT = "application/rss+xml, application/xml;q=0.9, */*;q=0.5"


def feed_url(feed: str, edition: str) -> str | None:
    """The RSS address for a `feed` value in an edition; `None` if it is not one."""
    m = _FEED.match(feed)
    if m is None or edition not in EDITIONS:
        return None
    country, language = edition.split(":")
    params = f"hl={language}-{country}&gl={country}&ceid={country}:{language}"
    if m["topic"]:
        return f"{SITE}/rss/headlines/section/topic/{m['topic']}?{params}"
    if m["topic_id"]:
        return f"{SITE}/rss/topics/{m['topic_id']}?{params}"
    return f"{SITE}/rss/search?q={quote(m['search'], safe='')}&{params}"


_TOPIC_ALIASES = {
    "world": "WORLD",
    "nation": "NATION",
    "u.s.": "NATION",
    "us": "NATION",
    "business": "BUSINESS",
    "technology": "TECHNOLOGY",
    "tech": "TECHNOLOGY",
    "entertainment": "ENTERTAINMENT",
    "sports": "SPORTS",
    "science": "SCIENCE",
    "health": "HEALTH",
}


def _source_name(feed: str) -> str:
    kind, _, value = feed.partition(":")
    if kind == "topic" and value:
        return f"Google News · {value[0]}{value[1:].lower()}"[:100]
    if kind == "search" and value:
        return f"Google News · {value}"[:100]
    return "Google News topic"


def _news_url_match(raw: str) -> str | None:
    value = raw.strip()
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if (parts.hostname or "").lower() != "news.google.com":
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if segments and segments[0] == "rss":
        segments = segments[1:]
    if segments and segments[0] == "search":
        words = " ".join((parse_qs(parts.query).get("q") or [""])[0].split())
        if not words or len(words) > 200:
            return None
        feed = f"search:{words}"
        return feed if _FEED.match(feed) else None
    if (
        len(segments) >= 2
        and segments[0] == "topics"
        and re.fullmatch(r"[A-Za-z0-9_-]{10,200}", segments[1])
    ):
        return f"topic-id:{segments[1]}"
    if (
        len(segments) >= 4
        and segments[0] == "headlines"
        and segments[1] == "section"
        and segments[2] == "topic"
        and segments[3].upper() in TOPICS
    ):
        return f"topic:{segments[3].upper()}"
    return None


def _feed_for_query(text: str) -> str | None:
    value = " ".join(text.split())
    if not value:
        return None
    topic = _TOPIC_ALIASES.get(value.lower())
    if topic is not None:
        return f"topic:{topic}"
    if _FEED.match(value):
        return value
    matched = _news_url_match(value)
    if matched is not None:
        return matched
    if "://" in value or value.startswith("www.") or value.startswith("news.google.com"):
        return None
    return f"search:{value[:200]}" if _FEED.match(f"search:{value[:200]}") else None


def match_url(value: str) -> UrlMatch | None:
    """A Google News topic/search URL as the plugin's feed identity."""
    raw = value.strip()
    if not raw:
        return None
    matched = _news_url_match(raw)
    if matched is None and _FEED.match(raw) and not raw.startswith("http"):
        matched = raw
    if matched is None:
        return None
    edition = DEFAULT_EDITION
    url = feed_url(matched, edition)
    return UrlMatch(
        config={"feed": matched},
        source_name=_source_name(matched),
        canonical_url=url,
        feed_urls=(url,) if url else (),
    )


async def search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure:
    """Turn typed topic/search words into a Google News source identity."""
    feed = _feed_for_query(query.text)
    if feed is None:
        return TypedFailure("schema_violation", "no Google News topic or search words")
    if feed_url(feed, DEFAULT_EDITION) is None:
        return TypedFailure("schema_violation", "no Google News topic or search words")
    name = _source_name(feed)
    return [
        {
            "id": feed,
            "display_name": name,
            "source_name": name,
            "config": {"feed": feed},
            "avatar_url": None,
            "url": None,
        }
    ]
