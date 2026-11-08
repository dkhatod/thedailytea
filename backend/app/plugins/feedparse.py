"""Feed parsing shared by feed plugins: part of the plugin SDK (docs/plugins.md).

`parse_feed` turns RSS 2.0, RSS 1.0 or Atom bytes into `article@1` items, or a
`parse_error`. Two optional settings customize extraction per source
(docs/adr/0013): `full_text` (pull the full article body, or a summary only)
and `include_images` (keep images in the body and as the lead image).

Moved here from the `rss` plugin unchanged (docs/adr/0043) so the `substack`
plugin can share it: plugins may import the SDK, never each other.

Like every SDK module, this imports the standard library and
`app.plugins.sdk` only (`trafilatura` is loaded lazily, as before).

Parsing uses the standard library's ElementTree. Python's bundled expat
refuses entity-expansion attacks, and ElementTree never fetches external
entities; a document that declares entities is rejected anyway, because a
feed has no reason to.
"""

from __future__ import annotations

import importlib
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser

from app.plugins.sdk import FetchResult, Item, TypedFailure

ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"

# Summaries are for the item card, not for reading. Keep them short.
_SUMMARY_MAX = 500
FEED_ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"
_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


def http_failure(status: int) -> TypedFailure | None:
    """The typed failure for a feed response status; `None` when it is a success.

    The status class says whose problem it is (docs/adr/0061): a wall
    (`auth_required`), a missing address (`not_found`), politeness
    (`rate_limited`), a host that failed (`unreachable`, worth retrying), or a
    host that answered and refused the request (`refused`). A refusal is never
    `unreachable`: the host was reached, and it will answer the same way next
    time, so a screen that says "could not be reached" sends the reader looking
    for a network fault that is not there.
    """
    if status in (401, 403):
        return TypedFailure("auth_required", f"http {status}")
    if status == 429:
        return TypedFailure("rate_limited", "http 429")
    if status == 404:
        return TypedFailure("not_found", "http 404")
    if status >= 500:
        return TypedFailure("unreachable", f"http {status}")
    if status >= 400:
        return TypedFailure("refused", f"http {status}")
    return None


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
    """Feed copy as card text: tags out, entities decoded, whitespace folded."""
    plain = _SPACE_RE.sub(" ", _TAG_RE.sub(" ", unescape(raw))).strip()
    return plain[:_SUMMARY_MAX]


# --- Body conversion (ADR-0010) ---------------------------------------------
#
# `html.parser` is lenient: real feed bodies are not well-formed XML (a live
# Substack post fails ElementTree on a bare `&`). The block set is closed:
# paragraph, heading, image, list, quote, code. Inline formatting flattens to
# text; link URLs are dropped (MVP). Images keep their position in the body.

_HEADING_TAGS = {f"h{i}": i for i in range(1, 7)}

# Extraction must keep at least this share of the plain converter's text.
_KEEP_FRACTION = 0.6

# How much of a block's opening must appear in the extracted article before the
# block counts as part of it. Long enough to be specific, short enough that a
# re-wrapped sentence still matches.
_MATCH_CHARS = 48

# The extractor's own markup, stripped so block text can be matched against it.
_TAG = re.compile(r"<[^>]+>")

# A paragraph set entirely in bold and this short is a section title, not copy.
_SUBHEAD_MAX_CHARS = 90
_SUBHEAD_LEVEL = 3

# Below this many characters, a feed body is an article fragment, not a page
# with navigation and promotions around it.
_MIN_EXTRACT_CHARS = 200

# A label a publisher uses to announce that what follows is paid. The list is
# content-based, not site-specific: it fires on Substack, Ghost, WordPress and
# hand-rolled sites alike. Kept to a short, closed set so a headline like
# "The sponsor of the bill withdrew it" inside prose is not caught: the match
# is anchored, and `_is_ad_marker` also requires a short text.
_AD_MARKER = re.compile(
    r"""(?ix)
    ^\s*(?:
        a\s+message\s+from\s+(?:our\s+)?sponsors?
      | (?:now\s+)?a\s+word\s+from\s+our\s+sponsor
      | before\s+our\s+sponsor
      | this\s+post\s+is\s+supported\s+by
      | affiliate\s+links?
      | promo\s+codes?
      | sponsored(?:\s+(?:content|post|message|by))?
      | advertisement
      | paid\s+(?:post|content|partnership)
      | partner\s+content
      | presented\s+by
      | brought\s+to\s+you\s+by
    )\b
    """
)

