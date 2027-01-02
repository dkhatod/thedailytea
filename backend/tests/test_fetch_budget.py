"""The fetch layer's per-host budget: pacing, concurrency and deferral (ADR-0091 am. 03).

The budget lives in the shared fetch layer, under the plugin: a per-host token bucket and
concurrency cap, and a deferral window set from `Retry-After` or `Cache-Control: max-age`.
A request inside a deferral window never reaches the network and never raises: it returns a
429 with `Retry-After` (the return flag the plugin reads to queue the work).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx

from app.fetch.budget import (
    HOST_BURST,
    HOST_CONCURRENCY,
    HOST_RATE_PER_S,
    BudgetTransport,
    HostBudget,
)
from thedailytea_sdk.budget import next_check_after


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


class Origin(httpx.AsyncBaseTransport):
    """A transport that records calls and answers a fixed response."""

    def __init__(self, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self.calls: list[str] = []
        self.status = status
        self.headers = headers or {}

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(str(request.url))
        return httpx.Response(self.status, headers=self.headers, content=b"body", request=request)

    async def aclose(self) -> None:
        return None


def client(origin: Origin, clock: Clock) -> httpx.AsyncClient:
    budget = HostBudget(now=clock)
    return httpx.AsyncClient(transport=BudgetTransport(origin, budget=budget))


async def test_a_host_retry_after_defers_the_next_request_without_touching_the_network() -> None:
    """Backpressure is a return flag, never an exception and never a drop."""
    clock = Clock()
    origin = Origin(headers={"Retry-After": "30"})
    async with client(origin, clock) as http:
        first = await http.get("https://news.test/a")
        assert first.status_code == 200
        deferred = await http.get("https://news.test/b")
        assert len(origin.calls) == 1, "the deferred request never reached the origin"
        assert deferred.status_code == 429
        assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
        assert deferred.headers["Retry-After"] == "30"
        clock.now += timedelta(seconds=31)
        again = await http.get("https://news.test/b")
        assert again.status_code == 200
        assert len(origin.calls) == 2


async def test_cache_control_max_age_defers_the_same_address_not_the_whole_host() -> None:
    """`max-age` is per-address freshness; `Retry-After` is the host-wide rate limit."""
    clock = Clock()
    origin = Origin(headers={"Cache-Control": "public, max-age=60"})
    async with client(origin, clock) as http:
        assert (await http.get("https://news.test/a")).status_code == 200
        fresh = await http.get("https://news.test/a")
        assert fresh.status_code == 429
        assert fresh.headers["X-Tea-Host-Budget"] == "deferred"
        other = await http.get("https://news.test/b")
        assert other.status_code == 200, "another address on the host is not deferred"
        assert len(origin.calls) == 2


async def test_a_host_spends_its_concurrency_together_not_one_request_at_a_time() -> None:
    """The concurrency cap is the budget's, and it is spent: a serial queue is not a budget."""
    peak = 0
    in_flight = 0
    lock = asyncio.Lock()

    class Slow(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            nonlocal peak, in_flight
            async with lock:
                in_flight += 1
                peak = max(peak, in_flight)
            await asyncio.sleep(0.03)
            async with lock:
                in_flight -= 1
            return httpx.Response(200, content=b"ok", request=request)

        async def aclose(self) -> None:
            return None

    clock = Clock()
    budget = HostBudget(now=clock, rate=1000.0, burst=100)
    async with httpx.AsyncClient(transport=BudgetTransport(Slow(), budget=budget)) as http:
        answers = await asyncio.gather(*(http.get(f"https://news.test/{n}") for n in range(20)))
    assert all(answer.status_code == 200 for answer in answers)
    assert peak == HOST_CONCURRENCY, f"peak in flight was {peak}, the cap is {HOST_CONCURRENCY}"
    assert HOST_CONCURRENCY >= 15, (
        "the per-host cap covers the 15 Shorts HEADs of one YouTube source in one wave"
    )


def test_the_burst_and_rate_politeness_constants_stay_put() -> None:
    """Only the concurrency went 8 -> 16; the burst and per-host rate did not move."""
    assert HOST_BURST == 8, f"burst changed: {HOST_BURST}"
    assert HOST_RATE_PER_S == 32.0, f"per-host rate changed: {HOST_RATE_PER_S}"


def test_retry_after_accepts_both_seconds_and_an_http_date() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    assert next_check_after({"retry-after": "12"}, now) == timedelta(seconds=12)
    later = now + timedelta(seconds=45)
    assert next_check_after({"retry-after": later.strftime("%a, %d %b %Y %H:%M:%S GMT")}, now) == (
        timedelta(seconds=45)
    )
    assert next_check_after({"cache-control": "no-store"}, now) is None
    assert next_check_after({"cache-control": "max-age=30"}, now) == timedelta(seconds=30)
