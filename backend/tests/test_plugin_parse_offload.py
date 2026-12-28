"""Feed parsing off the event loop: a busy publication does not stall the run's other sources.

`parse_feed` is pure CPU; on the worker's one event loop six Substack feeds (50-290 ms each) and
NPR's RSS feed (10 full-text entries, 106 ms) held every other source's progress for 1.0-1.6 s
inside a 12.4 s grab (measured 2026-12-17). Both plugins hand their parse to
`asyncio.to_thread`, and these tests prove the loop keeps ticking while a heavy feed is parsed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]


def _plugin(plugin_id: str):
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == plugin_id).module


@pytest.fixture(scope="module")
def substack():
    return _plugin("substack")


@pytest.fixture(scope="module")
def rss():
    return _plugin("rss")


def _ctx(handler) -> HostContext:
    return HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def _prove_offloaded(module: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Fail unless fetch hands parse_feed to a worker thread while the loop keeps running."""
    import asyncio
    import threading

    loop = asyncio.get_running_loop()
    loop_thread = threading.get_ident()
    entered = threading.Event()
    real = module.parse_feed
    calls: list[int] = []

    def guarded(*args: Any, **kwargs: Any) -> Any:
        ident = threading.get_ident()
        assert ident != loop_thread, "parse_feed ran on the event-loop thread"
        calls.append(ident)
        loop.call_soon_threadsafe(entered.set)
        assert entered.wait(5.0), "the event loop did not run while parse_feed was offloaded"
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "parse_feed", guarded)
    return calls


def _heavy_feed(items: int = 40, paragraphs: int = 70) -> bytes:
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
async def test_parsing_a_feed_does_not_stall_the_event_loop(substack, monkeypatch) -> None:
    """A busy publication's feed is parsed off the event loop, so other sources keep moving.

    Measured on the 16-source dev pool: six Substack feeds' `parse_feed` cost 50-290 ms of CPU
    each on the worker's one loop, and every other source's progress waited behind them
    (event-loop stalls of 1.0-1.6 s a run, 12.2-13.0 s of a 12.4-12.7 s warm grab).
    """
    import asyncio
    import json

    body = _heavy_feed()
    calls = _prove_offloaded(substack, monkeypatch)

    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.02)  # a real fetch waits on the network; the loop keeps serving
        if "/api/v1/archive" in request.url.path:
            return httpx.Response(200, content=json.dumps({"posts": []}).encode())
        return httpx.Response(200, content=body)

    items = await substack.fetch(_ctx(handler), {"url": "https://heavy.test/feed"})
    assert isinstance(items, list) and len(items) == 40
    assert len(calls) == 1


def _heavy_rss(items: int = 10, paragraphs: int = 320) -> bytes:
    """An NPR-shaped feed of whole articles, heavy enough to time a loop stall."""
    para = "<p>" + "word " * 60 + "<b>bold</b> &amp; more.</p>"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0"><channel>',
        "<title>Heavy RSS</title><link>https://heavy.test</link>",
    ]
    for i in range(items):
        parts.append(
            f"<item><title>Story {i}</title><link>https://heavy.test/s/{i}</link>"
            f"<guid>rss-{i}</guid><pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>"
            f"<content:encoded><![CDATA[{'<div>' + para * paragraphs + '</div>'}]]>"
            f"</content:encoded></item>"
        )
    parts.append("</channel></rss>")
    return "".join(parts).encode()


@pytest.mark.asyncio()
async def test_parsing_a_full_text_rss_feed_does_not_stall_the_event_loop(rss, monkeypatch) -> None:
    """An RSS feed that carries whole articles (NPR) is parsed off the loop like Substack's."""
    import asyncio
    import importlib

    body = _heavy_rss()
    paging = importlib.import_module(f"{rss.__name__}.paging")
    calls = _prove_offloaded(paging, monkeypatch)

    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.02)
        return httpx.Response(200, content=body)

    items = await rss.fetch(_ctx(handler), {"url": "https://heavy.test/feed"})
    assert isinstance(items, list) and len(items) == 10
    assert len(calls) == 1
