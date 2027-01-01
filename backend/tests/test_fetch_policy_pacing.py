"""Safe-mode crawl pacing is serialized under concurrency (deterministic clock)."""

from __future__ import annotations

import asyncio

import httpx

from app.fetch.robots import RobotsGuardTransport


async def test_crawl_delay_paces_concurrent_requests_deterministically() -> None:
    clock = [0.0]
    starts: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 1\n")
        starts.append(clock[0])
        return httpx.Response(200, text="ok")

    async def fake_sleep(seconds: float) -> None:
        clock[0] += seconds
        await asyncio.sleep(0)

    transport = RobotsGuardTransport(
        httpx.MockTransport(handler),
        sleep=fake_sleep,
        monotonic=lambda: clock[0],
    )
    async with httpx.AsyncClient(transport=transport) as client:
        responses = await asyncio.gather(*(client.get("https://site.test/page") for _ in range(4)))
    assert [response.status_code for response in responses] == [200, 200, 200, 200]
    assert starts == [0.0, 1.0, 2.0, 3.0]
