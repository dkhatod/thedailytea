"""The Library summary is a first-page observation, not a per-page aggregate."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.services.paper_library import list_library
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, make_source, reader

pytestmark = pytest.mark.slow


async def test_cursor_pages_omit_the_whole_scope_summary(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    for alias in ("alpha", "beta", "gamma"):
        await make_source(session, user_id=user_id, papers=(paper_id,), alias=alias)
    await session.commit()
    path = f"/v1/papers/{paper_id}/library/sources"
    first = await client.get(path, params={"limit": 2})
    assert first.status_code == 200, first.text
    page = first.json()
    assert page["summary"]["total"] == 3
    second = await client.get(
        path,
        params={"limit": 2, "after_name": page["next_name"], "after_id": page["next_id"]},
    )
    assert second.status_code == 200, second.text
    assert second.json()["items"]
    assert second.json()["summary"] is None


async def test_summary_is_first_page_only_and_has_no_dead_bundle_aggregate(
    database: Database, client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    for alias in ("alpha", "beta", "gamma"):
        await make_source(session, user_id=user_id, papers=(paper_id,), alias=alias)
    await session.commit()
    statements: list[str] = []

    def count(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
        statements.append(statement)

    engine = database.engine.sync_engine
    event.listen(engine, "before_cursor_execute", count)
    try:
        first = await list_library(session, user_id=user_id, profile_id=paper_id, limit=1)
        first_count = len(statements)
        assert first.summary is not None
        assert first.page.total == 3
        assert not hasattr(first.summary, "by_bundle")
        assert not any("GROUP BY t ORDER BY count(*) DESC, t" in sql for sql in statements)
        assert not any("count(*) OVER ()" in sql for sql in statements)
        assert not any(
            "SELECT id, name, schedule, next_compose_at FROM papers" in sql for sql in statements
        )
        statements.clear()
        last = first.page.items[-1]
        second = await list_library(
            session,
            user_id=user_id,
            profile_id=paper_id,
            limit=1,
            after_name=last.name.lower(),
            after_id=last.id,
        )
        second_count = len(statements)
        second_sql = list(statements)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert first_count == 4, [sql[:80] for sql in statements]
    assert second.summary is None
    assert second.page.total == 2
    assert second_count == 1, [sql[:80] for sql in second_sql]
    assert "count(*) OVER ()" not in second_sql[0]
    assert "SELECT id, name, schedule, next_compose_at FROM papers" not in second_sql[0]
