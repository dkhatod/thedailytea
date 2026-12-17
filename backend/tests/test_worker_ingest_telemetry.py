"""Telemetry-off ingest reads no source clock; a listening recorder still gets its spans.

`worker._run_ingest` hands `JobTelemetry.source`/`source_stage` to `_fetch_one` and `_refresh`;
with no recorder they are `None` (as `JobTelemetry.sink` is), so neither wrapper reads
`time.monotonic()` for a duration nobody hears. Compose's clock test is
`test_worker_compose_telemetry.py`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services import refresh as refresh_service
from app.services import refresh_batch, worker_refresh
from app.worker import _Job, _run_ingest


async def _ingest(monkeypatch, job: _Job, recorder) -> list[float]:
    reads: list[float] = []
    clock = SimpleNamespace(monotonic=lambda: reads.append(0.0) or 0.0)
    monkeypatch.setattr(worker_refresh, "time", clock)
    monkeypatch.setattr(refresh_batch, "time", clock)
    source_id = job.source_id or uuid.uuid4()
    linked = SimpleNamespace(
        source=SimpleNamespace(id=source_id, enabled=True),
        muted=False,
        last_run_status=None,
        last_run_at=None,
    )
    repo = MagicMock(list_for_profile=AsyncMock(return_value=[linked]))
    monkeypatch.setattr(refresh_service, "SourceRepository", MagicMock(return_value=repo))
    defer = MagicMock(next_fetch_at_map=AsyncMock(return_value={}))
    monkeypatch.setattr(refresh_service, "SourceDeferRepository", MagicMock(return_value=defer))
    ok = SimpleNamespace(status="ok")
    monkeypatch.setattr("app.services.ingest.run_ingest", AsyncMock(return_value=ok))
    monkeypatch.setattr(refresh_batch, "run_ingest", AsyncMock(return_value=ok))
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    monkeypatch.setattr("app.worker.pay_owed_for_paper", AsyncMock())
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=AsyncMock())
    context.__aexit__ = AsyncMock(return_value=None)
    args = (
        MagicMock(return_value=context),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        {},
        MagicMock(),
        timedelta(),
        None,
        1,
    )
    await _run_ingest(*args, telemetry=recorder)
    return reads


async def test_run_ingest_without_telemetry_never_reads_the_source_clock(monkeypatch) -> None:
    source_id = uuid.uuid4()
    for job in (
        _Job(71, "ingest", uuid.uuid4(), "schedule", None),
        _Job(72, "ingest", uuid.uuid4(), "manual", None, source_id=source_id),
    ):
        assert await _ingest(monkeypatch, job, None) == []


async def test_run_ingest_with_telemetry_reads_the_source_clock(monkeypatch) -> None:
    job = _Job(73, "ingest", uuid.uuid4(), "manual", None, source_id=uuid.uuid4())
    recorder = MagicMock()
    assert await _ingest(monkeypatch, job, recorder) != []
    assert recorder.span.called
