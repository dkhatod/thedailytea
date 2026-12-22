"""Deadline deferral against a real Postgres (ADR-0091 am. 03 point 3).

A source cut at `deadline_s` is deferred 300 s and skipped inside that window; its uncommitted
run rolls back (one transaction per source, committed only after `run_ingest` returns) while the
defer row commits in its own session.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.refresh import refresh_profile_sources
from tests.feeds import FakeWeb
from tests.test_substack_refresh_db import _paper_with

pytestmark = pytest.mark.slow


async def test_a_source_cut_at_the_deadline_is_deferred_300s_and_skipped_next_run(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with(api, users, "slow")
    web.bodies["slow.substack.com"] = "hang"

    before = dt.datetime.now(dt.UTC)
    async with web.client() as http:
        results = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=0.5,
        )
    after = dt.datetime.now(dt.UTC)
    assert results == []
    deferred = (
        await session.execute(
            text(
                "SELECT st.next_fetch_at FROM source_state st"
                " JOIN sources s ON s.id = st.source_id"
                " WHERE s.user_id = :u AND st.next_fetch_at IS NOT NULL"
            ),
            {"u": user_id},
        )
    ).all()
    assert len(deferred) == 1, "the cut source got no next attempt"
    when = deferred[0][0]
    assert before + dt.timedelta(seconds=300) <= when <= after + dt.timedelta(seconds=300)

    web.requests.clear()
    async with web.client() as http:
        again = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=0.5,
        )
    assert again == []
    assert "slow.substack.com" not in web.requests, "the deferred source was fetched early"


async def test_a_cut_source_rolls_back_its_uncommitted_rows_and_keeps_its_deferral(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id, paper = await _paper_with(api, users, "slow")
    name_before = (
        await session.execute(text("SELECT name FROM sources WHERE user_id = :u"), {"u": user_id})
    ).scalar_one()

    async def store_then_hang(session: AsyncSession, *, source_id: uuid.UUID, **kwargs: object):
        await session.execute(
            text("UPDATE sources SET name = 'should-roll-back' WHERE id = :id"), {"id": source_id}
        )
        await asyncio.sleep(10)

    monkeypatch.setattr("app.services.refresh_batch.run_ingest", store_then_hang)
    async with web.client() as http:
        await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=0.05,
        )
    row = (
        await session.execute(
            text(
                "SELECT s.name, st.next_fetch_at FROM sources s"
                " LEFT JOIN source_state st ON st.source_id = s.id WHERE s.user_id = :u"
            ),
            {"u": user_id},
        )
    ).one()
    assert row[0] == name_before, "the cancelled source's uncommitted row stayed stored"
    assert row[1] is not None, "the deferral was not committed in its own session"
