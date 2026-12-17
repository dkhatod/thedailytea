"""RSS / Atom feed plugin — first-party, operator-trusted (docs/plugins.md).

Reads one feed URL (`config["url"]`) through `ctx.http` and returns one
`article@1` item per entry. Substack publications have their own plugin
(`substack`, docs/adr/0043), which shares this parser.

Three optional config keys customize extraction per source (docs/adr/0013,
ADR-0091), all defaulting to today's behavior: `full_text` (default `true`) —
pull the full article body, or a summary only; `include_images` (default
`true`) — keep images found in the body and as the lead image;
`fetch_full_story` (default `true`) — when an entry is a summary of an article
it links to, fetch that article once (robots.txt obeyed, a paywall keeps the
summary) so the paper can print the story. `full_text: false` turns the fetch
off too: a reader who asked for summaries asked for no fetches.

**Paged feeds backfill, never drop.** A feed that states a `rel="next"` page (Atom,
RSS `atom:link`, WordPress `?paged=`/`?after=`) is followed up to `RSS_MAX_PAGES` pages
per run; the page past the cap is saved in `ctx.state["paging_next"]` and reported as
`skipped_by_budget`, and the next run continues the backlog before its newest page's
older links. The offered and kept counts are stated in `ctx.state["accounting"]["paging"]`.

Parsing lives in the SDK (`app.plugins.feedparse`) so feed plugins share it.
This module may import `app.plugins.sdk*` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary). It does not import httpx
either: network errors raised by `ctx.http` propagate, and the ingest service
maps them to `timeout` / `unreachable`, so the mapping lives in one place for
every plugin.
"""

from __future__ import annotations

from asyncio import to_thread

from app.plugins.feedparse import FEED_ACCEPT, http_failure, next_page_url, parse_feed
from app.plugins.fullstory import fetch_story
from app.plugins.sdk import FetchResult, Item, TypedFailure

__all__ = ["fetch", "parse_feed"]

#: Pages one run reads of a paged feed; the rest stays queued in `ctx.state["paging_next"]`.
RSS_MAX_PAGES = 3


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")
    full_text = config.get("full_text", True)
    include_images = config.get("include_images", True)
    full_story = bool(config.get("fetch_full_story", True)) and bool(full_text)

    items, paging = await _paged(
        ctx,
        url,
        full_text=bool(full_text),
        include_images=bool(include_images),
        stories=full_story,
    )
    if isinstance(items, TypedFailure):
        return items
    if paging is not None:
        prior = ctx.state.get("accounting")
        prior = prior if isinstance(prior, dict) else {}
        ctx.state["accounting"] = {
            **prior,
            "paging": paging,
            "skipped_by_budget": 1 if paging["queued_next"] else 0,
        }
    if not full_story:
        return items

    # The parse is CPU (NPR's 10 full-text entries: 106 ms measured 2026-12-17): off the loop.
    return await fetch_story(ctx, items, include_images=bool(include_images))


async def _paged(
    ctx,
    url: str,
    *,
    full_text: bool,
    include_images: bool,
    stories: bool,
) -> tuple[FetchResult, dict[str, object] | None]:
    """Read `url` and its `rel="next"` pages up to the cap, then the saved backlog page.

    Returns the deduped items (first occurrence wins) and the paging accounting, or `None`
    when the feed is not paged at all (an ordinary feed keeps its old behaviour and state).
    """
    queued_raw = ctx.state.get("paging_next")
    queued = queued_raw if isinstance(queued_raw, str) and queued_raw else None
    visited: set[str] = set()
    seen: dict[str, Item] = {}
    offered = 0
    pages = 0
    pending_next: str | None = None

    async def read(page_url: str) -> tuple[bytes, str] | TypedFailure:
        response = await ctx.http.get(page_url, headers={"Accept": FEED_ACCEPT})
        failure = http_failure(response.status_code)
        if failure is not None:
            return failure
        return response.content, str(response.url) or page_url

    current: str | None = url
    backlog = queued if queued and queued not in visited else None
    while current is not None and pages < RSS_MAX_PAGES and current not in visited:
        visited.add(current)
        fetched = await read(current)
        if isinstance(fetched, TypedFailure):
            if pages == 0:
                return fetched, None
            pending_next = current
            break
        document, final_url = fetched
        # The parse is CPU (NPR's 10 full-text entries: 106 ms measured 2026-12-17): off the loop.
        parsed = await to_thread(
            parse_feed,
            document,
            full_text=full_text,
            include_images=include_images,
            stories=stories,
        )
        if isinstance(parsed, TypedFailure):
            if pages == 0:
                return parsed, None
            pending_next = current
            break
        pages += 1
        offered += len(parsed)
        for item in parsed:
            seen.setdefault(str(item["external_id"]), item)
        link = next_page_url(document, final_url)
        if backlog is not None and backlog not in visited:
            current = backlog
            backlog = None
        elif link is not None and link not in visited:
            current = link
        else:
            current = None
        if current is not None and pages >= RSS_MAX_PAGES:
            pending_next = current
    if pages <= 1 and queued is None and pending_next is None:
        return list(seen.values()), None
    ctx.state["paging_next"] = pending_next or ""
    if pending_next is None:
        ctx.state.pop("paging_next", None)
    paging: dict[str, object] = {
        "pages": pages,
        "offered": offered,
        "kept": len(seen),
        "queued_next": pending_next,
    }
    return list(seen.values()), paging
