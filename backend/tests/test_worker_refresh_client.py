"""Regressions found while measuring: client patch point and deadline deferral accounting."""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Any, cast

import httpx2 as httpx

from app.services import refresh_defer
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
