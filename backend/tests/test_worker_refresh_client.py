"""Regressions found while measuring: client patch point and deadline deferral accounting."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import httpx

from app.services import refresh_batch, refresh_defer
from app.services.ingest_result import IngestResult
from app.services.worker_refresh import _fetch_client


async def test_the_fetch_client_resolves_build_client_at_call_time(monkeypatch) -> None:
    """A probe or test patches `app.fetch.build_client`; a module-bound import bypassed it."""
    import app.fetch as fetch_mod

    sentinel = httpx.AsyncClient()
    called = {"n": 0}

    def fake(**_: Any) -> httpx.AsyncClient:
        called["n"] += 1
        return sentinel

    monkeypatch.setattr(fetch_mod, "build_client", fake)
    async with _fetch_client(None) as client:
        assert client is sentinel
    assert called["n"] == 1
    await sentinel.aclose()


@dataclass
class _Source:
    id: uuid.UUID
    enabled: bool = True


@dataclass
class _Linked:
    source: _Source
    muted: bool = False
    last_run_status: str | None = None
    last_run_at: dt.datetime | None = None


def test_a_source_inside_its_deferral_window_is_not_due() -> None:
    now = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
    live, deferred = uuid.uuid4(), uuid.uuid4()
    linked = [_Linked(_Source(live)), _Linked(_Source(deferred))]
    due = refresh_defer.due_source_ids(
        cast(Any, linked),
        None,
        now=now,
        not_before={deferred: now + dt.timedelta(seconds=60)},
    )
    assert due == [live]


class _BatchSession:
    async def __aenter__(self) -> _BatchSession:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


async def _run_batch(
    monkeypatch: Any, ingest: Callable[..., Any], count: int, *, deadline_s: float = 5.0
) -> tuple[list[IngestResult], list[uuid.UUID]]:
    monkeypatch.setattr(refresh_batch, "run_ingest", ingest)
    return await refresh_batch.run_batch(
        cast(Any, _BatchSession),
        user_id=uuid.uuid4(),
        source_ids=[uuid.uuid4() for _ in range(count)],
        plugins={},
        http=cast(Any, None),
        deadline_s=deadline_s,
        settle_after_s=None,
        now=lambda: dt.datetime.now(dt.UTC),
        secrets_key=None,
        render=None,
        provider_apps=None,
        on_source=None,
        on_stage=None,
        fence=None,
    )


async def test_refresh_batch_bounds_concurrent_sources(monkeypatch: Any) -> None:
    active = 0
    peak = 0

    async def ingest(_session: Any, *, source_id: uuid.UUID, **_: Any) -> IngestResult:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.01)
            return IngestResult(source_id, "ok", None, 1, 1, 0)
        finally:
            active -= 1

    results, deferred = await _run_batch(monkeypatch, ingest, 24)
    assert len(results) == 24
    assert deferred == []
    assert 1 < peak <= refresh_batch.REFRESH_SOURCE_CONCURRENCY


async def test_refresh_batch_defers_every_unfinished_source_including_queued(
    monkeypatch: Any,
) -> None:
    hang = asyncio.Event()
    finished: list[uuid.UUID] = []

    async def ingest(_session: Any, *, source_id: uuid.UUID, **_: Any) -> IngestResult:
        if len(finished) < 2:
            finished.append(source_id)
            return IngestResult(source_id, "ok", None, 1, 1, 0)
        await hang.wait()
        return IngestResult(source_id, "ok", None, 1, 1, 0)

    results, deferred = await _run_batch(monkeypatch, ingest, 12, deadline_s=0.05)
    assert len(results) == 2
    assert len(deferred) == 10
    assert len(set(deferred)) == len(deferred)
    assert set(deferred).isdisjoint({result.source_id for result in results})


async def test_the_deadline_cut_writes_a_next_attempt_for_each_source(monkeypatch) -> None:
    recorded: list[tuple[uuid.UUID, dt.datetime]] = []

    class FakeRepo:
        def __init__(self, session: Any, *, user_id: uuid.UUID) -> None:
            self.user_id = user_id

        async def set_next_fetch_at(self, source_id: uuid.UUID, when: dt.datetime | None) -> None:
            assert when is not None
            recorded.append((source_id, when))

        async def recent_published(
            self, source_ids: list[uuid.UUID], *, limit: int = 50
        ) -> dict[uuid.UUID, list[dt.datetime]]:
            return {sid: [] for sid in source_ids}

    class FakeSession:
        async def __aenter__(self) -> FakeSession:
            return self

        async def __aexit__(self, *exc: object) -> None:
            return None

        async def commit(self) -> None:
            return None

    monkeypatch.setattr(refresh_defer, "SourceDeferRepository", FakeRepo)
    now = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
    source_id = uuid.uuid4()
    await refresh_defer.record_deferrals(
        cast(Any, lambda: FakeSession()),
        user_id=uuid.uuid4(),
        source_ids=[source_id],
        now=now,
    )
    assert recorded == [(source_id, now + dt.timedelta(seconds=refresh_defer.DEFER_AFTER_S))]