# A marker is a label, not prose: a paragraph that merely opens with the word
# "Sponsored" inside a longer sentence is not a marker.
_AD_MARKER_MAX_CHARS = 120

# How many blocks after a marker to drop by default. A typical paid block is
# a banner image, one paragraph of sponsor copy, and a break; four gives one
# block of slack. Trailing promo that has no marker (podcast plugs, "share
# this post" CTAs) reads as prose and is not caught here — that needs content
# classification, not heuristics. A short body skips the extractor, not this
# pass: a short post can still open with a sponsor block.
_AD_SKIP_BUDGET = 4

# An image alt that announces paid content: that image is ad-scored and is
# not a candidate for the item card, whatever the image policy kept.
_AD_IMAGE_ALT = re.compile(r"(?i)\b(?:sponsors?|sponsored|advertis\w*|banner|promo\w*|paid)\b")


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
        # Bold runs tell a subhead from a paragraph: newsletters write section
        # titles as a paragraph that is entirely bold (ADR-0010 block set has
        # headings, so the page can set them apart).
        self._bold = 0
        self._bold_chars = 0

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._text.append(data)
            if self._bold:
                self._bold_chars += len(data)

    def _flush(self) -> None:
        raw = "".join(self._text)
        bold_chars = self._bold_chars
        self._text = []
        self._bold_chars = 0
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
        if self._is_subhead(text, bold_chars):
            self.blocks.append({"kind": "heading", "level": _SUBHEAD_LEVEL, "text": text})
            return
        self.blocks.append({"kind": "paragraph", "text": text})

    @staticmethod
    def _is_subhead(text: str, bold_chars: int) -> bool:
        """Whether a paragraph is really a section title.

        Only the whole paragraph being bold counts — a sentence with a bold
        lead-in stays a paragraph — and a title ends without a full stop.
        """
        letters = sum(1 for char in text if not char.isspace())
        if letters == 0 or bold_chars < letters:
            return False
        if len(text) > _SUBHEAD_MAX_CHARS:
            return False
        return not text.endswith((".", "!", "?", ":", ";", ","))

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
        if tag in ("strong", "b"):
            self._bold += 1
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
        elif tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
        elif tag == "p":
            self._flush()


def html_to_blocks(html: str) -> list[dict[str, object]]:
    """Feed-body HTML to ordered structured blocks (ADR-0010); [] when empty."""
    builder = _BlockBuilder()
    builder.feed(html)
    builder.close()
    builder._flush()
    return builder.blocks


def article_blocks(html: str, url: str | None = None) -> list[dict[str, object]]:
    """The article, not the page around it: ads, nav and subscribe appeals go.

    Feed bodies often carry the whole page: a promo strip before the story, a
    gift-subscription box after it, affiliate links between paragraphs. Readers
    asked for the story. Trafilatura isolates the main content, and the block
    converter still decides the closed block set.

    Extraction is best-effort. A body it cannot read falls back to the plain
    converter, so a feed never loses its text because the extractor changed its
    mind. The dependency is pinned to a major for that reason.

    `url` is passed through to trafilatura so its site-specific ad patterns
    activate: those know a given publication's paid placements by URL, which
    is the only way to catch paid runs that are not labelled with a marker.
    """
    plain = html_to_blocks(html)
    if not html.strip() or _text_length(plain) < _MIN_EXTRACT_CHARS:
        # A short body is an article, not a page: there is no boilerplate to
        # strip, and a precision-first extractor may drop a heading.
        result = plain
    else:
        try:
            trafilatura = importlib.import_module("trafilatura")
        except ImportError:  # pragma: no cover - the dependency is declared
            result = plain
        else:
            try:
                extracted = trafilatura.extract(
                    html,
                    url=url,
                    output_format="html",
                    include_images=True,
                    include_links=False,
                    include_tables=True,
                    include_formatting=False,
                    favor_precision=True,
                )
            except (ValueError, TypeError):  # pragma: no cover - defensive
                extracted = None
            if not extracted or not extracted.strip():
                result = plain
            else:
                # The extraction is a whitelist of *text*, not the article to
                # print: its block output drops pictures (a real Substack body
                # of five images came back with none) and can drop sections.
                # So the plain conversion keeps its own blocks — order, images,
                # lists, quotes — and each block prints only when the extractor
                # found it in the article. Images are undecided here; the image
                # policy below is their gate.
                article_text = _normalise_text(extracted)
                kept_blocks = [
                    block for block in plain if _belongs(block, article_text) is not False
                ]
                # A short feed body can look like boilerplate to a
                # precision-first extractor. Only accept the trim when it keeps
                # most of the text, so cutting ads never costs a story its
                # words.
                kept = _text_length(kept_blocks)
                if kept and kept >= _text_length(plain) * _KEEP_FRACTION:
                    result = kept_blocks
                else:
                    result = plain
    # Marker-anchored paid blocks first, so `_drop_orphan_images` can act on
    # the post-prune list: a banner whose surrounding copy was dropped has no
    # kept prose to sit next to.
    return _drop_orphan_images(_prune_ads(result))


