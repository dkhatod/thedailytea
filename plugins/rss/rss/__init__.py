"""RSS / Atom feed plugin — first-party, operator-trusted (docs/plugins.md).

Reads one feed URL (`config["url"]`) through `ctx.http` and returns one
`article@1` item per entry. Substack publications are served by this plugin:
their feed is plain RSS 2.0 at `https://<publication>/feed`.

Two optional config keys customize extraction per source (docs/adr/0013),
both defaulting to today's behavior: `full_text` (default `true`) — pull the
full article body, or a summary only; `include_images` (default `true`) —
keep images found in the body and as the lead image.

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
from html.parser import HTMLParser

from app.plugins.sdk import FetchResult, Item, TypedFailure

ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"

# Summaries are for the item card, not for reading. Keep them short.
_SUMMARY_MAX = 500
_ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"
_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")
    full_text = config.get("full_text", True)
    include_images = config.get("include_images", True)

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

    return parse_feed(
        response.content, full_text=bool(full_text), include_images=bool(include_images)
    )


def parse_feed(
    document: bytes, *, full_text: bool = True, include_images: bool = True
) -> FetchResult:
    """Parse RSS 2.0, RSS 1.0 or Atom bytes into items, or a `parse_error`."""
    if b"<!ENTITY" in document:
        return TypedFailure("parse_error", "feed declares entities")
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above; see docstring
    except ET.ParseError:
        return TypedFailure("parse_error", "not well-formed XML")

    if root.tag == f"{ATOM}feed":
        entries = [
            _atom_entry(e, full_text=full_text, include_images=include_images)
            for e in root.findall(f"{ATOM}entry")
        ]
    elif root.tag == "rss" or root.tag.endswith("RDF"):
        channel = root.find("channel")
        nodes = channel.findall("item") if channel is not None else []
        if not nodes:  # RSS 1.0 puts items beside the channel
            nodes = [n for n in root if n.tag.endswith("item")]
        entries = [_rss_item(n, full_text=full_text, include_images=include_images) for n in nodes]
    else:
        return TypedFailure("parse_error", "not an RSS or Atom document")

    return [entry for entry in entries if entry is not None]


def _text(node: ET.Element | None) -> str:
    return (node.text or "").strip() if node is not None else ""


def _summary(raw: str) -> str:
    plain = _SPACE_RE.sub(" ", _TAG_RE.sub(" ", raw)).strip()
    return plain[:_SUMMARY_MAX]


# --- Body conversion (ADR-0010) ---------------------------------------------
#
# `html.parser` is lenient: real feed bodies are not well-formed XML (a live
# Substack post fails ElementTree on a bare `&`). The block set is closed:
# paragraph, heading, image, list, quote, code. Inline formatting flattens to
# text; link URLs are dropped (MVP). Images keep their position in the body.

_HEADING_TAGS = {f"h{i}": i for i in range(1, 7)}


class _BlockBuilder(HTMLParser):
    """Walks feed-body HTML and emits structured blocks in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, object]] = []
        self._text: list[str] = []
        self._heading: int | None = None
        self._quote = False
        self._code = False
        self._list: dict[str, object] | None = None
        self._list_depth = 0
        self._in_item = False
        self._skip = 0

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._text.append(data)

    def _flush(self) -> None:
        raw = "".join(self._text)
        self._text = []
        heading = self._heading
        self._heading = None
        if self._code:
            self._code = False
            if raw.strip():
                self.blocks.append({"kind": "code", "text": raw.strip()})
            return
        text = " ".join(raw.split())
        if not text:
            return
        if self._list is not None and self._in_item:
            items = self._list["items"]
            if isinstance(items, list):
                items.append(text)
            return
        if self._quote:
            self.blocks.append({"kind": "quote", "text": text})
            return
        if heading is not None:
            self.blocks.append({"kind": "heading", "level": heading, "text": text})
            return
        self.blocks.append({"kind": "paragraph", "text": text})

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "img":
            self._flush()
            values = dict(attrs)
            url = values.get("src")
            if url:
                block: dict[str, object] = {"kind": "image", "url": url}
                if values.get("alt"):
                    block["alt"] = values["alt"]
                self.blocks.append(block)
            return
        if tag in ("ul", "ol"):
            self._flush()
            if self._list is None:  # nested lists flatten into the outer one
                self._list = {"kind": "list", "ordered": tag == "ol", "items": []}
            self._list_depth += 1
            return
        if tag == "li":
            self._flush()
            if self._list is not None:
                self._in_item = True
            return
        if tag in _HEADING_TAGS:
            self._flush()
            self._heading = _HEADING_TAGS[tag]
            return
        if tag == "blockquote":
            self._flush()
            self._quote = True
            return
        if tag in ("pre", "code"):
            self._flush()
            self._code = True
            return
        if tag in ("p", "br"):
            self._flush()
        # div, section, article, a, span, figure, ... are transparent.

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in ("ul", "ol"):
            self._flush()
            self._list_depth -= 1
            if self._list_depth == 0 and self._list is not None and self._list["items"]:
                self.blocks.append(self._list)
            if self._list_depth == 0:
                self._list = None
                self._in_item = False
        elif tag == "blockquote":
            self._flush()
            self._quote = False
        elif tag in _HEADING_TAGS or tag in ("pre", "code"):
            # headings, code and pre all close with a flush
            self._flush()
        elif tag == "p":
            self._flush()


