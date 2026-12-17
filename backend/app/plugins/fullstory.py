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
3. **Concurrent under the fetch layer's per-host budget.** Stories are fetched together
   (`asyncio.gather`); the fetch layer paces each host with a token bucket and concurrency
   cap, and answers a deferred host 429 (`Retry-After`) instead of an exception. A story
   the host defers is queued, never dropped.
4. **At most `FETCH_PER_RUN` per source per run; the rest are queued.** Every story not
   fetched now lives in `ctx.state["pending"]` with a next-check time and the feed's own
   retention window (`story_pending`), and a later run takes the oldest-expiring first. A
   deferral past that window is fetched now.
5. **One fetch per item version.** `ctx.state["stories"][external_id]` remembers the
   item's fingerprint (its publication moment and address); an unchanged item is never
   refetched, and is recorded `skipped`.
6. **A wall is not a story.** The extracted body is measured against the feed's: shorter
   than `PAYWALL_SHORTER` of it, or under `PAYWALL_MIN_WORDS` beside a wall marker, means
   the publisher withheld the rest. The excerpt is kept and the outcome is `paywall`.
7. **Every attempt is a fact on the item**: `payload["story"] = {state, url, words}` where
   `state` is `fetched`, `robots`, `paywall`, `failed`, `capped` or `skipped`; a queued
   story also states `next_check_at`. Facts turns it into a structured fact so a reader of
   the record can see why a story printed short.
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

import datetime as dt
import re
from asyncio import gather, to_thread
from collections.abc import Sequence
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from app.fetch.budget import next_check_after
from app.plugins import story_pending
from app.plugins.blocks import block_word_texts
from app.plugins.feedparse import article_blocks, with_body_html
from app.plugins.sdk import Item
from app.plugins.story_text import _clean_block, _tidy, _with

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