def _normalise_text(html: str) -> str:
    """The extractor's words, lowercased and whitespace-collapsed, for matching."""
    text = _TAG.sub(" ", html)
    text = unescape(text).lower()
    return " ".join(text.split())


def _prefix(text: str, size: int = _MATCH_CHARS) -> str:
    """A comparable opening of a block: enough to identify it, short enough that
    a re-wrapped or re-quoted sentence still matches."""
    return " ".join(text.lower().split())[:size]


def _belongs(block: dict[str, object], article_text: str) -> bool | None:
    """Whether a plain block is part of the article the extractor found.

    `None` means undecided: images are not decided here. Text membership never
    auto-keeps a picture; the image policy (``_drop_orphan_images``) is the
    gate for pictures. A list belongs only when a majority of its items appear
    in the extracted article — one matching item no longer smuggles a promo
    list through. An empty or unreadable block is kept (fail open) so
    uncertainty never costs words.
    """
    kind = block.get("kind")
    if kind == "image":
        return None
    items = block.get("items")
    if kind == "list" and isinstance(items, list):
        candidates = [str(entry) for entry in items if str(entry).strip()]
        if not candidates:
            return True
        matched = sum(1 for candidate in candidates if _prefix(candidate) in article_text)
        return matched * 2 > len(candidates)
    text = block.get("text")
    if isinstance(text, str) and text.strip():
        return _prefix(text) in article_text
    return True


def _text_length(blocks: list[dict[str, object]]) -> int:
    """Characters of body text in a block list, for the extraction guard."""
    total = 0
    for block in blocks:
        text = block.get("text")
        if isinstance(text, str):
            total += len(text)
        items = block.get("items")
        if isinstance(items, list):
            total += sum(len(str(item)) for item in items)
    return total


def _is_ad_marker(block: dict[str, object]) -> bool:
    """Whether a block is a paid-content label a publisher used to announce an ad."""
    if block.get("kind") not in ("heading", "paragraph"):
        return False
    text = block.get("text")
    if not isinstance(text, str):
        return False
    if len(text) > _AD_MARKER_MAX_CHARS:
        return False
    return _AD_MARKER.search(text) is not None


def _prune_ads(blocks: list[dict[str, object]]) -> list[dict[str, object]]:
    """Drop marker-anchored paid blocks.

    A marker announces that what follows is paid. Drop the marker and up to
    `_AD_SKIP_BUDGET` following blocks (banner, sponsor copy, break) — or
    fewer, if a heading interrupts the run, since ad runs do not usually end
    with a heading and one signals the article has resumed.

    Trailing promo that has no marker — the podcast CTA, "share this post"
    appeals — reads as prose and is not caught here. That is not a bug: no
    budget size distinguishes "sponsor copy is verbose today" from "article
    prose has begun" without semantic understanding, and every plausible
    budget either leaks the marker block or eats a paragraph of the story.
    The LLM classification pass is the fix for that tier; this pass only
    handles the labelled case.
    """
    out: list[dict[str, object]] = []
    skipping = 0
    for block in blocks:
        if skipping > 0:
            if block.get("kind") == "heading":
                # Ad runs do not end with a heading: one means prose resumed.
                skipping = 0
                out.append(block)
                continue
            skipping -= 1
            continue
        if _is_ad_marker(block):
            skipping = _AD_SKIP_BUDGET
            continue
        out.append(block)
    return out


def _is_editorial(block: dict[str, object] | None) -> bool:
    """Whether a block is kept copy that supports an adjacent image run."""
    if block is None:
        return False
    kind = block.get("kind")
    text = block.get("text")
    if kind in ("paragraph", "quote", "heading"):
        return isinstance(text, str) and bool(text.strip())
    if kind == "list":
        return bool(block.get("items"))
    return False


