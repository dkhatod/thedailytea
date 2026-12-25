"""Non-mutating feed discovery and preview, policy-aware.

Safe mode reads the page's declared feed links and robots-declared sitemaps
through the guarded client (robots obeyed). Stealth mode, only after the
account opts in, also probes common feed paths and can render a JS-heavy page
through the optional stealth backend. Nothing is stored or added as a source;
empty or invalid candidates are excluded.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.fetch import STEALTH, build_client
from app.fetch.render import RenderService
from app.plugins.feedparse import parse_feed
from app.plugins.sdk import TypedFailure
from app.services.fetch_policy import resolve_effective_policy

MAX_PROBES = 10
MAX_SAMPLES = 5
ROBOTS_DISALLOWED_HEADER = "X-Tea-Fetch-Policy"

COMMON_FEED_PATHS = (
    "/feed",
    "/feed.xml",
    "/rss",
    "/rss.xml",
    "/atom.xml",
    "/index.xml",
    "/feed.json",
    "/feeds/posts/default?alt=rss",
    "/sitemap.xml",
    "/sitemap_index.xml",
)
FEED_TYPES = {
    "application/rss+xml",
    "application/atom+xml",
    "application/feed+json",
    "application/json",
    "application/xml",
    "text/xml",
}


class InvalidDiscoveryUrlError(AppError):
    code = "invalid_discovery_url"
    http_status = 422


@dataclass
class _Candidate:
    url: str
    kind: str
    confidence: float
    discovered_by: str
    item_count: int
    sample_items: list[dict[str, Any]]
    reason: dict[str, object] = field(default_factory=dict)

    def out(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "kind": self.kind,
            "confidence": self.confidence,
            "discovered_by": self.discovered_by,
            "item_count": self.item_count,
            "sample_items": self.sample_items,
            "reason": self.reason,
        }


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.feeds: list[str] = []
        self.sitemaps: list[str] = []
        self.anchors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k.lower(): (v or "") for k, v in attrs}
        if tag == "link":
            rel = values.get("rel", "").lower()
            kind = values.get("type", "").lower()
            href = values.get("href", "")
            if not href:
                return
            if "sitemap" in rel:
                self.sitemaps.append(href)
            elif "alternate" in rel and (kind in FEED_TYPES or "rss" in kind or "atom" in kind):
                self.feeds.append(href)
        elif tag == "a":
            href = values.get("href", "")
            if href:
                self.anchors.append(href)


def _normalize_url(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise InvalidDiscoveryUrlError("url is required")
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidDiscoveryUrlError("url must be http(s)")
    if parts.username or parts.password:
        raise InvalidDiscoveryUrlError("credentials in URLs are not accepted")
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def _is_robots_refusal(response: httpx.Response) -> bool:
    return response.headers.get(ROBOTS_DISALLOWED_HEADER) == "robots-disallowed"


def _iso(value: object) -> str | None:
    if isinstance(value, dt.datetime):
        return value.isoformat()
    if isinstance(value, str) and value:
        return value
    return None


def _feed_kind(body: bytes) -> str:
    head = body[:400].lstrip().lower()
    if head.startswith(b"{") or b'"items"' in head[:80]:
        return "json_feed"
    if b"<feed" in head:
        return "atom"
    return "rss"


def _feed_candidate(body: bytes) -> dict[str, Any] | None:
    """A non-empty RSS/Atom/JSON feed summary, or None."""
    stripped = body.lstrip()
    if stripped.startswith(b"{"):
        try:
            parsed = json.loads(body)
        except (ValueError, TypeError):
            return None
        if not isinstance(parsed, dict) or not isinstance(parsed.get("items"), list):
            return None
        items = []
        for item in parsed["items"][:MAX_SAMPLES]:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or item.get("external_url") or "").strip()
            if url:
                items.append(
                    {
                        "title": title,
                        "url": url,
                        "published_at": _iso(item.get("date_published")),
                    }
                )
        if not parsed["items"] or not items:
            return None
        return {"kind": "json_feed", "item_count": len(parsed["items"]), "sample_items": items}
    parsed = parse_feed(body, full_text=False, include_images=False, stories=True)
    if isinstance(parsed, TypedFailure) or not parsed:
        return None
    samples = [
        {
            "title": str(item.get("title") or ""),
            "url": str(item.get("url") or ""),
            "published_at": _iso(item.get("published_at")),
        }
        for item in parsed[:MAX_SAMPLES]
    ]
    return {"kind": _feed_kind(body), "item_count": len(parsed), "sample_items": samples}


def _sitemap_candidate(body: bytes) -> dict[str, Any] | None:
    if b"<urlset" not in body and b"<sitemapindex" not in body:
        return None
    try:
        root = ET.fromstring(body)  # noqa: S314 - only loc tags are read; no entity expansion
    except ET.ParseError:
        return None
    locs: list[str] = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "loc" and node.text and node.text.strip():
            locs.append(node.text.strip())
    if not locs:
        return None
    samples = [{"title": loc, "url": loc, "published_at": None} for loc in locs[:MAX_SAMPLES]]
    return {"kind": "sitemap", "item_count": len(locs), "sample_items": samples}


def _robots_sitemaps(text: str) -> list[str]:
    found: list[str] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        field, _, value = line.partition(":")
        if field.strip().lower() == "sitemap" and value.strip():
            found.append(value.strip())
    return found


async def _body_for(
    http: httpx.AsyncClient,
    url: str,
    *,
    render: Any | None,
) -> tuple[str, bytes, int] | None:
    try:
        response = await http.get(url, follow_redirects=True)
    except httpx.HTTPError:
        response = None
    if response is not None and response.status_code < 400:
        return str(response.url), response.content, response.status_code
    if render is not None:
        try:
            page = await render(url)
        except Exception:
            return None
        return page.final_url, page.html.encode("utf-8", errors="replace"), page.status
    if response is not None and _is_robots_refusal(response):
        return str(response.url), b"", 403
    if response is not None:
        return str(response.url), b"", response.status_code
    return None


async def discover_feeds(
    http: httpx.AsyncClient,
    *,
    url: str,
    mode: str,
    render: Any | None = None,
) -> dict[str, Any]:
    """Discover and preview feed candidates without writing anything."""
    target = _normalize_url(url)
    if mode not in ("safe", STEALTH):
        from app.fetch.policy import SAFE

        mode = SAFE
    stealth = mode == STEALTH
    max_probes = MAX_PROBES if stealth else 6
    queue: list[tuple[str, str, float]] = []
    seen: set[str] = set()
    candidates: list[dict[str, Any]] = []
    origin = _origin(target)

    root = await _body_for(http, target, render=render)
    if root is None:
        return {
            "url": target,
            "final_url": target,
            "policy": {"mode": mode},
            "candidates": [],
            "probed": 0,
        }
    final_url, content, _status = root
    if not content and _status == 403:
        return {
            "url": target,
            "final_url": final_url,
            "policy": {"mode": mode},
            "candidates": [],
            "probed": 0,
            "robots_refused": True,
        }
    root_feed = _feed_candidate(content)
    if root_feed is not None:
        candidates.append(
            _Candidate(
                url=final_url,
                kind=str(root_feed["kind"]),
                confidence=1.0,
                discovered_by="root_document",
                item_count=int(root_feed["item_count"]),
                sample_items=root_feed["sample_items"],
                reason={
                    "kind": "discovery",
                    "code": "root_is_feed",
                    "params": {"format": str(root_feed["kind"])},
                },
            ).out()
        )

    links = _Links()
    with contextlib.suppress(Exception):
        links.feed(content.decode("utf-8", errors="replace"))
    for href in links.feeds:
        resolved = urljoin(final_url, href)
        if urlsplit(resolved).scheme in ("http", "https"):
            queue.append((resolved, "declared_feed_link", 0.95))
    for href in links.sitemaps:
        resolved = urljoin(final_url, href)
        if urlsplit(resolved).scheme in ("http", "https"):
            queue.append((resolved, "page_sitemap_link", 0.6))
    for anchor in links.anchors:
        resolved = urljoin(final_url, anchor)
        low = resolved.lower()
        if any(token in low for token in ("/feed", "/rss", ".rss", "/atom.xml", "/feed.xml")):
            queue.append((resolved, "page_link", 0.55))

    if not stealth:
        try:
            robots = await http.get(f"{origin}/robots.txt", follow_redirects=True)
            if robots.status_code == 200:
                for loc in _robots_sitemaps(robots.text):
                    queue.append((loc, "robots_sitemap", 0.6))
        except httpx.HTTPError:
            pass
    else:
        for path in COMMON_FEED_PATHS:
            queue.append((urljoin(origin + "/", path.lstrip("/")), "common_path", 0.65))

    for probe_url, source, confidence in queue:
        clean = urlunsplit(urlsplit(probe_url)._replace(fragment=""))
        if clean in seen or clean == final_url:
            continue
        seen.add(clean)
        if len(seen) > max_probes:
            break
        fetched = await _body_for(http, clean, render=None)
        if fetched is None:
            continue
        probe_final, body, status = fetched
        if status >= 400 or not body:
            continue
        summary = _feed_candidate(body) or _sitemap_candidate(body)
        if summary is None:
            continue
        candidates.append(
            _Candidate(
                url=probe_final,
                kind=str(summary["kind"]),
                confidence=confidence,
                discovered_by=source,
                item_count=int(summary["item_count"]),
                sample_items=summary["sample_items"],
                reason={
                    "kind": "discovery",
                    "code": source,
                    "params": {"format": str(summary["kind"])},
                },
            ).out()
        )

    unique: dict[str, dict[str, Any]] = {}
    for candidate in sorted(candidates, key=lambda c: (-float(c["confidence"]), str(c["url"]))):
        unique.setdefault(str(candidate["url"]), candidate)
    return {
        "url": target,
        "final_url": final_url,
        "policy": {"mode": mode},
        "candidates": list(unique.values()),
        "probed": len(seen),
    }


async def discover_feeds_for_user(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    url: str,
) -> dict[str, Any]:
    policy = await resolve_effective_policy(session, user_id=user_id)
    renderer = None
    if policy.mode == STEALTH:
        service = RenderService(timeout_ms=30_000)
        if service.available:
            renderer = service.render
    async with build_client(mode=policy.mode) as http:
        result = await discover_feeds(http, url=url, mode=policy.mode, render=renderer)
    result["policy"] = {"mode": policy.mode, "reason": policy.reason}
    return result
