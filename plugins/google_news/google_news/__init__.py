"""Google News plugin: first-party, operator-trusted (docs/plugins.md, docs/adr/0078).

Follows one Google News **topic** (`topic:TECHNOLOGY`, or a topic link pasted
from Google News, `topic-id:<id>`) or **search** (`search:<words>`) in one
country **edition** (`US:en` by default), through Google News's public RSS:

- `https://news.google.com/rss/headlines/section/topic/<NAME>?hl&gl&ceid`
  (answers 302 to `/rss/topics/<id>`; `ctx.http` follows it)
- `https://news.google.com/rss/topics/<id>?hl&gl&ceid`
- `https://news.google.com/rss/search?q=<words>&hl&gl&ceid`

Each `<item>` is one story: "Headline - Outlet", the outlet's `<source>`, a
publish time, a stable `<guid>`, and an HTML `<description>` that may list the
related coverage Google clusters with it (checked live 2026-11-29). There is no
article text and no picture, and the `<link>` is Google's own
(`news.google.com/rss/articles/<id>`), which reaches the publisher only through
JavaScript in a browser, so it is the item's address.

So an item is a **headline**: its title, an outlet line ("From Reuters. Also
covered by ..."), and the related headlines as a list. Both are the item's
`body`, because the composer measures the body, not the summary. Everything
the feed says is also kept under `payload.news`.

This module may import `app.plugins.*` (the SDK) and the standard library,
nothing else (AGENTS.md hard invariant: plugin boundary).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit

from app.plugins.feedparse import http_failure
from app.plugins.sdk import FetchResult, Item, TypedFailure

SITE = "https://news.google.com"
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
# `<country>:<language>` as Google's `ceid` spells it; `hl` and `gl` follow.
EDITIONS = ("US:en", "GB:en", "CA:en", "AU:en", "IN:en", "IE:en", "NZ:en", "SG:en")
DEFAULT_EDITION = "US:en"
DEFAULT_LIMIT = 15
MAX_LIMIT = 50
_SUMMARY_MAX = 500

_FEED = re.compile(
    rf"^(?:topic:(?P<topic>{'|'.join(TOPICS)})"
    r"|topic-id:(?P<topic_id>[A-Za-z0-9_-]{10,200})"
    r"|search:(?P<search>\S.{0,199}))$"
)
_FEED_ACCEPT = "application/rss+xml, application/xml;q=0.9, */*;q=0.5"


@dataclass(frozen=True)
class Config:
    url: str
    feed: str
    edition: str
    limit: int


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


def _config(config: dict[str, object]) -> Config | TypedFailure:
    feed = config.get("feed")
    edition = config.get("edition", DEFAULT_EDITION)
    if not isinstance(feed, str) or not _FEED.match(feed):
        return TypedFailure("schema_violation", "config.feed is not a topic or a search")
    if not isinstance(edition, str) or edition not in EDITIONS:
        return TypedFailure("schema_violation", "config.edition is not a known edition")
    limit = config.get("limit", DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_LIMIT:
        return TypedFailure("schema_violation", "config.limit is out of range")
    url = feed_url(feed, edition)
    if url is None:  # both parts were just checked; kept for the type
        return TypedFailure("schema_violation", "config.feed is not a topic or a search")
    return Config(url=url, feed=feed, edition=edition, limit=limit)


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    response = await ctx.http.get(clean.url, headers={"Accept": _FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    stories = parse_news(response.content)
    if isinstance(stories, TypedFailure):
        return stories
    # Google orders a feed by relevance; the paper wants the newest.
    stories.sort(key=lambda s: s.published or datetime.min.replace(tzinfo=UTC), reverse=True)
    return [story_item(s, clean) for s in stories[: clean.limit]]


# --- Parsing -------------------------------------------------------------------


@dataclass(frozen=True)
class Related:
    headline: str
    outlet: str
    url: str


@dataclass(frozen=True)
class Story:
    guid: str
    headline: str
    url: str
    outlet: str
    outlet_url: str | None
    published: datetime | None
    related: tuple[Related, ...]


def parse_news(document: bytes) -> list[Story] | TypedFailure:
    """A Google News RSS document as stories, or a `parse_error`."""
    if b"<!ENTITY" in document:
        return TypedFailure("parse_error", "feed declares entities")
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above
    except ET.ParseError:
        return TypedFailure("parse_error", "google news feed is not well-formed XML")
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        return TypedFailure("parse_error", "google news feed is not RSS")
    stories = []
    for node in channel.findall("item"):
        story = _story(node)
        if story is not None:
            stories.append(story)
    return stories


def _story(node: ET.Element) -> Story | None:
    guid = _text(node.find("guid"))
    url = _text(node.find("link"))
    title = _text(node.find("title"))
    if not guid or not title or not url.startswith(f"{SITE}/"):
        return None
    source = node.find("source")
    outlet = outlet_name(_text(source))
    outlet_url = source.get("url") if source is not None else None
    if outlet_url is not None and urlsplit(outlet_url).scheme not in ("http", "https"):
        outlet_url = None
    headline = title
    suffix = f" - {outlet}"
    if outlet and headline.endswith(suffix) and len(headline) > len(suffix):
        headline = headline[: -len(suffix)].strip()
    related = tuple(
        r
        for r in related_coverage(_text(node.find("description")))
        # The cluster lists the story itself first.
        if not (r.headline == headline and r.outlet == outlet)
    )
    return Story(
        guid=guid,
        headline=headline,
        url=url,
        outlet=outlet,
        outlet_url=outlet_url,
        published=_rfc822(_text(node.find("pubDate"))),
        related=related,
    )


class _Coverage(HTMLParser):
    """`<li><a href>headline</a> <font>outlet</font></li>` entries, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[Related] = []
        self._href = ""
        self._parts: dict[str, list[str]] = {}
        self._field: str | None = None
        self._in_li = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "li":
            self._in_li, self._href, self._parts = True, "", {"a": [], "font": []}
        elif self._in_li and tag in ("a", "font"):
            self._field = tag
            if tag == "a":
                self._href = dict(attrs).get("href") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "font"):
            self._field = None
        elif tag == "li" and self._in_li:
            self._in_li = False
            headline = " ".join("".join(self._parts["a"]).split())
            outlet = outlet_name(" ".join("".join(self._parts["font"]).split()))
            if headline and self._href.startswith(f"{SITE}/"):
                self.entries.append(Related(headline=headline, outlet=outlet, url=self._href))

    def handle_data(self, data: str) -> None:
        if self._in_li and self._field is not None:
            self._parts[self._field].append(data)


