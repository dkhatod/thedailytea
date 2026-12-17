"""A feed that fetches the full story its entry only summarised (ADR-0091).

A feed states as much of a story as it wants to: 17 of the 27 real RSS items measured on
16 November 2026 end with a "Read full article" label and carry three paragraphs of the
article they point at. This module gives a feed plugin the one call that closes the gap:

    items = await fetch_story(ctx, items, include_images=True)

What it does, and each rule is ADR-0091's:

1. **It fires from the item.** An entry is fetched when it is an excerpt by the same
   signals the facts builder uses (`is_excerpt`: a body whose last paragraph is a
   "continue" label, or a body under `EXCERPT_WORDS` with a link), and only when its
   source asked for it (`fetch_full_story`, default on; `full_text: false` turns it off).
2. **Robots first, cached per host.** `<origin>/robots.txt` is read through `ctx.http`
   once per host per run, and the parsed groups live in `ctx.state` for `ROBOTS_TTL_S`.
   An unreachable robots file states no rules (RFC 9309 §2.3.1.2), so the fetch goes on;
   an explicit `Disallow` stops it and records `robots`.
3. **One request at a time.** Stories are fetched sequentially, oldest first, with
   `FETCH_DELAY_S` between two requests to the same host, `FETCH_TIMEOUT_S` each, under
   the fetch layer's body cap and redirect limit, with an `Accept` for HTML. Per-host
   rate limits belong to the fetch layer (`docs/plugins.md` §5, not built yet); this
   module keeps a plugin-level delay and does not move that boundary.
4. **At most `FETCH_PER_RUN` per source per run.** The rest keep their excerpts and are
   recorded `capped`, so the next run takes them: the plugin's fetch budget is 30 s.
5. **One fetch per item version.** `ctx.state["stories"][external_id]` remembers the
   item's fingerprint (its publication moment and address); an unchanged item is never
   refetched, and is recorded `skipped`.
6. **A wall is not a story.** The extracted body is measured against the feed's: shorter
   than `PAYWALL_SHORTER` of it, or under `PAYWALL_MIN_WORDS` beside a wall marker, means
   the publisher withheld the rest. The excerpt is kept and the outcome is `paywall`.
7. **Every attempt is a fact on the item**: `payload["story"] = {state, url, words}` where
   `state` is `fetched`, `robots`, `paywall`, `failed`, `capped` or `skipped`. Facts turns
   it into a structured fact so a reader of the record can see why a story printed short.
8. **A failed story never fails the source** (ADR-0061). A timeout, a 500, a body the
   extractor cannot read: the item keeps its feed body, records `failed`, and the host
   logs the failure's type — never a word of the item.
9. **The story rebuilds the body through the door that already exists**:
   `feedparse.with_body_html`, so a fetched article's body is the same kind of body as any
   other and the facts builder's chrome, entity, promotion and duplicate-picture rules
   apply to it unchanged.

The module imports the SDK and `httpx` only; a plugin imports this, never the other way.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import re
from collections.abc import Sequence
from typing import Any, Literal
from unicodedata import category as _category
from urllib.parse import urljoin, urlsplit

import httpx

from app.plugins.blocks import block_word_texts
from app.plugins.feedparse import article_blocks, with_body_html
from app.plugins.sdk import Item

#: When a feed body counts as a summary rather than the story.
EXCERPT_WORDS = 300

#: The labels a feed prints where the rest of the article would be (the ones `facts`
#: reads as a "continue" label, kept here because a plugin may not import the domain).
CONTINUE_LABELS = frozenset(
    {
        "read full article",
        "read the full article",
        "read the full story",
        "continue reading",
        "read more",
        "read the rest of the article",
    }
)

#: What a wall prints where the story would be. A closed list, matched case-insensitively
#: on a page whose extract is already short; the length signal is the wider net.
WALL_MARKERS = (
    "subscribe to continue",
    "this content is for subscribers",
    "already a subscriber",
    "start your free trial",
    "to read the full story",
)

#: How many stories a source remembers in `ctx.state`. A remembered story is the body it
#: got, kept so a later run reproduces the item it stored instead of filing the feed's
#: excerpt over it (rule 5). Oldest entries fall off first.
STORIES_REMEMBERED = 200

#: Politeness and budget, all provisional and all measured nowhere yet.
FETCH_DELAY_S = 1.0
FETCH_TIMEOUT_S = 10.0
FETCH_PER_RUN = 10
ROBOTS_TTL_S = 24 * 60 * 60

#: A fetched body shorter than this share of the feed's own words is a wall, not a story.
PAYWALL_SHORTER = 0.5

#: Beside a wall marker, an extract this short is the teaser the wall left visible.
PAYWALL_MIN_WORDS = 60

#: What a page must accept, so a story is served to a reader of HTML.
PAGE_ACCEPT = "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"

#: The types that name a page. A story link is read only as these.
_PAGE_TYPES = frozenset({"text/html", "application/xhtml+xml"})

#: The types that name no file either way: a host that omits or generalizes its
#: `Content-Type` still gets its body read, so a mislabelled page keeps its story.
_UNNAMED_TYPES = frozenset({"application/octet-stream", "binary/octet-stream"})

#: The first bytes of a file that is not a page, whichever type the host named.
_FILE_OPENERS = (b"%PDF-", b"PK\x03\x04", b"\x1f\x8b", b"GIF8", b"\x89PNG", b"RIFF")

#: What one attempt came to (ADR-0091 rule 7).
type StoryState = Literal["fetched", "robots", "paywall", "failed", "capped", "skipped"]

_LABEL_TRIM = " \t.…!»>→-"


def is_excerpt(item: Item) -> bool:
    """Whether this entry states a summary of an article it links to (ADR-0091 rule 1)."""
    payload = item.get("payload") or {}
    url = item.get("url") or payload.get("url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return False
    body = payload.get("body") or []
    if not isinstance(body, list):
        return True
    if _ends_in_continue(body):
        return True
    return _body_words(body) < EXCERPT_WORDS


async def fetch_story(
    ctx: Any,
    items: list[Item],
    *,
    include_images: bool = True,
    cap: int | None = None,
) -> list[Item]:
    """The same items, their bodies rebuilt where the story could be fetched.

    `cap` is `FETCH_PER_RUN` unless a caller (or a test) says otherwise.
    """
    budget = FETCH_PER_RUN if cap is None else cap
    state = ctx.state
    stories: dict[str, Any] = state.setdefault("stories", {})
    taken = 0
    paced: dict[str, float] = {}
    out: list[Item] = []
    for item in _oldest_first(items):
        url = _story_url(item)
        if url is None or not is_excerpt(item):
            out.append(item)
            continue
        external_id = str(item.get("external_id") or "")
        fingerprint = _fingerprint(item)
        remembered = stories.get(external_id)
        if isinstance(remembered, dict) and remembered.get("fingerprint") == fingerprint:
            out.append(_applied(item, remembered, url))
            continue
        if taken >= budget:
            out.append(_with_state(item, "capped", url, None))
            continue
        taken += 1
        outcome, rebuilt = await _one_story(
            ctx, item, url, include_images=include_images, paced=paced
        )
        stories[external_id] = {"fingerprint": fingerprint, **outcome}
        out.append(rebuilt)
    for stale in list(stories)[: max(0, len(stories) - STORIES_REMEMBERED)]:
        del stories[stale]
    state["stories"] = stories
    return out


def _applied(item: Item, remembered: dict[str, Any], url: str) -> Item:
    """The item this source already holds at the same version: its story, or its outcome.

    A story that was obtained is re-applied from the record, never refetched and never
    replaced by the feed's excerpt: the version the ingest would store is the one it
    already has (rule 5).
    """
    blocks = remembered.get("body")
    if isinstance(blocks, list) and blocks:
        payload = dict(item.get("payload") or {})
        payload["body"] = [
            _clean_block(block) if isinstance(block, dict) else block for block in blocks
        ]
        for key in ("image", "summary"):
            if remembered.get(key):
                payload[key] = remembered[key]
        return _with_state(_with(item, payload), "fetched", url, remembered.get("words"))
    state = remembered.get("state")
    known = ("robots", "paywall", "failed", "capped")
    return _with_state(item, state if state in known else "skipped", url, remembered.get("words"))


def _tidy(item: Item, base: str) -> Item:
    """The story with every picture absolute and every text free of control bytes.

    Two things a page sends that a database refuses: a picture address relative to the
    page (`/img/a.png`, which the ingest's sizer cannot fetch and raises on), and a NUL
    or another control byte in the text (jsonb cannot store `\u0000`, so one stray byte
    failed a whole source live on the Hacker News feed).
    """
    payload = dict(item.get("payload") or {})
    body = payload.get("body")
    if isinstance(body, list):
        kept = []
        for block in body:
            if not isinstance(block, dict):
                kept.append(block)
                continue
            if block.get("kind") == "image":
                address = _absolute(base, block.get("url"))
                if address is None:
                    continue
                block = {**block, "url": address}
            kept.append(_clean_block(block))
        payload["body"] = kept
    summary = payload.get("summary")
    if isinstance(summary, str):
        payload["summary"] = _plain(summary)
    card = payload.get("image")
    if isinstance(card, dict):
        address = _absolute(base, card.get("url"))
        if address is None:
            payload.pop("image", None)
        else:
            payload["image"] = {**card, "url": address}
    return _with(item, payload)


#: The characters a page uses for layout rather than reading: C0 and C1 controls (a NUL
#: fails jsonb outright) and the "format" class (U+FEFF, U+200B, the soft hyphen). Live,
#: a byte-order mark from an extracted story had no glyph in the paper's type and the
#: composer refused the whole edition (`MetricsError: no advance for '\ufeff'`).
_LAYOUT = dict.fromkeys(
    [code for code in (*range(0x20), *range(0x7F, 0xA0)) if chr(code) not in "\t\n"], ""
)


def _plain(text: str) -> str:
    """The text without the characters no one reads."""
    return text.translate(_LAYOUT).translate(_INVISIBLE)


_INVISIBLE = dict.fromkeys(
    [code for code in range(0x110000) if _category(chr(code)) == "Cf" and code > 0x9F], ""
)


def _clean_block(block: dict[str, Any]) -> dict[str, Any]:
    """One block with every reading string made storable (compound included).

    Cleaned generically, so a future compound kind's nested cell words are
    made storable without surgery here; addresses and hrefs are left alone.
    """

    def cleaned(value: Any, key: str = "") -> Any:
        if isinstance(value, str):
            return value if key in ("url", "href") else _plain(value)
        if isinstance(value, list):
            return [cleaned(entry, key) for entry in value]
        if isinstance(value, dict):
            return {k: cleaned(v, k) for k, v in value.items()}
        return value

    return cleaned(dict(block))


def _absolute(base: str, address: object) -> str | None:
    """An address on the story's own site, or `None` when it names no fetchable file."""
    if not isinstance(address, str) or not address.strip():
        return None
    joined = urljoin(base, address.strip())
    return joined if joined.startswith(("http://", "https://")) else None


def _with(item: Item, payload: dict[str, Any]) -> Item:
    """The item with a different payload."""
    out = item.copy()
    out["payload"] = payload
    return out


async def _one_story(
    ctx: Any,
    item: Item,
    url: str,
    *,
    include_images: bool,
    paced: dict[str, float],
) -> tuple[dict[str, Any], Item]:
    """One story: robots, then the page, then the wall check. Never raises at the source."""
    host = urlsplit(url).netloc
    try:
        rules = await _robots(ctx, url)
    except httpx.HTTPError as problem:
        ctx.log("warning", "robots unreachable (%s); reading the page", type(problem).__name__)
        rules = None
    if rules is not None and not _allowed(rules, urlsplit(url).path or "/"):
        return {"state": "robots"}, _with_state(item, "robots", url, None)

    await _pace(host, paced)
    try:
        response = await ctx.http.get(
            url, headers={"Accept": PAGE_ACCEPT}, timeout=FETCH_TIMEOUT_S, follow_redirects=True
        )
    except httpx.HTTPError as problem:
        ctx.log("warning", "story unreachable (%s)", type(problem).__name__)
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    if response.status_code >= 400:
        ctx.log("warning", "story status %s", response.status_code)
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    if not is_page(response):
        ctx.log("warning", "story is not a page (%s)", page_type(response) or "untyped body")
        return {"state": "failed"}, _with_state(item, "failed", url, None)

    html = response.text
    try:
        # The page's extraction is CPU: off the loop so the run's other sources keep moving.
        blocks = await asyncio.to_thread(article_blocks, html, url=url, page=True)
    except Exception:  # an unreadable page is a proof lost, not a crash
        ctx.log("warning", "story extraction failed")
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    words = _body_words(blocks)
    if not blocks:
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    feed_body = item.get("payload", {}).get("body")
    feed_words = _body_words(feed_body if isinstance(feed_body, list) else [])
    if _walled(blocks, words, html, feed_words):
        return {"state": "paywall", "words": words}, _with_state(item, "paywall", url, words)

    rebuilt = await asyncio.to_thread(
        with_body_html, item, html, include_images=include_images, page=True
    )
    if rebuilt is item:  # the extractor found nothing to print: keep the feed's body
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    rebuilt = _tidy(rebuilt, url)
    story_payload = rebuilt.get("payload") or {}
    return (
        {
            "state": "fetched",
            "words": words,
            "body": story_payload.get("body"),
            "image": story_payload.get("image"),
            "summary": story_payload.get("summary"),
        },
        _with_state(rebuilt, "fetched", url, words),
    )


def page_type(response: httpx.Response) -> str:
    """The media type the host named, without its parameters (`text/html; charset=utf-8`)."""
    return response.headers.get("content-type", "").split(";")[0].strip().lower()


def is_page(response: httpx.Response) -> bool:
    """Whether this answer is a web page, and not some other file at the link's address.

    Rule 8's "a body the extractor cannot read" is narrower than the live case: an
    RSS entry linked a PDF, the page fetch asked for HTML, and the 12 MB file was
    decoded as text and stored as `paragraph` blocks (TASK-DK0462, 2026-11-16). A
    type that names a file, or a body that opens with a file's own bytes, is refused
    before the decode; the feed's excerpt is then kept, as for any other failure.
    """
    kind = page_type(response)
    if kind in _PAGE_TYPES:
        return True
    if response.content[:512].lstrip().startswith(_FILE_OPENERS):
        return False
    return not kind or kind.startswith("text/") or kind in _UNNAMED_TYPES


def _with_state(item: Item, state: StoryState, url: str, words: int | None) -> Item:
    """The item with its story outcome recorded (ADR-0091 rule 7). The text is untouched."""
    payload = dict(item.get("payload") or {})
    payload["story"] = {"state": state, "url": url, "words": words}
    out = item.copy()
    out["payload"] = payload
    return out


# --- robots.txt (rule 2) -------------------------------------------------------


async def _robots(ctx: Any, url: str) -> dict[str, Any] | None:
    """The rules for the address's host, or `None` when the site states none."""
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    cache: dict[str, Any] = ctx.state.setdefault("robots", {})
    entry = cache.get(origin)
    now = ctx.now().timestamp() if callable(getattr(ctx, "now", None)) else 0.0
    if isinstance(entry, dict) and now - float(entry.get("at") or 0) < ROBOTS_TTL_S:
        return entry.get("groups")  # type: ignore[return-value]
    try:
        response = await ctx.http.get(f"{origin}/robots.txt", headers={"Accept": "text/plain"})
    except httpx.HTTPError:
        cache[origin] = {"at": now, "groups": None}
        raise
    html = response.headers.get("content-type", "").startswith("text/html")
    groups = parse_robots(response.text) if response.status_code == 200 and not html else None
    cache[origin] = {"at": now, "groups": groups}
    return groups


def parse_robots(text: str) -> dict[str, list[tuple[str, str]]]:
    """`agent -> [(directive, path)]` for the groups a crawl of this app may match.

    Two groups matter (RFC 9309 §2.2.1): a group that names this app, and the `*` group.
    `Allow` and `Disallow` lines keep their order; the caller decides by longest match.
    """
    groups: dict[str, list[tuple[str, str]]] = {}
    agents: list[str] = []
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().casefold()
        value = value.strip()
        if field == "user-agent":
            if not last_was_agent:
                agents = []
            agents.append(value.casefold())
            last_was_agent = True
            continue
        if field not in ("allow", "disallow"):
            continue
        last_was_agent = False
        for agent in agents:
            groups.setdefault(agent, []).append((field, value))
    return _for_this_app(groups)


#: How this app names itself to a robots file (the User-Agent's product token).
ROBOTS_AGENT = "thedailytea"


def _for_this_app(groups: dict[str, list[tuple[str, str]]]) -> dict[str, list[tuple[str, str]]]:
    """The rules this app obeys: its own group when a site wrote one, else `*`."""
    if ROBOTS_AGENT in groups:
        return {"rules": groups[ROBOTS_AGENT]}
    return {"rules": groups.get("*", [])}


def _allowed(rules: dict[str, Any], path: str) -> bool:
    """Whether this app may read `path`: longest matching rule wins, `Allow` breaks a tie."""
    best_len = -1
    verdict = True
    for directive, pattern in rules.get("rules", []):
        if not pattern:
            if directive == "disallow":
                continue  # `Disallow:` with no path forbids nothing
            matched = True
        else:
            matched = _matches(pattern, path)
            if not matched:
                continue
        length = len(pattern)
        if length > best_len or (length == best_len and directive == "allow"):
            best_len = length
            verdict = directive == "allow"
    return verdict


def _matches(pattern: str, path: str) -> bool:
    """A robots path pattern: `*` matches anything, a trailing `$` anchors the end."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "".join(".*" if char == "*" else re.escape(char) for char in body)
    return re.match(regex + ("$" if anchored else ""), path) is not None


# --- The item's own shape ------------------------------------------------------


def _story_url(item: Item) -> str | None:
    """The address of the story this entry points at, when it states one."""
    payload = item.get("payload") or {}
    url = item.get("url") or payload.get("url")
    if isinstance(url, str) and url.startswith(("http://", "https://")):
        return url
    return None


def _fingerprint(item: Item) -> str:
    """What makes this item a version: when it was published, and where it points."""
    return f"{item.get('published_at') or ''}|{_story_url(item) or ''}"


def _ends_in_continue(body: list[Any]) -> bool:
    """Whether the last printable paragraph is a "continue" label."""
    for block in reversed(body):
        if not isinstance(block, dict) or block.get("kind") != "paragraph":
            continue
        text = " ".join(str(block.get("text") or "").split()).casefold().strip(_LABEL_TRIM)
        return text in CONTINUE_LABELS
    return False


def _body_words(body: list[Any]) -> int:
    """The words a body holds, counted the way the facts builder counts them.

    The one traversal (`blocks.block_word_texts`) carries compound kinds:
    a table's cell words count exactly once, as in facts.
    """
    total = 0
    for block in body:
        if not isinstance(block, dict):
            continue
        total += sum(len(text.split()) for text in block_word_texts(block))
    return total


def _walled(blocks: list[dict[str, object]], words: int, html: str, feed_words: int) -> bool:
    """Whether the page withheld the story (ADR-0091 rule 6), by either signal."""
    if feed_words and words < feed_words * PAYWALL_SHORTER:
        return True
    if words < PAYWALL_MIN_WORDS:
        low = html.casefold()
        return any(marker in low for marker in WALL_MARKERS)
    return False


def _oldest_first(items: Sequence[Item]) -> list[Item]:
    """The order the fetch runs in: what has waited longest goes first (rule 4)."""

    def key(item: Item) -> str:
        published = item.get("published_at")
        return str(published or "")

    return sorted(items, key=key)


async def _pace(host: str, paced: dict[str, float]) -> None:
    """Wait `FETCH_DELAY_S` before a second request to the same host (rule 3)."""
    import asyncio
    import time

    now = time.monotonic()
    last = paced.get(host)
    if last is not None and FETCH_DELAY_S > 0:
        wait = FETCH_DELAY_S - (now - last)
        if wait > 0:
            await asyncio.sleep(wait)
    paced[host] = time.monotonic()


def story_of(payload: dict[str, Any] | Any) -> dict[str, Any] | None:
    """The recorded outcome on a payload, for a caller that reads facts."""
    if not isinstance(payload, dict):
        return None
    story = payload.get("story")
    return dict(story) if isinstance(story, dict) else None


#: A published moment, for a caller that has only a date.
def _when(item: Item) -> dt.datetime | None:
    published = item.get("published_at")
    return published if isinstance(published, dt.datetime) else None
