"""The run's picture-header reads: concurrency across a run's rows and the ceiling's order.

Split out of `test_picture_sizes.py` (which owns the per-item rules) because these two rules are
about a whole run's batch: the budget's four reads are spent together, and the ceiling lands on
the addresses a row-by-row pass would have read whatever order the network answers in.
Measured 2026-12-17 on the 16-source pool: peak in flight was 1 (24-36 reads, 2.0-4.3 s of one
source's run) and the arrival order decided which pictures crossed the 64-read ceiling.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

import pytest

from app.services.picture_headers import MAX_CONCURRENT, HeaderBudget, fill_changed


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
    """A fetch that answers a small PNG and records how many reads were in flight."""

    def __init__(self, *, delay: float = 0.0, answer: bytes | None = None) -> None:
        import asyncio

        self.asked: list[str] = []
        self.in_flight = 0
        self.peak = 0
        self._delay = delay
        self._answer = answer if answer is not None else png(10, 10)
        self._lock = asyncio.Lock()

    async def __call__(self, url: str) -> bytes | None:
        import asyncio

        async with self._lock:
            self.asked.append(url)
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
        try:
            if self._delay:
                await asyncio.sleep(self._delay)
            return self._answer
        finally:
            async with self._lock:
                self.in_flight -= 1


@pytest.mark.asyncio()
async def test_a_runs_allowance_goes_to_the_addresses_a_sequential_pass_would_read() -> None:
    """Rows read together spend the ceiling in row order, not in the order the network answers.

    The ceiling is per run (64 reads on a busy feed); under concurrency the pictures that cross
    it must be the ones a row-by-row pass would have reached, or which picture gains a size
    would depend on which response came back first.
    """
    import asyncio

    class Reversed(Counting):
        """A host whose later rows answer first."""

        async def __call__(self, url: str) -> bytes | None:
            row = int(url.split("/")[-1].split("_")[0].lstrip("r"))
            await asyncio.sleep(0.004 * (8 - row))
            return await super().__call__(url)

    def rows() -> list[dict[str, object]]:
        # Two pictures a row: the first picture of every row is asked for together, so the
        # second pictures race and an unpinned ceiling falls to whichever row answers first.
        return [
            {
                "payload": {
                    "image": {"url": f"https://example.test/r{i}_a.png"},
                    "body": [
                        {"kind": "paragraph", "text": "words"},
                        {"kind": "image", "url": f"https://example.test/r{i}_b.png"},
                    ],
                }
            }
            for i in range(8)
        ]

    fetch = Reversed()
    budget = HeaderBudget(fetch, max_reads=12)
    stats = await fill_changed(cast(list[dict[str, object]], rows()), budget)
    together = sorted(fetch.asked)

    control = Counting()
    control_budget = HeaderBudget(control, max_reads=12)
    for row in rows():
        await control_budget.fill(cast(Mapping[str, Any], row["payload"]))
    assert together == sorted(control.asked), "the ceiling landed on other pictures"
    assert stats["reads"] == control_budget.stats()["reads"] == 12
    assert stats["skipped"] == control_budget.stats()["skipped"] == 4
    assert together == sorted(
        [f"https://example.test/r{i}_a.png" for i in range(6)]
        + [f"https://example.test/r{i}_b.png" for i in range(6)]
    )


@pytest.mark.asyncio()
async def test_a_runs_rows_spend_the_budgets_concurrency_together() -> None:
    """The rows a run is about to insert are sized concurrently, not one after another.

    The budget asks for four reads at once and keeps one read per address; `fill_changed` used
    to await each row in turn, so a run's peak was one and a busy feed paid every range read
    in sequence (measured: 24-36 reads, 2.0-4.3 s of one source's run).
    """
    import time

    fetch = Counting(delay=0.03)
    budget = HeaderBudget(fetch, max_reads=64)
    rows: list[dict[str, object]] = [
        {"payload": {"image": {"url": f"https://example.test/{i}.png"}}} for i in range(8)
    ]
    started = time.perf_counter()
    stats = await fill_changed(cast(list[dict[str, object]], rows), budget)
    elapsed = time.perf_counter() - started
    assert stats["reads"] == 8
    assert fetch.peak == MAX_CONCURRENT, "the run never spent the budget's concurrency"
    assert elapsed < 8 * 0.03 / 2, f"eight 30 ms reads took {elapsed:.2f} s: they ran in sequence"
    # The values are the sequential pass's values: the same size on every row, same order of URLs.
    images = [cast(dict[str, Any], cast(dict[str, Any], r["payload"])["image"]) for r in rows]
    assert [image["width"] for image in images] == [10] * 8
    assert sorted(fetch.asked) == sorted(f"https://example.test/{i}.png" for i in range(8))
