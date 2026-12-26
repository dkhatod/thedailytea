"""The disposable test database and the sessions a test runs on it.

`database` owns a pool it disposes and purges every committed user before and
after each test: a test that commits a user also commits its papers, sources,
jobs and editions, so one case's rows never become the next case's scheduler
backlog, fair-claim starvation or fake-network registration. `session` hands
out a session that rolls back, and `cleanup` takes the user ids a test wants
swept after a test that ends its session early. Split out of `conftest.py` by
subject: `conftest.py` imports these names so pytest still discovers them
without any test changing.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.services.account_erase import erase_owned_rows
from tests.support import app_settings, sweep_users


async def _purge_all_users(db: Database) -> None:
    async with db.session_factory() as s:
        ids = list((await s.execute(text("SELECT id FROM users"))).scalars())
        if ids:
            await erase_owned_rows(s, user_ids=ids)
            await s.commit()


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    """A `Database` on the disposable test database, swept and disposed afterwards."""
    db = Database(app_settings())
    try:
        await _purge_all_users(db)
        yield db
    finally:
        try:
            await _purge_all_users(db)
        finally:
            await db.dispose()


@pytest.fixture()
async def session(database: Database) -> AsyncIterator[AsyncSession]:
    """A session on the test database, rolled back at teardown."""
    async with database.session_factory() as s:
        yield s
        await s.rollback()


@pytest.fixture()
async def cleanup(session: AsyncSession) -> AsyncIterator[list[uuid.UUID]]:
    """Collect user ids to delete after the test (the session also rolls back).

    Anything the user owns goes first: `sweep_users` knows the dependency order,
    so a test that seeds a source, an article or a note appends its user id here
    and gets a clean database without knowing that order.
    """
    ids: list[uuid.UUID] = []
    yield ids
    await sweep_users(session, ids)
    await session.commit()


async def sweep_user_rows(session: AsyncSession, ids: list[uuid.UUID]) -> None:
    if not ids:
        return
    await erase_owned_rows(session, user_ids=ids)
    await session.commit()
