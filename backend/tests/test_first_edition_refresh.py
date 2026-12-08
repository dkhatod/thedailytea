"""The first edition waits briefly for more sources after useful results arrive."""

import asyncio
import uuid

from app.services.ingest import IngestResult
from app.services.refresh_wait import wait_for_sources as _wait_for_sources


def result(status: str, seen: int) -> IngestResult:
    return IngestResult(uuid.uuid4(), status, None, seen, seen, 0)


async def test_first_edition_stops_after_grace_and_cancels_straggler() -> None:
    cancelled = asyncio.Event()

    async def slow() -> IngestResult | None:
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.set()
        return result("ok", 1)

    async def fast() -> IngestResult | None:
        return result("ok", 1)

    tasks = [asyncio.create_task(fast()), asyncio.create_task(slow())]
    results = await _wait_for_sources(tasks, deadline_s=1, settle_after_s=0.01)
    assert [r.items_seen for r in results] == [1]
    assert cancelled.is_set()


async def test_failed_or_empty_source_does_not_start_grace() -> None:
    async def empty() -> IngestResult | None:
        return result("failed", 0)

    async def useful() -> IngestResult | None:
        await asyncio.sleep(0.03)
        return result("ok", 2)

    tasks = [asyncio.create_task(empty()), asyncio.create_task(useful())]
    results = await _wait_for_sources(tasks, deadline_s=1, settle_after_s=0.01)
    assert sorted(r.items_seen for r in results) == [0, 2]
