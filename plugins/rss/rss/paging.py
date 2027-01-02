"""Paged feeds: follow the feed's own `rel="next"` links and queue the page past the cap.

Split from the rss plugin module when it hit its recorded 60-line budget. A feed that states
older pages (Atom RFC 5005, RSS `atom:link`, WordPress `?paged=`/`?after=`) is read up to
`RSS_MAX_PAGES` pages per run; the page past the cap is saved in `ctx.state["paging_next"]` and
stated as `skipped_by_budget`, and the next run continues the backlog before the newest page's
older links. Offered and kept counts are stated in `ctx.state["accounting"]["paging"]`.
"""

from __future__ import annotations

from asyncio import to_thread

from thedailytea_sdk.feedpages import next_page_url
from thedailytea_sdk.feedparse import FEED_ACCEPT, http_failure, parse_feed
from thedailytea_sdk.sdk import FetchResult, Item, TypedFailure

#: Pages one run reads of a paged feed; the rest stays queued in `ctx.state["paging_next"]`.
RSS_MAX_PAGES = 3


async def fetch_pages(
    ctx,
    url: str,
    *,
    full_text: bool,
    include_images: bool,
    stories: bool,
) -> FetchResult:
    """Read `url` and its `rel="next"` pages up to the cap, then the saved backlog page.

    Returns the deduped items (first occurrence wins); a paged feed also writes the paging
    accounting (`pages`, `offered`, `kept`, `queued_next`) and `skipped_by_budget` into
    `ctx.state["accounting"]` (an ordinary feed keeps its old behaviour and state).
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
                return fetched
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
                return parsed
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
        return list(seen.values())
    ctx.state["paging_next"] = pending_next or ""
    if pending_next is None:
        ctx.state.pop("paging_next", None)
    paging: dict[str, object] = {
        "pages": pages,
        "offered": offered,
        "kept": len(seen),
        "queued_next": pending_next,
    }
    prior = ctx.state.get("accounting")
    prior = prior if isinstance(prior, dict) else {}
    ctx.state["accounting"] = {
        **prior,
        "paging": paging,
        "skipped_by_budget": 1 if pending_next else 0,
    }
    return list(seen.values())
