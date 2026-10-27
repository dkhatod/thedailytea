"""Shared test configuration.

**Isolate tests from the developer's `.env`.** `Settings` has
`env_file=".env"` (§10), so without this every test picks up whatever local
configuration happens to exist. A developer's real `DATABASE_URL` then changes
test outcomes, which makes failures unreproducible in CI.

Tests that need a real database are marked `slow` and excluded from
`verify-fast` (§13).
"""

from __future__ import annotations

import os
import sys
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database, event_loop_factory
from app.main import create_app
from app.plugins.host import LoadedPlugin, PluginHost
from tests.feeds import REPO_ROOT, FakeWeb, purge
from tests.support import app_settings

if sys.platform == "win32":

    def pytest_asyncio_loop_factories(config: object, item: object) -> dict[str, object]:
        """Run async tests on a selector loop: psycopg's async mode cannot use
        Windows' default `ProactorEventLoop` (see `app.db.event_loop_factory`).

        Defined only on Windows, so CI and macOS keep pytest-asyncio's default.
        """
        return {"selector": event_loop_factory()}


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


#: Removed in dependency order. `sources.user_id` and `items.user_id` do not
#: cascade from `users`, so deleting the user first violates them, and the failed
#: delete aborts the transaction — which is how a row leaks into the next run.
#: Every id is a parameter.
_SWEEP = (
    "DELETE FROM note_marks WHERE user_id = ANY(:ids)",
    "DELETE FROM note_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM notes WHERE user_id = ANY(:ids)",
    "DELETE FROM item_highlights WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


@pytest.fixture()
async def cleanup(session: AsyncSession) -> AsyncIterator[list[uuid.UUID]]:
    """Collect user ids to delete after the test (the session also rolls back).

    Anything the user owns goes first, in `_SWEEP` order. A test that seeds a
    source, an article or a note appends its user id here and gets a clean
    database without knowing the dependency order.
    """
    ids: list[uuid.UUID] = []
    yield ids
    if ids:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": ids})
    await session.commit()


@pytest.fixture(autouse=True)
def _isolate_from_local_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Stop `.env` and ambient TDT_/DATABASE_* variables from reaching tests.

    `chdir` into a temporary directory means pydantic-settings finds no `.env`
    at the working directory, so each test states its own configuration
    explicitly instead of inheriting one.
    """
    for name in list(os.environ):
        if name.startswith(("TDT_", "DATABASE_")) or name in {
            "SECRETS_KEY",
            "SIGNUP_MODE",
            "PLUGINS_DIR",
            "MODELS_DIR",
            "ENVIRONMENT",
            "TIMEZONE",
        }:
            monkeypatch.delenv(name, raising=False)

    monkeypatch.chdir(tmp_path)
    yield


# --- Feed-ingest tests (tests.feeds) -----------------------------------------


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}


@pytest.fixture()
async def api(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await app.state.engine.dispose()


@pytest.fixture()
async def users(session: AsyncSession) -> AsyncIterator[list[str]]:
    """Usernames created through the API; every row they own is purged after."""
    names: list[str] = []
    yield names
    for name in names:
        await purge(session, name)
    await session.commit()
