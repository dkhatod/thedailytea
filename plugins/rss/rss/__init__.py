"""RSS / Atom feed plugin — first-party, operator-trusted (docs/plugins.md).

Reads one feed URL (`config["url"]`) through `ctx.http` and returns one
`article@1` item per entry. Substack publications are served by this plugin:
their feed is plain RSS 2.0 at `https://<publication>/feed`.

This module may import `app.plugins.sdk` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary). It does not import httpx
either: network errors raised by `ctx.http` propagate, and the ingest service
maps them to `timeout` / `unreachable`, so the mapping lives in one place for
every plugin.

Parsing uses the standard library's ElementTree. Python's bundled expat
refuses entity-expansion attacks, and ElementTree never fetches external
entities; a document that declares entities is rejected anyway, because a
feed has no reason to.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from app.plugins.sdk import FetchResult, Item, TypedFailure

ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"

# Summaries are for the item card, not for reading. Keep them short.
_SUMMARY_MAX = 500
_ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"
_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")

    response = await ctx.http.get(url, headers={"Accept": _ACCEPT})
    status = response.status_code
    if status in (401, 403):
        return TypedFailure("auth_required", f"http {status}")
    if status == 429:
        return TypedFailure("rate_limited", "http 429")
    if status == 404:
        return TypedFailure("not_found", "http 404")
    if status >= 400:
        return TypedFailure("unreachable", f"http {status}")

    return parse_feed(response.content)


def parse_feed(document: bytes) -> FetchResult:
    """Parse RSS 2.0, RSS 1.0 or Atom bytes into items, or a `parse_error`."""
    if b"<!ENTITY" in document:
        return TypedFailure("parse_error", "feed declares entities")
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above; see docstring
    except ET.ParseError:
        return TypedFailure("parse_error", "not well-formed XML")

    if root.tag == f"{ATOM}feed":
        entries = [_atom_entry(e) for e in root.findall(f"{ATOM}entry")]
    elif root.tag == "rss" or root.tag.endswith("RDF"):
        channel = root.find("channel")
        nodes = channel.findall("item") if channel is not None else []
        if not nodes:  # RSS 1.0 puts items beside the channel
            nodes = [n for n in root if n.tag.endswith("item")]
        entries = [_rss_item(n) for n in nodes]
    else:
        return TypedFailure("parse_error", "not an RSS or Atom document")

    return [entry for entry in entries if entry is not None]


def _text(node: ET.Element | None) -> str:
    return (node.text or "").strip() if node is not None else ""


def _summary(raw: str) -> str:
    plain = _SPACE_RE.sub(" ", _TAG_RE.sub(" ", raw)).strip()
    return plain[:_SUMMARY_MAX]


def _rfc822(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        parsed = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _iso8601(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _item(
    *,
    external_id: str,
    title: str,
    url: str,
    published_at: datetime | None,
    summary: str,
    author: str,
) -> Item | None:
    if not external_id:
        return None
    payload: dict[str, object] = {"title": title, "url": url, "summary": summary}
    if author:
        payload["author"] = author
    if published_at is not None:
        payload["published_at"] = published_at.isoformat()
    return Item(
        type="article",
        schema_version=1,
        external_id=external_id[:1024],
        title=title,
        url=url,
        published_at=published_at,
        payload=payload,
    )


def _rss_item(node: ET.Element) -> Item | None:
    link = _text(node.find("link"))
    guid = _text(node.find("guid"))
    published = _rfc822(_text(node.find("pubDate"))) or _iso8601(_text(node.find(f"{DC}date")))
    return _item(
        external_id=guid or link,
        title=_text(node.find("title")),
        url=link,
        published_at=published,
        summary=_summary(_text(node.find("description"))),
        author=_text(node.find(f"{DC}creator")) or _text(node.find("author")),
    )


def _atom_entry(node: ET.Element) -> Item | None:
    url = ""
    for link in node.findall(f"{ATOM}link"):
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            url = link.get("href", "").strip()
            break
    published = _iso8601(_text(node.find(f"{ATOM}published"))) or _iso8601(
        _text(node.find(f"{ATOM}updated"))
    )
    summary = _text(node.find(f"{ATOM}summary")) or _text(node.find(f"{ATOM}content"))
    return _item(
        external_id=_text(node.find(f"{ATOM}id")) or url,
        title=_text(node.find(f"{ATOM}title")),
        url=url,
        published_at=published,
        summary=_summary(summary),
        author=_text(node.find(f"{ATOM}author/{ATOM}name")),
    )
