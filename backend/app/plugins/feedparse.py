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
from urllib.parse import urljoin, urlsplit

from app.plugins import feedpicture
from app.plugins.blocks import block_word_texts, html_to_blocks
from app.plugins.sdk import FetchResult, Item, TypedFailure

ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"

# Summaries are for the item card, not for reading. Keep them short.
_SUMMARY_MAX = 500

#: The shortest summary worth fetching a story for (ADR-0091 amendment 01). A feed that
#: states only a label — "Comments", the Hacker News shape — adds nothing to fetch, so
#: the entry stays dropped; BBC's one-line description (about twenty words) does not.
STORY_MIN_SUMMARY_WORDS = 5
FEED_ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"
_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
#: A picture the extractor's own HTML kept, address as written.
_EXTRACT_IMG = re.compile(r"<img\b[^>]*?\ssrc\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)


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


def next_page_url(document: bytes, base_url: str) -> str | None:
    """The feed's own `rel="next"` page address (Atom, RSS `atom:link`, WordPress), or `None`.

    Paged feeds (WordPress `?paged=2` / `?after=<date>`, Atom RFC 5005 archives) state the
    older page themselves; the plugin follows it rather than guessing an offset. A relative
    href resolves against the page it came from.
    """
    if b"<!ENTITY" in document:
        return None
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above
    except ET.ParseError:
        return None
    for element in root.iter():
        if element.tag.split("}")[-1] != "link":
            continue
        if element.get("rel") != "next":
            continue
        href = element.get("href")
        if isinstance(href, str) and href.strip():
            return urljoin(base_url, href.strip())
    return None


def parse_feed(
    document: bytes,
    *,
    full_text: bool = True,
    include_images: bool = True,
    stories: bool = False,
) -> FetchResult:
    """Parse RSS 2.0, RSS 1.0 or Atom bytes into items, or a `parse_error`.

    `stories` says the caller will fetch the article an entry only summarises
    (ADR-0091). Without it, an entry that states a link and a summary but no full
    content is dropped (ADR-0010 §2: a full-text source with no text is not an
    item). BBC News's own feed is exactly that shape — 33 entries, a description
    and a link each — so with `stories`, the entry is kept and the fetch fills it.
    """
    if b"<!ENTITY" in document:
        return TypedFailure("parse_error", "feed declares entities")
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above; see docstring
    except ET.ParseError:
        return TypedFailure("parse_error", "not well-formed XML")

    # The feed's own title is the outlet's name as the publisher writes it, which is not
    # the owner's label for the source (`_state_source_name`). Read before the branch: the
    # channel and the feed are two documents' spellings of one thing.
    source_name = _text(root.find("channel/title")) if root.tag != f"{ATOM}feed" else ""
    if root.tag == f"{ATOM}feed":
        source_name = _text(root.find(f"{ATOM}title"))
        entries = [
            _atom_entry(e, full_text=full_text, include_images=include_images, stories=stories)
            for e in root.findall(f"{ATOM}entry")
        ]
    elif root.tag == "rss" or root.tag.endswith("RDF"):
        channel = root.find("channel")
        nodes = channel.findall("item") if channel is not None else []
        if not nodes:  # RSS 1.0 puts items beside the channel
            nodes = [n for n in root if n.tag.endswith("item")]
        entries = [
            _rss_item(n, full_text=full_text, include_images=include_images, stories=stories)
            for n in nodes
        ]
    else:
        return TypedFailure("parse_error", "not an RSS or Atom document")

    kept = [entry for entry in entries if entry is not None]
    if source_name:
        for entry in kept:
            payload = entry.get("payload")
            if isinstance(payload, dict):
                payload["source_name"] = source_name
    return kept


def _text(node: ET.Element | None) -> str:
    return (node.text or "").strip() if node is not None else ""


def _worth_a_story(summary: str) -> bool:
    """Whether a text-less entry states enough to be worth fetching its article."""
    return len(summary.split()) >= STORY_MIN_SUMMARY_WORDS


def _summary(raw: str) -> str:
    """Feed copy as card text: tags out, entities decoded, whitespace folded."""
    plain = _SPACE_RE.sub(" ", _TAG_RE.sub(" ", unescape(raw))).strip()
    return plain[:_SUMMARY_MAX]


# --- Extraction and the ad policy (ADR-0010) --------------------------------
#
# The block conversion itself is `app.plugins.blocks` (block set, the HTML walk, and the
# anchor's evidence beside the text). This module keeps the feed parsing, the extraction
# that decides which text belongs to the article, and the policies on top of it.

# Extraction must keep at least this share of the plain converter's text.
_KEEP_FRACTION = 0.6

# How much of a block's opening must appear in the extracted article before the
# block counts as part of it. Long enough to be specific, short enough that a
# re-wrapped sentence still matches.
_MATCH_CHARS = 48

# The extractor's own markup, stripped so block text can be matched against it.
_TAG = re.compile(r"<[^>]+>")

# Below this many characters, a feed body is an article fragment, not a page
# with navigation and promotions around it.
_MIN_EXTRACT_CHARS = 200

# A label a publisher uses to announce that what follows is paid. The list is
# content-based, not site-specific: it fires on Substack, Ghost, WordPress and
# hand-rolled sites alike. Kept to a short, closed set so a headline like
# "The sponsor of the bill withdrew it" inside prose is not caught: the match
# is anchored, and `is_ad_marker` also requires a short text.
AD_MARKER = re.compile(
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
AD_MARKER_MAX_CHARS = 120

# How many blocks after a marker to drop by default. A typical paid block is
# a banner image, one paragraph of sponsor copy, and a break; four gives one
# block of slack. Trailing promo that has no marker (podcast plugs, "share
# this post" CTAs) reads as prose and is not caught here — that needs content
# classification, not heuristics. A short body skips the extractor, not this
# pass: a short post can still open with a sponsor block.
AD_SKIP_BUDGET = 4

# An image alt that announces paid content: that image is ad-scored and is
# not a candidate for the item card, whatever the image policy kept.
_AD_IMAGE_ALT = re.compile(r"(?i)\b(?:sponsors?|sponsored|advertis\w*|banner|promo\w*|paid)\b")

# An anchor, with its target, and the text it wrapped.
_ANCHOR = re.compile(r"<a\b[^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL)


def _links_as_text(html: str) -> str:
    """The page with each anchor replaced by the text it wrapped, for the extractor only.

    A paragraph whose whole text is a link is not article copy to a precision-first
    extractor: it removes the anchor **and its text**, in every mode (`include_links`,
    `favor_recall`, `output_format`, a `div` instead of a `p`), so a promo link line
    never becomes a block and a reader loses a sentence that was on the page. One word
    beside the link is enough to keep it, which is why only this shape was lost.

    The extractor decides which **text** belongs; it does not decide the block set or
    what is stored (this string is never printed, stored or hashed). Handing it the
    anchor's text as plain text leaves its content model intact and takes the anchor
    out of its sight, so the words it would have dropped are ordinary words.

    A block whose text is nothing but a link therefore survives, and its target still
    reaches the payload the usual way: the plain conversion reads the real `html`, not
    this copy.
    """
    return _ANCHOR.sub(r"\1", html)


def article_blocks(
    html: str, url: str | None = None, *, page: bool = False
) -> list[dict[str, object]]:
    """The article, not the page around it: ads, nav and subscribe appeals go.

    Feed bodies often carry the whole page: a promo strip before the story, a
    gift-subscription box after it, affiliate links between paragraphs. Readers
    asked for the story. Trafilatura isolates the main content, and the block
    converter still decides the closed block set.

    Extraction is best-effort for feed fragments: if it cannot read them,
    the plain converter keeps their text. A fetched page is different: its
    plain conversion includes navigation, so `page=True` returns no blocks
    when extraction fails. The caller then keeps the feed excerpt.

    The page it reads has its anchors flattened to their text first
    (`_links_as_text`): the extractor drops an all-link paragraph whole, and a
    paragraph a reader would have seen is not boilerplate.

    `url` is passed through to trafilatura so its site-specific ad patterns
    activate: those know a given publication's paid placements by URL, which
    is the only way to catch paid runs that are not labelled with a marker.
    """
    plain = html_to_blocks(html)
    if not html.strip() or (not page and _text_length(plain) < _MIN_EXTRACT_CHARS):
        # A short body is an article, not a page: there is no boilerplate to
        # strip, and a precision-first extractor may drop a heading.
        result = plain
    else:
        try:
            trafilatura = importlib.import_module("trafilatura")
        except ImportError:  # pragma: no cover - the dependency is declared
            result = [] if page else plain
        else:
            try:
                extracted = trafilatura.extract(
                    _links_as_text(html),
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
                result = [] if page else plain
            else:
                # The extraction is a whitelist of *text*, not the article to
                # print: its block output drops pictures (a real Substack body
                # of five images came back with none) and can drop sections.
                # So the plain conversion keeps its own blocks — order, images,
                # lists, quotes — and each block prints only when the extractor
                # found it in the article. Images are undecided here; the image
                # policy below is their gate.
                article_text = _normalise_text(extracted)
                # The extractor names the pictures it kept (`include_images=True`). On a
                # fetched page those addresses are its own verdict on which pictures are the
                # article's, so a plain picture the extract does not name is a teaser card,
                # an avatar or a second copy of the same file under a different crop (DK0402:
                # 23 card pictures in a 5-block article, one page each). A feed body is the
                # publisher's own fragment, and its banners are the ad policy's business
                # (DK0362 pinned that a sponsor banner survives the plain conversion).
                article_pictures = _picture_keys(extracted) if page else set()
                kept_blocks = [
                    block
                    for block in plain
                    if _belongs(block, article_text) is not False
                    and _picture_belongs(block, article_pictures)
                ]
                # Feed fragments can look like boilerplate, so retain their
                # plain conversion if the trim is too severe. Full pages are
                # mostly chrome; there, trust a non-empty extract instead.
                kept = _text_length(kept_blocks)
                if kept and (page or kept >= _text_length(plain) * _KEEP_FRACTION):
                    result = kept_blocks
                else:
                    result = [] if page else plain
    # Marker-anchored paid blocks first, so `_drop_orphan_images` can act on
    # the post-prune list: a banner whose surrounding copy was dropped has no
    # kept prose to sit next to.
    return _drop_orphan_images(_prune_ads(result))


def _picture_keys(extracted: str) -> set[str]:
    """The pictures the extractor kept, by address without its query or fragment.

    An extract that names no picture returns an empty set, which is the signal to leave
    every picture undecided: the extractor regularly drops every picture of a real body
    (a five-picture Substack post came back with none), and that silence is not a no.
    """
    keys: set[str] = set()
    for match in _EXTRACT_IMG.finditer(extracted):
        key = _picture_key(match.group(1))
        if key:
            keys.add(key)
    return keys


def _picture_key(address: str | None) -> str:
    """What two addresses for the same file have in common: their path.

    A CDN hands out one file under many queries (`?crop=16.66%2C0%2C66.6%2C100`, the same
    photograph in a card and in the story) and a page may state it relative or absolute.
    The path is what is left when both are set aside.
    """
    if not isinstance(address, str) or not address.strip():
        return ""
    path = unescape(urlsplit(address.strip()).path)
    return path.strip("/")


def _picture_belongs(block: dict[str, object], article_pictures: set[str]) -> bool:
    """Whether the extractor's own list of pictures allows this block to print.

    Silent when the extractor named no picture at all: a page whose pictures it did not
    read keeps the conversion's own order and images.
    """
    if block.get("kind") != "image" or not article_pictures:
        return True
    address = block.get("url")
    return isinstance(address, str) and _picture_key(address) in article_pictures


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
    # Compound blocks (list, table, any future kind) belong when a majority
    # of their word-strings appear in the extract: one matching cell no
    # longer smuggles a boilerplate table through, and a real table whose
    # cells trafilatura kept (include_tables=True) survives page=True.
    candidates = [text for text in block_word_texts(block) if text.strip()]
    if not candidates:
        return True
    if kind == "table" or kind == "list":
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
        total += sum(len(text) for text in block_word_texts(block))
    return total


def is_ad_marker(block: dict[str, object]) -> bool:
    """Whether a block is a paid-content label a publisher used to announce an ad."""
    if block.get("kind") not in ("heading", "paragraph"):
        return False
    text = block.get("text")
    if not isinstance(text, str):
        return False
    if len(text) > AD_MARKER_MAX_CHARS:
        return False
    return AD_MARKER.search(text) is not None


def _prune_ads(blocks: list[dict[str, object]]) -> list[dict[str, object]]:
    """Drop marker-anchored paid blocks.

    A marker announces that what follows is paid. Drop the marker and up to
    `AD_SKIP_BUDGET` following blocks (banner, sponsor copy, break) — or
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
        if is_ad_marker(block):
            skipping = AD_SKIP_BUDGET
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
        if kind == "table":
            joined = " ".join(block_word_texts(block))
            if joined.strip():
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
    """The item card's picture: its address, its alt, and the figure's own words.

    A page prints the cutline and the credit in the figure under the headline, and the
    harvest keeps them as `figcaption` (`app.plugins.blocks`). The card carries them on so
    the lead picture states what the page states (`docs/picture-facts.md` §1). The alt is
    not one of them: an alt describes the picture, it never credits its maker.
    """
    image = _lead_image(body)
    if image is None:
        return None
    card: dict[str, object] = {"url": image["url"]}
    if image.get("alt"):
        card["alt"] = image["alt"]
    if image.get("figcaption"):
        card["caption"] = image["figcaption"]
    return card


def with_body_html(
    item: Item, html: str, *, include_images: bool = True, page: bool = False
) -> Item:
    """The same item with its body rebuilt from a fuller copy of the post.

    For a plugin that can fetch more of a post than its feed carried (e.g. a
    subscriber's full Substack post, docs/adr/0044). The body goes through
    the same conversion as a feed body (`article_blocks`), and the card's
    picture and summary follow the new body. HTML that yields no body leaves
    the item unchanged, so a fetch that came back empty never costs a post
    its preview. `page=True` identifies a fetched web page, whose chrome
    must not be restored when extraction fails or drops most of its text.
    """
    body = article_blocks(html, url=item.get("url") or None, page=page)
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
    feed_picture: tuple[str, str] | None = None,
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
        # The article's own picture is the article: the card keeps its usual shape.
        payload["image"] = card
    elif feed_picture is not None:
        # A picture stated beside the body (ADR-0127); the reason names the element that did.
        address, element = feed_picture
        payload["image"] = {
            "url": address,
            "reason": {
                "kind": "picture",
                "code": "picture.from_feed",
                "params": {"element": element},
            },
        }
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
    node: ET.Element,
    *,
    full_text: bool = True,
    include_images: bool = True,
    stories: bool = False,
) -> Item | None:
    link = _text(node.find("link"))
    encoded = _text(node.find(f"{CONTENT}encoded"))
    body = article_blocks(encoded, url=link or None) if full_text else []
    summary = _summary(_text(node.find("description")))
    # Full content requested and none stated: not an item (ADR-0010 §2), unless the
    # caller will fetch the story this entry summarises and there is a summary to be
    # worth fetching (ADR-0091 amendment 01).
    if full_text and not body and not (stories and _worth_a_story(summary)):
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
        summary=_summary_from_blocks(body) or summary,
        author=_text(node.find(f"{DC}creator")) or _text(node.find("author")),
        body=body,
        feed_picture=feedpicture.feed_picture(node) if include_images else None,
    )


def _atom_content(node: ET.Element) -> str:
    content = node.find(f"{ATOM}content")
    if content is None:
        return ""
    if content.get("type", "html") == "xhtml":
        return "".join(content.itertext())
    return _text(content)


def _atom_entry(
    node: ET.Element,
    *,
    full_text: bool = True,
    include_images: bool = True,
    stories: bool = False,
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
    summary = _summary(_text(node.find(f"{ATOM}summary")))
    if full_text and not body and not (stories and _worth_a_story(summary)):
        return None  # ADR-0010 §2, or ADR-0091's story when there is one to fetch
    if not include_images:
        body = [b for b in body if b.get("kind") != "image"]
    return _item(
        external_id=_text(node.find(f"{ATOM}id")) or url,
        title=_text(node.find(f"{ATOM}title")),
        url=url,
        published_at=published,
        summary=_summary_from_blocks(body) or summary,
        author=_text(node.find(f"{ATOM}author/{ATOM}name")),
        body=body,
        feed_picture=feedpicture.feed_picture(node) if include_images else None,
    )
