"""A source cut at the refresh deadline is reported `deferred` and given a next attempt.

Deadline deferral (ADR-0091 am. 03): the outcome is `deferred`, never a silent `cancelled`,
and `source_state.next_fetch_at` is written to now + `DEFER_AFTER_S` in a committed session.
"""

import asyncio
import datetime as dt
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services.refresh import refresh_profile_sources
from app.services.refresh_defer import DEFER_AFTER_S


async def test_a_source_cut_at_the_deadline_is_reported_deferred_and_deferred_300s(monkeypatch):
    source_id = uuid.uuid4()
    now = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC)
    linked = SimpleNamespace(source=SimpleNamespace(id=source_id, enabled=True), muted=False)
    written: list[tuple[uuid.UUID, dt.datetime | None]] = []

    class FakeDeferRepository:
        def __init__(self, session, *, user_id: uuid.UUID) -> None:
            self.user_id = user_id

        next_fetch_at_map = AsyncMock(return_value={})
        recent_published = AsyncMock(return_value={})

        async def set_next_fetch_at(self, one: uuid.UUID, when: dt.datetime | None) -> None:
            written.append((one, when))

    class FakeSession:
        commits = 0

        async def __aenter__(self) -> "FakeSession":
            return self

        async def __aexit__(self, *exc: object) -> None:
            return None

        async def commit(self) -> None:
            type(self).commits += 1

    repo = MagicMock()
    repo.list_for_profile = AsyncMock(return_value=[linked])
    monkeypatch.setattr("app.services.refresh.SourceRepository", MagicMock(return_value=repo))
    monkeypatch.setattr("app.services.refresh.SourceDeferRepository", FakeDeferRepository)
    monkeypatch.setattr("app.services.refresh_defer.SourceDeferRepository", FakeDeferRepository)

    async def slow(*args, **kwargs):
        await asyncio.sleep(10)

    monkeypatch.setattr("app.services.refresh_batch.run_ingest", slow)
    callback = MagicMock()
    await refresh_profile_sources(
        MagicMock(return_value=FakeSession()),
        user_id=uuid.uuid4(),
        profile_id=uuid.uuid4(),
        plugins={},
        http=MagicMock(),
        deadline_s=0.01,
        now=lambda: now,
        on_source=callback,
    )
    assert callback.call_args.args[0] == source_id
    assert callback.call_args.args[1] >= 0
    assert callback.call_args.args[2] == "deferred"
    assert written == [(source_id, now + dt.timedelta(seconds=DEFER_AFTER_S))]
    assert FakeSession.commits == 1, "the defer row was not committed"