#: Politeness and budget. Pacing is the fetch layer's (`app.fetch.budget`): these are the
#: story budget and the response limits, provisional and measured by the grab probe.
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

    `cap` is `FETCH_PER_RUN` unless a caller (or a test) says otherwise. Stories beyond the
    cap, deferred by a host, or waiting on a next check stay in `ctx.state["pending"]`.
    """
    budget = FETCH_PER_RUN if cap is None else cap
    state = ctx.state
    stories: dict[str, Any] = state.setdefault("stories", {})
    pending = state.get("pending")
    if not isinstance(pending, dict):
        pending = {}
    now = _now(ctx)
    window = story_pending.retention_window(items)
    ordered = _oldest_first(items)
    live = {str(item.get("external_id") or "") for item in ordered}
    expired = sum(
        1
        for eid, entry in list(pending.items())
        if eid not in live
        and isinstance(entry, dict)
        and story_pending.expires(entry, now) <= now
        and pending.pop(eid, None) is not None
    )
    out: dict[int, Item] = {}
    plan: list[tuple[float, int, Item, str, str, dict[str, Any]]] = []
    for idx, item in enumerate(ordered):
        url = _story_url(item)
        if url is None or not is_excerpt(item):
            out[idx] = item
            continue
        eid = str(item.get("external_id") or "")
        fingerprint = _fingerprint(item)
        remembered = stories.get(eid)
        if isinstance(remembered, dict) and remembered.get("fingerprint") == fingerprint:
            pending.pop(eid, None)
            out[idx] = _applied(item, remembered, url)
            continue
        entry = pending.get(eid)
        if not isinstance(entry, dict) or entry.get("fingerprint") != fingerprint:
            entry = story_pending.new_entry(
                url=url, fingerprint=fingerprint, now=now, window=window
            )
            pending[eid] = entry
        check = story_pending.next_check(entry, now)
        if check > now:
            out[idx] = _with_state(item, "capped", url, None, next_check_at=check.isoformat())
            continue
        plan.append((story_pending.expires(entry, now).timestamp(), idx, item, url, eid, entry))
    plan.sort(key=lambda row: (row[0], row[1]))
    due = plan[: max(0, budget)]
    overflow = len(plan) - len(due)
    for _rank, idx, item, url, _eid, entry in plan[max(0, budget) :]:
        check = story_pending.next_check(entry, now)
        out[idx] = _with_state(item, "capped", url, None, next_check_at=check.isoformat())
    evicted_before = state.get("evicted_ids")
    evicted_ids = list(evicted_before) if isinstance(evicted_before, list) else []
    refetched = 0

    async def run(row: tuple[float, int, Item, str, str, dict[str, Any]]) -> None:
        nonlocal refetched
        _rank, idx, item, url, eid, entry = row
        attempts_before = int(entry.get("attempts", 0))
        entry["attempts"] = attempts_before + 1
        outcome, rebuilt = await _one_story(
            ctx, item, url, include_images=include_images, now=now, entry=entry
        )
        if outcome.get("state") == "capped":
            # A host deferral (429 + Retry-After) never reached the page: it does not spend
            # the story's attempt, so the budget cannot starve a story by deferring it.
            if outcome.get("deferred"):
                entry["attempts"] = attempts_before
            pending[eid] = entry
            out[idx] = rebuilt
            return
        if eid in evicted_ids:
            evicted_ids.remove(eid)
            refetched += 1
        stories[eid] = {"fingerprint": entry.get("fingerprint"), **outcome}
        pending.pop(eid, None)
        out[idx] = rebuilt

    await gather(*(run(row) for row in due))
    evicted = 0
    for stale in list(stories)[: max(0, len(stories) - STORIES_REMEMBERED)]:
        del stories[stale]
        evicted += 1
        if stale not in evicted_ids:
            evicted_ids.append(stale)
    state["stories"] = stories
    state["pending"] = pending
    state["evicted_ids"] = evicted_ids[-max(1, STORIES_REMEMBERED) :]
    prior = state.get("accounting")
    prior = prior if isinstance(prior, dict) else {}
    state["accounting"] = {
        **prior,
        "offered": len(items),
        "fetched": sum(1 for item in out.values() if _story_state(item) == "fetched"),
        "pending": len(pending),
        "expired": expired,
        "capped": overflow,
        "evicted": evicted,
        "refetched": refetched,
        "skipped_by_budget": int(prior.get("skipped_by_budget", 0)) + overflow,
    }
    if pending:
        state["next_check_at"] = min(
            story_pending.next_check(entry, now).isoformat()
            for entry in pending.values()
            if isinstance(entry, dict)
        )
    else:
        state.pop("next_check_at", None)
    return [out[idx] for idx in range(len(ordered))]


def _now(ctx: Any) -> dt.datetime:
    clock = getattr(ctx, "now", None)
    return clock() if callable(clock) else dt.datetime.now(dt.UTC)


def _story_state(item: Item) -> str | None:
    payload = item.get("payload")
    story = payload.get("story") if isinstance(payload, dict) else None
    state = story.get("state") if isinstance(story, dict) else None
    return state if isinstance(state, str) else None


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


async def _one_story(
    ctx: Any,
    item: Item,
    url: str,
    *,
    include_images: bool,
    now: dt.datetime,
    entry: dict[str, Any],
) -> tuple[dict[str, Any], Item]:
    """One story: robots, then the page, then the wall check. Never raises at the source."""
    try:
        rules = await _robots(ctx, url)
    except httpx.HTTPError as problem:
        ctx.log("warning", "robots unreachable (%s); reading the page", type(problem).__name__)
        rules = None
    if rules is not None and not _allowed(rules, urlsplit(url).path or "/"):
        return {"state": "robots"}, _with_state(item, "robots", url, None)

    try:
        response = await ctx.http.get(
            url, headers={"Accept": PAGE_ACCEPT}, timeout=FETCH_TIMEOUT_S, follow_redirects=True
        )
    except httpx.HTTPError as problem:
        ctx.log("warning", "story unreachable (%s)", type(problem).__name__)
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    if response.status_code == 429:
        delay = next_check_after(response.headers, now) or dt.timedelta(minutes=5)
        check = story_pending.clamp_deferral(now + delay, entry, now)
        entry["next_check_at"] = check.isoformat()
        return {"state": "capped", "deferred": True}, _with_state(
            item, "capped", url, None, next_check_at=check.isoformat()
        )
    if response.status_code >= 400:
        ctx.log("warning", "story status %s", response.status_code)
        return {"state": "failed"}, _with_state(item, "failed", url, None)
    if not is_page(response):
        ctx.log("warning", "story is not a page (%s)", page_type(response) or "untyped body")
        return {"state": "failed"}, _with_state(item, "failed", url, None)

    html = response.text
    try:
        # The page's extraction is CPU: a worker thread keeps the run's sources moving.
        blocks = await to_thread(article_blocks, html, url=url, page=True)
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

    rebuilt = await to_thread(with_body_html, item, html, include_images=include_images, page=True)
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


def _with_state(
    item: Item,
    state: StoryState,
    url: str,
    words: int | None,
    *,
    next_check_at: str | None = None,
) -> Item:
    """The item with its story outcome recorded (ADR-0091 rule 7). The text is untouched."""
    payload = dict(item.get("payload") or {})
    story: dict[str, object] = {"state": state, "url": url, "words": words}
    if next_check_at is not None:
        story["next_check_at"] = next_check_at
    payload["story"] = story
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