def html_to_blocks(html: str) -> list[dict[str, object]]:
    """Feed-body HTML to ordered structured blocks (ADR-0010); [] when empty."""
    builder = _BlockBuilder()
    builder.feed(html)
    builder.close()
    builder._flush()
    return builder.blocks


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
    body: list[dict[str, object]],
) -> Item | None:
    if not external_id:
        return None
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "summary": summary,
    }
    # Omitted, not `[]`, when there is no body: the edition API passes this
    # through as `payload.get("body")` (None when absent), and the reader's
    # existing fallback (`item.body ?? summary-as-one-paragraph`) only
    # triggers on that None — an explicit `[]` would render nothing instead.
    if body:
        payload["body"] = body
    for block in body:
        if block.get("kind") == "image":
            image: dict[str, object] = {"url": block["url"]}
            if block.get("alt"):
                image["alt"] = block["alt"]
            payload["image"] = image
            break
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


def _rss_item(
    node: ET.Element, *, full_text: bool = True, include_images: bool = True
) -> Item | None:
    body = html_to_blocks(_text(node.find(f"{CONTENT}encoded"))) if full_text else []
    if full_text and not body:  # full content requested, found none: not an item (ADR-0010 §2)
        return None
    if not include_images:
        body = [b for b in body if b.get("kind") != "image"]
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
        body=body,
    )


def _atom_content(node: ET.Element) -> str:
    content = node.find(f"{ATOM}content")
    if content is None:
        return ""
    if content.get("type", "html") == "xhtml":
        return "".join(content.itertext())
    return _text(content)


def _atom_entry(
    node: ET.Element, *, full_text: bool = True, include_images: bool = True
) -> Item | None:
    url = ""
    for link in node.findall(f"{ATOM}link"):
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            url = link.get("href", "").strip()
            break
    published = _iso8601(_text(node.find(f"{ATOM}published"))) or _iso8601(
        _text(node.find(f"{ATOM}updated"))
    )
    body = html_to_blocks(_atom_content(node)) if full_text else []
    if full_text and not body:  # full content requested, found none: not an item (ADR-0010 §2)
        return None
    if not include_images:
        body = [b for b in body if b.get("kind") != "image"]
    summary = _text(node.find(f"{ATOM}summary"))
    return _item(
        external_id=_text(node.find(f"{ATOM}id")) or url,
        title=_text(node.find(f"{ATOM}title")),
        url=url,
        published_at=published,
        summary=_summary(summary),
        author=_text(node.find(f"{ATOM}author/{ATOM}name")),
        body=body,
    )
