"""Feed parsing and story extraction off the event loop, in a worker thread.

A feed is 0.3-1.3 MB of XML and a story page is a few hundred kB of HTML; `parse_feed`,
`article_blocks` and `with_body_html` are pure CPU. On the worker's one event loop a run's six
Substack feeds cost 50-290 ms each and held every other source's progress behind them
(measured 2026-12-17: event-loop stalls of 1.0-1.6 s inside a 12.4 s grab). Each call runs in a
worker thread, so awaiting one source never waits for another source's parse.

The names a feed plugin needs from the parse layer are re-exported here, sync and threaded, so a
plugin's import list changes once. The sync names stay for the plugins that never needed the
thread (a small feed, a test).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from app.plugins.feedparse import (
    FEED_ACCEPT,
    article_blocks,
    http_failure,
    parse_feed,
    with_body_html,
)


async def _threaded(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    return await asyncio.to_thread(fn, *args, **kwargs)


async def parse_feed_async(
    content: bytes, full_text: bool = True, include_images: bool = True, **kwargs: Any
) -> Any:
    """`parse_feed` in a worker thread, so the loop keeps serving the run's other sources."""
    return await _threaded(
        parse_feed, content, full_text=full_text, include_images=include_images, **kwargs
    )


async def article_blocks_async(html: str, *, url: str | None = None, page: bool = False) -> Any:
    """`article_blocks` in a worker thread."""
    return await _threaded(article_blocks, html, url=url, page=page)


async def with_body_html_async(item: Any, html: str, **kwargs: Any) -> Any:
    """`with_body_html` in a worker thread."""
    return await _threaded(with_body_html, item, html, **kwargs)


__all__ = [
    "FEED_ACCEPT",
    "article_blocks",
    "article_blocks_async",
    "http_failure",
    "parse_feed",
    "parse_feed_async",
    "with_body_html",
    "with_body_html_async",
]
