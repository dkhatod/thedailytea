"""RSS / Atom feed plugin — first-party, operator-trusted (docs/plugins.md).

Reads one feed URL (`config["url"]`) through `ctx.http` and returns one
`article@1` item per entry. Substack publications have their own plugin
(`substack`, docs/adr/0043), which shares this parser.

Two optional config keys customize extraction per source (docs/adr/0013),
both defaulting to today's behavior: `full_text` (default `true`) — pull the
full article body, or a summary only; `include_images` (default `true`) —
keep images found in the body and as the lead image.

Parsing lives in the SDK (`app.plugins.feedparse`) so feed plugins share it.
This module may import `app.plugins.sdk*` and the standard library, nothing
else (AGENTS.md hard invariant: plugin boundary). It does not import httpx
either: network errors raised by `ctx.http` propagate, and the ingest service
maps them to `timeout` / `unreachable`, so the mapping lives in one place for
every plugin.
"""

from __future__ import annotations

from app.plugins.feedparse import (
    FEED_ACCEPT,
    article_blocks,
    html_to_blocks,
    http_failure,
    parse_feed,
)
from app.plugins.sdk import FetchResult, TypedFailure

__all__ = ["article_blocks", "fetch", "html_to_blocks", "parse_feed"]


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    url = config.get("url")
    if not isinstance(url, str) or not url:
        return TypedFailure("schema_violation", "config.url is missing")
    full_text = config.get("full_text", True)
    include_images = config.get("include_images", True)

    response = await ctx.http.get(url, headers={"Accept": FEED_ACCEPT})
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure

    return parse_feed(
        response.content, full_text=bool(full_text), include_images=bool(include_images)
    )