def related_coverage(description: str) -> list[Related]:
    """The cluster a description lists; empty for a single story."""
    parser = _Coverage()
    parser.feed(description)
    parser.close()
    return parser.entries


# --- The item ------------------------------------------------------------------


def story_item(story: Story, config: Config) -> Item:
    """A story as a headline `article@1` (see the module docstring)."""
    others = list(
        dict.fromkeys(r.outlet for r in story.related if r.outlet and r.outlet != story.outlet)
    )
    summary = f"From {story.outlet}." if story.outlet else "From Google News."
    if others:
        summary += f" Also covered by {_and(others)}."
    body: list[dict[str, object]] = [{"kind": "paragraph", "text": summary}]
    if story.related:
        body.append(
            {
                "kind": "list",
                "ordered": False,
                "items": [
                    f"{r.headline} — {r.outlet}" if r.outlet else r.headline for r in story.related
                ],
            }
        )
    payload: dict[str, object] = {
        "title": story.headline,
        "url": story.url,
        "summary": summary[:_SUMMARY_MAX],
        "body": body,
        "open_at": "source",
        "news": {
            "outlet": story.outlet or None,
            "outlet_url": story.outlet_url,
            "related": [
                {"headline": r.headline, "outlet": r.outlet or None, "url": r.url}
                for r in story.related
            ],
            "feed": config.feed,
            "edition": config.edition,
        },
    }
    # What the page reads (ADR-0134 §1.2, §1.4): the section the feed names, and the newsrooms
    # that ran the story. A search or an opaque topic id names no section, so it states no topic.
    match = _FEED.match(config.feed)
    if match and match["topic"]:
        payload["topics"] = [match["topic"].lower()]
    elif match and match["search"]:
        # A followed search is a topic the reader named: it states that word (ADR-0139).
        payload["topics"] = [match["search"]]
    outlets = list(dict.fromkeys([story.outlet, *others] if story.outlet else others))
    if outlets:
        payload["coverage"] = {"outlets": outlets}
    if story.published is not None:
        payload["published_at"] = story.published.isoformat()
    return Item(
        type="article",
        schema_version=1,
        external_id=f"gnews:{story.guid}"[:1024],
        title=story.headline,
        url=story.url,
        published_at=story.published,
        payload=payload,
    )


def outlet_name(raw: str) -> str:
    """An outlet's name; a few outlets give their address instead
    (`https://unpublished.ca/`), which prints as its site, `unpublished.ca`."""
    if raw.startswith(("http://", "https://")):
        host = urlsplit(raw).hostname or ""
        return host.removeprefix("www.")
    return raw


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _text(node: ET.Element | None) -> str:
    return (node.text or "").strip() if node is not None else ""


def _rfc822(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        parsed = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