def _drop_orphan_images(blocks: list[dict[str, object]]) -> list[dict[str, object]]:
    """A run of images survives only with editorial support next to it.

    Support is the block before or after the run: kept prose (paragraph,
    list, quote or heading). Images inside a run do not support each other —
    two adjacent banners are not an article, so a run whose neighbours are all
    dropped has no claim to stay. A banner whose surrounding paid copy was
    pruned goes with it: an unexplained picture between stories is worse than
    a missing one.
    """
    out: list[dict[str, object]] = []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if block.get("kind") != "image":
            out.append(block)
            index += 1
            continue
        start = index
        while index < len(blocks) and blocks[index].get("kind") == "image":
            index += 1
        before = blocks[start - 1] if start > 0 else None
        after = blocks[index] if index < len(blocks) else None
        if _is_editorial(before) or _is_editorial(after):
            out.extend(blocks[start:index])
    return out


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


def _summary_from_blocks(body: list[dict[str, object]]) -> str:
    """The item card summary from the cleaned body: its first readable block.

    The feed's ``description`` is the publisher's card copy, not the article;
    the cleaned body is what the reader got. Returns "" when the body carries
    no readable text (a code-only post), so the caller falls back to the
    description.
    """
    for block in body:
        kind = block.get("kind")
        text = block.get("text")
        if kind in ("heading", "paragraph", "quote") and isinstance(text, str) and text.strip():
            return _summary(text)
        items = block.get("items")
        if kind == "list" and isinstance(items, list):
            joined = " ".join(str(entry) for entry in items if str(entry).strip())
            if joined:
                return _summary(joined)
    return ""


def _lead_image(blocks: list[dict[str, object]]) -> dict[str, object] | None:
    """The item card image, picked from the cleaned body.

    Not simply the first picture: a sponsor banner that survived cleaning
    (it sits next to the article's first heading) is not a card image.
    Ad-scored images — alt text announcing paid content — are skipped, a
    described editorial picture beats an undescribed one, and the earliest
    picture wins the rest.
    """
    fallback: dict[str, object] | None = None
    for block in blocks:
        if block.get("kind") != "image":
            continue
        alt = block.get("alt")
        alt_text = alt.strip() if isinstance(alt, str) else ""
        if alt_text and _AD_IMAGE_ALT.search(alt_text):
            continue
        if fallback is None:
            fallback = block
        if alt_text:
            return block
    return fallback


def _image_card(body: list[dict[str, object]]) -> dict[str, object] | None:
    """The item card's picture: the body's lead image, `url` and `alt` only."""
    image = _lead_image(body)
    if image is None:
        return None
    card: dict[str, object] = {"url": image["url"]}
    if image.get("alt"):
        card["alt"] = image["alt"]
    return card


def with_body_html(item: Item, html: str, *, include_images: bool = True) -> Item:
    """The same item with its body rebuilt from a fuller copy of the post.

    For a plugin that can fetch more of a post than its feed carried (e.g. a
    subscriber's full Substack post, docs/adr/0044). The body goes through
    the same conversion as a feed body (`article_blocks`), and the card's
    picture and summary follow the new body. HTML that yields no body leaves
    the item unchanged, so a fetch that came back empty never costs a post
    its preview.
    """
    body = article_blocks(html, url=item.get("url") or None)
    if not include_images:
        body = [block for block in body if block.get("kind") != "image"]
    if not body:
        return item
    payload = dict(item["payload"])
    payload["body"] = body
    payload.pop("image", None)
    card = _image_card(body)
    if card is not None:
        payload["image"] = card
    summary = _summary_from_blocks(body)
    if summary:
        payload["summary"] = summary
    rebuilt = item.copy()
    rebuilt["payload"] = payload
    return rebuilt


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
    card = _image_card(body)
    if card is not None:
        payload["image"] = card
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
    link = _text(node.find("link"))
    encoded = _text(node.find(f"{CONTENT}encoded"))
    body = article_blocks(encoded, url=link or None) if full_text else []
    if full_text and not body:  # full content requested, found none: not an item (ADR-0010 §2)
        return None
    if not include_images:
        body = [b for b in body if b.get("kind") != "image"]
    guid = _text(node.find("guid"))
    published = _rfc822(_text(node.find("pubDate"))) or _iso8601(_text(node.find(f"{DC}date")))
    return _item(
        external_id=guid or link,
        title=_text(node.find("title")),
        url=link,
        published_at=published,
        summary=_summary_from_blocks(body) or _summary(_text(node.find("description"))),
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
    body = article_blocks(_atom_content(node), url=url or None) if full_text else []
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
        summary=_summary_from_blocks(body) or _summary(summary),
        author=_text(node.find(f"{ATOM}author/{ATOM}name")),
        body=body,
    )
