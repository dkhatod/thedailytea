"""The 5,001-source Library walk stays index-bounded without planner statistics."""

from __future__ import annotations

import time
import uuid
from typing import Any

import pytest
from sqlalchemy import event, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.services.paper_library import list_library
from tests.compose_fixtures import seed_profile
from tests.db_server import migration_database as migration_database
from tests.db_urls import dsn
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COUNT = 5001
LIMIT = 100
PAGES = 51
WALK_BUDGET_MS = 5000


def _walk(node: dict[str, Any]) -> list[dict[str, Any]]:
    nodes = [node]
    for child in node.get("Plans", []):
        nodes.extend(_walk(child))
    return nodes


async def _seed(session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID) -> None:
    await session.execute(text("ALTER TABLE sources SET (autovacuum_enabled = false)"))
    await session.execute(text("ALTER TABLE paper_sources SET (autovacuum_enabled = false)"))
    tag = uuid.uuid4().hex[:8]
    await session.execute(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, enabled, config_hash, tags)"
            " SELECT :u, 'test', 'source-' || lpad(g::text, 5, '0'), '{}'::jsonb, true,"
            " :tag || '-' || g::text, CAST(ARRAY['t' || (g % 5)::text] AS text[])"
            " FROM generate_series(1, :n) g"
        ),
        {"u": user_id, "tag": tag, "n": COUNT},
    )
    await session.execute(
        text(
            "INSERT INTO paper_sources (paper_id, source_id, alias, priority, muted, user_id)"
            " SELECT :p, id, name, 3, false, :u FROM sources WHERE user_id = :u"
        ),
        {"u": user_id, "p": paper_id},
    )
    await session.commit()


async def test_5001_source_library_walk_stays_index_bounded_without_stats(
    migration_database: URL,
) -> None:
    database = Database(app_settings(database_url=dsn(migration_database)))
    try:
        async with database.session_factory() as session:
            user_id = await make_user(session, username=f"scale{uuid.uuid4().hex[:12]}")
            paper_id = await seed_profile(session, user_id=user_id)
            await _seed(session, user_id, paper_id)
            captured: list[tuple[str, dict[str, Any]]] = []

            def capture(
                _conn: Any,
                _cursor: Any,
                statement: str,
                parameters: Any,
                _context: Any,
                _executemany: Any,
            ) -> None:
                captured.append((statement, dict(parameters)))

            engine = database.engine.sync_engine
            event.listen(engine, "before_cursor_execute", capture)
            try:
                first = await list_library(
                    session,
                    user_id=user_id,
                    profile_id=paper_id,
                    all_sources=True,
                    limit=LIMIT,
                )
            finally:
                event.remove(engine, "before_cursor_execute", capture)
            assert len(first.page.items) == LIMIT
            assert first.page.total == COUNT
            page_statement, page_parameters = next(
                (sql, params) for sql, params in captured if "AS quiet" in sql
            )
            assert "count(*) OVER ()" not in page_statement
            connection = await session.connection()
            explained = await connection.exec_driver_sql(
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + page_statement,
                page_parameters,
            )
            plan = explained.scalar_one()[0]["Plan"]
            link_nodes = [
                node for node in _walk(plan) if node.get("Relation Name") == "paper_sources"
            ]
            scanned = sum(node["Actual Rows"] * node["Actual Loops"] for node in link_nodes)
            assert link_nodes
            assert scanned <= LIMIT * 2, link_nodes
            assert not any(node.get("Node Type") == "WindowAgg" for node in _walk(plan))
            assert any(node.get("Index Name") == "sources_user_name_idx" for node in _walk(plan))

            statements: list[str] = []
            per_page_sql: list[int] = []
            totals: list[int] = []

            def count(
                _conn: Any,
                _cursor: Any,
                statement: str,
                _parameters: Any,
                _context: Any,
                _executemany: Any,
            ) -> None:
                statements.append(statement)

            event.listen(engine, "before_cursor_execute", count)
            started = time.perf_counter()
            pages = 0
            items = 0
            summary_pages = 0
            next_name = ""
            next_id: uuid.UUID | None = None
            try:
                while True:
                    before = len(statements)
                    result = await list_library(
                        session,
                        user_id=user_id,
                        profile_id=paper_id,
                        all_sources=True,
                        after_name=next_name,
                        after_id=next_id,
                        limit=LIMIT,
                    )
                    per_page_sql.append(len(statements) - before)
                    totals.append(result.page.total)
                    pages += 1
                    items += len(result.page.items)
                    if result.summary is not None:
                        summary_pages += 1
                    if len(result.page.items) < LIMIT:
                        break
                    last = result.page.items[-1]
                    next_name = last.name.lower()
                    next_id = last.id
            finally:
                event.remove(engine, "before_cursor_execute", count)
            elapsed_ms = (time.perf_counter() - started) * 1000
            assert pages == PAGES
            assert items == COUNT
            assert summary_pages == 1
            assert per_page_sql == [4] + [1] * (PAGES - 1)
            assert totals == [COUNT - index * LIMIT for index in range(PAGES)]
            assert len(statements) == 54
            assert not any("count(*) OVER ()" in sql for sql in statements)
            assert not any(
                "SELECT id, name, schedule, next_compose_at FROM papers" in sql
                for sql in statements
            )
            assert elapsed_ms < WALK_BUDGET_MS, elapsed_ms
    finally:
        await database.dispose()
