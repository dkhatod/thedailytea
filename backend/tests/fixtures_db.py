"""The disposable test database and the sessions a test runs on it.

`database` owns a pool it disposes, `session` hands out a session that rolls
back, and `cleanup` takes the user ids a test wants swept afterwards. Split out
of `conftest.py` by subject: `conftest.py` imports these names so pytest still
discovers them without any test changing.

`sweep_user_rows` and `_no_committed_row_leaks` are a module's opt-in, so they
are imported by name rather than exported: the tracker needs a `session`, and
an autouse fixture for the whole suite would open a database connection for the
hundreds of tests that have none.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.support import app_settings, sweep_users


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    """A `Database` on the disposable test database, disposed afterwards."""
    db = Database(app_settings())
    try:
        yield db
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
    """Delete durable rows first, then the shared FK-ordered sweep."""
    if not ids:
        return
    for table in ("edition_cuts", "edition_items"):
        await session.execute(text(f"DELETE FROM {table} WHERE user_id = ANY(:ids)"), {"ids": ids})  # noqa: S608
    for statement in (
        "DELETE FROM editions WHERE user_id = ANY(:ids)",
        "DELETE FROM jobs WHERE user_id = ANY(:ids)",
    ):
        await session.execute(text(statement), {"ids": ids})
    await sweep_users(session, ids)
    await session.commit()


@pytest.fixture(autouse=True)
async def _no_committed_row_leaks(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> AsyncIterator[None]:
    """Track `make_user` in the case's own module; sweep only those ids."""
    ids: list[uuid.UUID] = []
    original = request.module.make_user

    async def tracked(*args: object, **kwargs: object) -> uuid.UUID:
        uid = await original(*args, **kwargs)
        ids.append(uid)
        return uid

    monkeypatch.setattr(request.module, "make_user", tracked)
    yield
    await sweep_user_rows(session, ids)
