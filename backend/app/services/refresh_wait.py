"""Wait for source refreshes, with an optional first-edition grace period."""

from __future__ import annotations

import asyncio
import logging

from app.services.ingest import IngestResult

logger = logging.getLogger("app.refresh")


async def wait_for_sources(
    tasks: list[asyncio.Task[IngestResult | None]],
    *,
    deadline_s: float,
    settle_after_s: float | None = None,
) -> list[IngestResult]:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + deadline_s
    pending = set(tasks)
    results: list[IngestResult] = []
    settled = False
    try:
        while pending:
            done, pending = await asyncio.wait(
                pending,
                timeout=max(0.0, deadline - loop.time()),
                return_when=asyncio.FIRST_COMPLETED,
            )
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
