"""The header-read plan's fill boundary and the wider concurrency (review followup).

The plan a run pins its allowance to must list only the addresses a sequential pass could
attempt: with more than `MAX_PICTURES` fillable pictures in one payload, a sequential pass
stops at the fill limit, so the concurrent plan must stop there too, or the ceiling pushes a
later row's address off. And the budget's concurrency is now 8 reads at once.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping
from typing import Any, cast

import pytest

from app.services.picture_headers import MAX_CONCURRENT, MAX_PICTURES, HeaderBudget, fill_changed


def png(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
    )


class Counting:
    def __init__(self, *, delay: float = 0.0) -> None:
        self.asked: list[str] = []
        self.in_flight = 0
        self.peak = 0
        self._delay = delay
        self._lock = asyncio.Lock()

    async def __call__(self, url: str) -> bytes | None:
        async with self._lock:
            self.asked.append(url)
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
        try:
            if self._delay:
                await asyncio.sleep(self._delay)
            return png(10, 10)
        finally:
            async with self._lock:
                self.in_flight -= 1


def six_picture_row(i: int) -> dict[str, object]:
    """A row with more fillable pictures than the per-item fill limit."""
    body: list[dict[str, Any]] = []
    for n in range(MAX_PICTURES + 2):
        body.append({"kind": "image", "url": f"https://example.test/r{i}_p{n}.png"})
    return {"payload": {"body": body}}


@pytest.mark.asyncio()
async def test_the_plan_stops_at_the_fill_limit_so_the_ceiling_matches_a_sequential_pass() -> None:
    rows = [six_picture_row(i) for i in range(3)]
    fetch = Counting()
    budget = HeaderBudget(fetch, max_reads=12)
    await fill_changed(cast(list[dict[str, object]], rows), budget)
    together = sorted(fetch.asked)

    control = Counting()
    control_budget = HeaderBudget(control, max_reads=12)
    for row in [six_picture_row(i) for i in range(3)]:
        await control_budget.fill(cast(Mapping[str, Any], row["payload"]))
    assert together == sorted(control.asked), "the ceiling landed on other pictures"
    assert len(together) == control_budget.stats()["reads"] == MAX_PICTURES * 3


@pytest.mark.asyncio()
async def test_a_runs_rows_spend_eight_header_reads_at_once() -> None:
    fetch = Counting(delay=0.03)
    budget = HeaderBudget(fetch, max_reads=64)
    rows: list[dict[str, object]] = [
        {"payload": {"image": {"url": f"https://example.test/{i}.png"}}} for i in range(16)
    ]
    started = time.perf_counter()
    stats = await fill_changed(cast(list[dict[str, object]], rows), budget)
    elapsed = time.perf_counter() - started
    assert stats["reads"] == 16
    assert MAX_CONCURRENT == 8
    assert fetch.peak == MAX_CONCURRENT, f"peak in flight was {fetch.peak}"
    assert elapsed < 16 * 0.03 / 2, f"sixteen 30 ms reads took {elapsed:.2f} s"


@pytest.mark.asyncio()
async def test_a_failed_header_read_promotes_the_next_picture_like_a_sequential_pass() -> None:
    """A 404 frees the fill slot: the plan then reads the picture a sequential pass would."""

    class Failing(Counting):
        async def __call__(self, url: str) -> bytes | None:
            if url.endswith("_p1.png"):
                await self._lock.acquire()
                try:
                    self.asked.append(url)
                finally:
                    self._lock.release()
                return None
            return await super().__call__(url)

    def payloads() -> list[dict[str, object]]:
        return [six_picture_row(0)]

    fetch = Failing()
    budget = HeaderBudget(fetch, max_reads=64)
    rows = payloads()
    await fill_changed(cast(list[dict[str, object]], rows), budget)

    control = Failing()
    control_budget = HeaderBudget(control, max_reads=64)
    fresh = payloads()
    fresh[0]["payload"], _ = await control_budget.fill(cast(Mapping[str, Any], fresh[0]["payload"]))
    assert sorted(fetch.asked) == sorted(control.asked)
    assert [b.get("width") for b in cast(dict[str, Any], rows[0]["payload"])["body"]] == [
        b.get("width") for b in cast(dict[str, Any], fresh[0]["payload"])["body"]
    ]
