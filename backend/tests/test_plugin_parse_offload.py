"""Feed parsing off the event loop: a busy publication does not stall the run's other sources.

`parse_feed` is pure CPU; on the worker's one event loop six Substack feeds (50-290 ms each,
measured 2026-12-17) held every other source's progress for 1.0-1.6 s inside a 12.4 s grab. The
substack plugin hands its parse to `asyncio.to_thread`, and this test proves the loop keeps
ticking while a heavy feed is parsed.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def substack():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "substack").module


def _ctx(handler) -> HostContext:
    return HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def _heavy_feed(items: int = 30, paragraphs: int = 30) -> bytes:
    """A Substack feed large enough that parsing it takes a measurable slice of CPU."""
    para = "<p>" + "word " * 60 + "<b>bold</b> &amp; more.</p>"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0"><channel>',
        "<title>Heavy</title><link>https://heavy.test</link>",
        "<generator>Substack</generator>",
    ]
    for i in range(items):
        parts.append(
            f"<item><title>Post {i}</title><link>https://heavy.test/p/{i}</link>"
            f"<guid>heavy-{i}</guid><pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>"
            f"<content:encoded><![CDATA[{'<div>' + para * paragraphs + '</div>'}]]>"
            f"</content:encoded></item>"
        )
    parts.append("</channel></rss>")
    return "".join(parts).encode()


@pytest.mark.asyncio()
async def test_parsing_a_feed_does_not_stall_the_event_loop(substack) -> None:
    """A busy publication's feed is parsed off the event loop, so other sources keep moving.

    Measured on the 16-source dev pool: six Substack feeds' `parse_feed` cost 50-290 ms of CPU
    each on the worker's one loop, and every other source's progress waited behind them
    (event-loop stalls of 1.0-1.6 s a run, 12.2-13.0 s of a 12.4-12.7 s warm grab).
    """
    import asyncio
    import json
    import time

    body = _heavy_feed()

    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.02)  # a real fetch waits on the network; the loop keeps serving
        if "/api/v1/archive" in request.url.path:
            return httpx.Response(200, content=json.dumps({"posts": []}).encode())
        return httpx.Response(200, content=body)

    ctx = _ctx(handler)
    # The parse this test guards is a real slice of CPU: below ~100 ms a blocking parse would
    # hide inside the ticker's own granularity and the test would pass for the wrong reason.
    started = time.perf_counter()
    parsed = substack.parse_feed(body)
    parse_ms = (time.perf_counter() - started) * 1000.0
    assert isinstance(parsed, list) and len(parsed) == 30
    assert parse_ms > 100.0, f"fixture too light to detect a stall: {parse_ms:.0f} ms"

    gaps: list[float] = []
    stop = asyncio.Event()

    async def ticker() -> None:
        last = time.perf_counter()
        while True:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gaps.append((now - last) * 1000.0)
            last = now
            if stop.is_set():
                break

    task = asyncio.create_task(ticker())
    try:
        items = await substack.fetch(ctx, {"url": "https://heavy.test/feed"})
    finally:
        stop.set()
        await task
    assert isinstance(items, list) and len(items) == 30
    assert gaps, "the ticker never ran: the loop was blocked from the start"
    assert max(gaps) < 60.0, (
        f"the loop stalled {max(gaps):.0f} ms while a feed parsed ({parse_ms:.0f} ms of parse)"
    )
