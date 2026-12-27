"""A dirty worker database is swept before the next test starts (the leak)."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.support import app_settings

pytestmark = pytest.mark.slow

DIRTY = text(
    "WITH u AS (INSERT INTO users (username, password_hash)"
    " VALUES ('u_leak0', 'x') RETURNING id)"
    " INSERT INTO papers (user_id, name, schedule)"
    " SELECT id, 'Leak', '{\"schema\": 1}'::jsonb FROM u"
)


@pytest.fixture()
async def dirty_worker_db() -> None:
    db = Database(app_settings())
    try:
        async with db.session_factory() as s:
            await s.execute(DIRTY)
            await s.commit()
    finally:
        await db.dispose()


async def test_a_dirty_database_is_swept_before_the_test(
    dirty_worker_db: None, session: AsyncSession
) -> None:
    row = await session.execute(
        text(
            "SELECT (SELECT count(*) FROM users WHERE username = 'u_leak0'),"
            " (SELECT count(*) FROM papers WHERE name = 'Leak')"
        )
    )
    assert tuple(row.one()) == (0, 0)
