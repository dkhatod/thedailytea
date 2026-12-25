"""Shared helpers for non-mutating source preview and provider-name lookup."""

from __future__ import annotations

import datetime as dt
import logging
import re
from collections import OrderedDict
from collections.abc import Mapping
from html.parser import HTMLParser
from typing import Any, cast
from urllib.parse import urljoin, urlsplit

from app.core.sources.identity import identity_keys
from app.core.sources.settings import InvalidConfigError, validate_create
from app.fetch.render import RenderError
from app.fetch.scrape import ScrapeError
from app.plugins.sdk import (
    PreviewKind,
    RenderedPage,
    ScrapedPage,
    ScrapeRecipe,
    TypedFailure,
)
from app.schemas.source_preview import (
    PreviewItemOut,
    PreviewReason,
    PreviewState,
    SearchMatchOut,
    SourceCapabilityOut,
    SourcePreviewOut,
    SourcePreviewRequest,
)

logger = logging.getLogger("app.source_preview")

PREVIEW_TIMEOUT_S = 10.0
PREVIEW_PER_HOUR = 120
CACHE_TTL_S = 60.0
CACHE_ENTRIES = 256
_TEXT_MAX = 240
_URL_MAX = 2048
_FEED_ACCEPT = (
    "application/rss+xml, application/atom+xml, application/feed+json;q=0.9, "
    "application/xml;q=0.8, text/html;q=0.7, */*;q=0.1"
)
_FEED_LINK_TYPES = frozenset({"application/rss+xml", "application/atom+xml"})
_URL_RE = re.compile(r"^(?:https?:)?//", re.IGNORECASE)
_HOST_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}(?:[/?#]|$)", re.IGNORECASE)
_TAG = re.compile(r"<[^>]*>")


class PreviewCache:
    """Bounded per-process TTL cache for credential-free preview answers."""

    def __init__(self, *, max_entries: int = CACHE_ENTRIES, ttl_s: float = CACHE_TTL_S) -> None:
        self._max_entries = max_entries
        self._ttl_s = ttl_s
        self._rows: OrderedDict[tuple[str, ...], tuple[float, SourcePreviewOut]] = OrderedDict()

    def get(self, key: tuple[str, ...], *, now: float) -> SourcePreviewOut | None:
        entry = self._rows.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at <= now:
            self._rows.pop(key, None)
            return None
        self._rows.move_to_end(key)
        return value.model_copy(deep=True)

    def put(self, key: tuple[str, ...], value: SourcePreviewOut, *, now: float) -> None:
        self._rows[key] = (now + self._ttl_s, value.model_copy(deep=True))
        self._rows.move_to_end(key)
        while len(self._rows) > self._max_entries:
            self._rows.popitem(last=False)

    def clear(self) -> None:
        self._rows.clear()


def _reason(code: str, **params: object) -> PreviewReason:
    return PreviewReason(kind="source_preview", code=code, params=params)


_TAG = re.compile(r"<[^>]*>")


def _text(value: object, limit: int = _TEXT_MAX) -> str | None:
    if not isinstance(value, str):
        return None
    plain = _TAG.sub(" ", value)
    clean = " ".join("".join(ch if ch.isprintable() else " " for ch in plain).split()).strip()
    if not clean:
        return None
    return clean[:limit]


def _https(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    clean = value.strip()
    if not clean or len(clean) > _URL_MAX or "\x00" in clean:
        return None
    try:
        parts = urlsplit(clean)
    except ValueError:
        return None
    return clean if parts.scheme in ("http", "https") and parts.hostname else None


def _looks_like_url(value: str) -> bool:
    return bool(_URL_RE.match(value) or _HOST_RE.match(value))


def _looks_like_feed(document: bytes, content_type: str) -> bool:
    if any(token in content_type for token in ("rss", "atom", "xml")):
        return True
    return document.lstrip()[:200].lower().startswith((b"<rss", b"<?xml", b"<feed"))


def _state_for_failure(failure: TypedFailure) -> PreviewState:
    kind = failure.kind
    if kind in {
        "timeout",
        "unreachable",
        "refused",
        "not_found",
        "parse_error",
        "auth_required",
        "rate_limited",
        "plugin_crash",
        "schema_violation",
    }:
        return cast(PreviewState, kind)
    return "unreachable"


def _state_for_status(status: int) -> PreviewState | None:
    if 200 <= status < 300:
        return None
    if status == 401:
        return "auth_required"
    if status == 403:
        return "forbidden"
    if status == 404:
        return "not_found"
    if status == 429:
        return "rate_limited"
    if status >= 500:
        return "unreachable"
    return "refused"


async def _no_render(_: str) -> RenderedPage:
    raise RenderError("unreachable", "render capability unavailable for preview")


async def _no_scrape(_: ScrapeRecipe) -> ScrapedPage:
    raise ScrapeError("unreachable", "scrape capability unavailable for preview")


class _PageMeta(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.feeds: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = {key.lower(): (value or "") for key, value in attrs}
        if tag.lower() == "title":
            self._in_title = True
        elif tag.lower() == "link":
            rel = attrs_map.get("rel", "").lower().split()
            content_type = attrs_map.get("type", "").lower().split(";")[0].strip()
            href = attrs_map.get("href", "").strip()
            if "alternate" in rel and content_type in _FEED_LINK_TYPES and href:
                self.feeds.append(href)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)

    def title(self) -> str | None:
        return _text(" ".join(self.title_parts), 160)

    def feed_urls(self, base: str) -> list[str]:
        found: list[str] = []
        for raw in self.feeds:
            absolute = _https(urljoin(base, raw))
            if absolute and absolute not in found:
                found.append(absolute)
        return found


def _scrape_preview_item(fields: Mapping[str, Any], page_url: str) -> PreviewItemOut | None:
    title = _text(fields.get("title"))
    if title is None:
        return None
    raw_link = fields.get("url")
    link = _https(urljoin(page_url, raw_link)) if isinstance(raw_link, str) and raw_link else None
    summary = _text(fields.get("summary") or fields.get("body"), 320)
    image = fields.get("image")
    image_url = _https(urljoin(page_url, image)) if isinstance(image, str) and image else None
    published = fields.get("published_at")
    published_at = None
    if isinstance(published, str):
        try:
            published_at = dt.datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            published_at = None
    return PreviewItemOut(
        title=title,
        url=link,
        summary=summary,
        published_at=published_at,
        image_url=image_url,
    )


def _web_recipe_draft(
    html: str, url: str, limit: int
) -> tuple[dict[str, Any], list[PreviewItemOut], int] | None:
    try:
        from app.fetch.scrape import read_document, resolve_document
        from app.plugins.recipe import recipe_from_config
        from app.services.recipe_outline import field_picks, item_candidates
    except Exception:
        return None
    try:
        document = read_document(html, url=url)
        candidates = item_candidates(document)
    except Exception:
        return None
    for candidate in candidates[:3]:
        try:
            picks = field_picks(document, candidate.selector)
        except Exception as exc:
            logger.debug("recipe preview field picks failed: %s", type(exc).__name__)
            continue
        if not picks.get("title") or not picks.get("url"):
            continue
        fields: dict[str, dict[str, Any]] = {}
        for key in ("title", "url", "summary", "body", "image", "published_at", "author"):
            found = picks.get(key)
            if not found:
                continue
            pick = found[0]
            entry: dict[str, Any] = {"selector": pick.selector}
            if pick.attr:
                entry["attr"] = pick.attr
            if pick.html:
                entry["html"] = True
            fields[key] = entry
        config: dict[str, Any] = {
            "url": url,
            "mode": "http",
            "items": candidate.selector,
            "fields": fields,
        }
        recipe = recipe_from_config(config)
        if isinstance(recipe, TypedFailure):
            continue
        try:
            resolved = resolve_document(document, url=url, status=200, recipe=recipe)
        except Exception as exc:
            logger.debug("recipe preview resolve failed: %s", type(exc).__name__)
            continue
        items: list[PreviewItemOut] = []
        total = 0
        for scraped in resolved.items:
            mapped = _scrape_preview_item(dict(scraped.fields), url)
            if mapped is None:
                continue
            total += 1
            if len(items) < limit:
                items.append(mapped)
        return config, items, total
    return None


def _feed_title(document: bytes) -> str | None:
    if b"<!ENTITY" in document:
        return None
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(document)  # noqa: S314 - entity declarations refused above
    except ET.ParseError:
        return None
    if root.tag == "rss":
        node = root.find("channel/title")
        return _text(node.text if node is not None else None, 160)
    if root.tag.endswith("}feed"):
        node = root.find("{http://www.w3.org/2005/Atom}title")
        return _text(node.text if node is not None else None, 160)
    return None


def _preview_item(item: Mapping[str, Any]) -> PreviewItemOut | None:
    title = _text(item.get("title"))
    if title is None:
        return None
    payload = item.get("payload")
    data: Mapping[str, Any] = payload if isinstance(payload, Mapping) else {}
    summary = _text(data.get("summary"), 320)
    if summary is None:
        body = data.get("body")
        if isinstance(body, list):
            for block in body:
                if isinstance(block, Mapping) and isinstance(block.get("text"), str):
                    summary = _text(block["text"], 320)
                    if summary:
                        break
    image_url = None
    image = data.get("image")
    if isinstance(image, Mapping):
        image_url = _https(image.get("url"))
    elif isinstance(image, str):
        image_url = _https(image)
    published = item.get("published_at")
    if isinstance(published, str):
        try:
            published = dt.datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            published = None
    if not isinstance(published, dt.datetime):
        published = None
    return PreviewItemOut(
        title=title,
        url=_https(item.get("url")),
        summary=summary,
        published_at=published,
        image_url=image_url,
    )


def _no_log(*_: object, **__: object) -> None:
    return None


def _preview_items(items: list[Any], limit: int) -> tuple[list[PreviewItemOut], int]:
    previews: list[PreviewItemOut] = []
    total = 0
    for raw in items:
        if not isinstance(raw, Mapping):
            continue
        converted = _preview_item(raw)
        if converted is None:
            continue
        total += 1
        if len(previews) < limit:
            previews.append(converted)
    return previews, total


def _response(
    *,
    kind: PreviewKind,
    state: PreviewState,
    request: SourcePreviewRequest,
    reason: PreviewReason,
    plugin_id: str | None = None,
    display_name: str | None = None,
    capability: SourceCapabilityOut | None = None,
    detected_provider: str | None = None,
    canonical_url: str | None = None,
    feed_urls: list[str] | None = None,
    source_name: str | None = None,
    config: dict[str, Any] | None = None,
    title: str | None = None,
    items: list[PreviewItemOut] | None = None,
    item_count: int = 0,
    available: bool = False,
    matches: list[SearchMatchOut] | None = None,
) -> SourcePreviewOut:
    return SourcePreviewOut(
        kind=kind,
        state=state,
        input=request.input,
        plugin_id=plugin_id,
        display_name=display_name,
        capability=capability,
        detected_provider=detected_provider,
        canonical_url=canonical_url,
        feed_urls=list(feed_urls or []),
        source_name=source_name,
        config=config,
        title=title,
        items=list(items or []),
        item_count=item_count,
        available=available,
        matches=list(matches or []),
        reason=reason,
    )


def _setup_params(capability: SourceCapabilityOut | None) -> dict[str, object]:
    if capability is None or capability.setup_input is None:
        return {}
    return {"setup_input": capability.setup_input}


def _full_config(schema: dict[str, Any], patch: Mapping[str, Any]) -> dict[str, Any] | None:
    keys = set(identity_keys(schema))
    if not keys or set(patch) != keys:
        return None
    clean: dict[str, Any] = {}
    for key, value in patch.items():
        if not isinstance(value, str) or not value or len(value) > 512 or "\x00" in value:
            return None
        clean[key] = value
    try:
        return validate_create(schema, clean)
    except InvalidConfigError:
        return None


def _echoes_credentials(values: list[object], credentials: Mapping[str, str]) -> bool:
    secrets = [value for value in credentials.values() if value]
    if not secrets:
        return False
    for value in values:
        if not isinstance(value, str):
            continue
        if any(secret in value for secret in secrets):
            return True
    return False


def _search_match(
    raw: object,
    *,
    plugin_id: str,
    schema: dict[str, Any],
    credentials: Mapping[str, str],
) -> SearchMatchOut | None:
    if not isinstance(raw, Mapping):
        return None
    identity = _text(raw.get("id"), 200)
    display = _text(raw.get("display_name"), 100)
    source = _text(raw.get("source_name"), 100)
    patch = raw.get("config")
    if identity is None or display is None or source is None or not isinstance(patch, Mapping):
        return None
    full = _full_config(schema, patch)
    if full is None:
        return None
    clean_config = {key: full[key] for key in identity_keys(schema)}
    avatar = _https(raw.get("avatar_url"))
    url = _https(raw.get("url"))
    if _echoes_credentials(
        [identity, display, source, avatar, url, *clean_config.values()], credentials
    ):
        return None
    return SearchMatchOut(
        id=identity,
        plugin_id=plugin_id,
        display_name=display,
        source_name=source,
        config=clean_config,
        avatar_url=avatar,
        url=url,
    )
