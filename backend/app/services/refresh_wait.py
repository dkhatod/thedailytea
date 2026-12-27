"""Wait for source refreshes, with an optional first-edition grace period."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import cast

from app.services.ingest import IngestResult

logger = logging.getLogger("app.refresh")

type SourceTasks = set[asyncio.Task[IngestResult | None]]
type TaskWait = Callable[[SourceTasks, float], Awaitable[tuple[SourceTasks, SourceTasks]]]


async def _wait_first(tasks: SourceTasks, remaining_s: float) -> tuple[SourceTasks, SourceTasks]:
    done, pending = await asyncio.wait(
        tasks, timeout=remaining_s, return_when=asyncio.FIRST_COMPLETED
    )
    return cast(SourceTasks, done), cast(SourceTasks, pending)


async def wait_for_sources(
    tasks: list[asyncio.Task[IngestResult | None]],
    *,
    deadline_s: float,
    settle_after_s: float | None = None,
    wait: TaskWait | None = None,
) -> list[IngestResult]:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + deadline_s
    pending = set(tasks)
    results: list[IngestResult] = []
    settled = False
    waiter = wait or _wait_first
    try:
        while pending:
            done, pending = await waiter(pending, max(0.0, deadline - loop.time()))
            if not done:
                break
            for task in done:
                result = task.result()
                if result is not None:
                    results.append(result)
                    if (
                        not settled
                        and settle_after_s is not None
                        and result.status in ("ok", "partial")
                        and result.items_seen > result.items_invalid
                    ):
                        deadline = min(deadline, loop.time() + settle_after_s)
                        settled = True
    finally:
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
            logger.info("refresh: cancelled %d unfinished source(s)", len(pending))
    return results
