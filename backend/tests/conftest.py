"""Shared test configuration.

**Isolate tests from the developer's `.env`.** `Settings` has
`env_file=".env"` (§10), so without this every test picks up whatever local
configuration happens to exist. A developer's real `DATABASE_URL` then changes
test outcomes, which makes failures unreproducible in CI.

Database tests are marked `slow` and excluded from `verify-fast` (§13).
"""

from __future__ import annotations

import os
import sys
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database, event_loop_factory
from app.main import create_app
from app.plugins.host import LoadedPlugin, PluginHost
from tests.connect_support import stack as stack
from tests.db_server import (
    drop_database,
    provision_worker_database,
    worker_url,
)
from tests.feeds import REPO_ROOT, FakeWeb, purge
from tests.support import app_settings, sweep_users

# --- Each xdist worker owns its database --------------------------------------

#: The database this worker created for itself: `(server, name)`, or None.
_worker_database: tuple[URL, str] | None = None


def pytest_configure(config: pytest.Config) -> None:
    """Under xdist, point every worker at a database of its own.

    They all start on `TEST_DATABASE_URL`, so without this one worker's writes
    land in another's rows: a wildcard `DELETE FROM users`, two whole-table
    `UPDATE profiles` deadlocking, and `work_tick` claiming another worker's
    queued job. `db_server.provision_worker_database` names each failure and why
    a private database is the fix. Serial semantics are what it restores: a
    file's tests still run in order and see each other's leftovers, and nothing
    crosses a process.
    """
    global _worker_database

    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if not worker or _worker_database is not None:
        return
    _worker_database = provision_worker_database(
        worker,
        lambda reason: config.issue_config_time_warning(
            UserWarning(
                f"{worker} shares the test database instead of owning one: {reason}."
                " Parallel database tests can bleed."
            ),
            stacklevel=2,
        ),
    )
    if _worker_database is not None:
        os.environ["TEST_DATABASE_URL"] = worker_url(*_worker_database)


def pytest_unconfigure(config: pytest.Config) -> None:
    """Drop the database `pytest_configure` created for this worker."""
    global _worker_database
    if _worker_database is not None:
        drop_database(*_worker_database)
        _worker_database = None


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


@pytest.fixture(autouse=True)
def _no_live_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests have no worker, so adding a source must not wait to check it.

    The check is opted into in `test_source_check_db.py`, which runs the worker.
    """

    async def _dead(_: object) -> bool:
        return False

    monkeypatch.setattr("app.services.sources.worker_is_alive", _dead)


@pytest.fixture(autouse=True)
def _isolate_from_local_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Stop `.env` and ambient TDT_/DATABASE_* variables from reaching tests.

    `chdir` into a temporary directory means pydantic-settings finds no `.env`
    at the working directory, so each test states its own configuration
    explicitly instead of inheriting one.
    """
    # Corpus-location knobs are explicit test configuration (like
    # TEST_DATABASE_URL): a lane pointing them at an empty directory must see
    # the absence it asked for, including in subprocess probes the tests spawn.
    keep = {"TDT_CORPUS_DIR", "TDT_REFETCHED_CORPUS", "TDT_MEASURED_CORPUS"}
    for name in list(os.environ):
        if name in keep:
            continue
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


@pytest.fixture()
def page_ceiling(monkeypatch: pytest.MonkeyPatch):
    """Set the edition page ceiling for one test, whatever its default.

    Ceiling-overflow tests should state a tiny ceiling (2) and small inputs
    instead of constructing hundreds of items sized to today's default —
    the knob's default has moved before (24 -> 100) and broken every test
    that hardcoded material counts against it.

    Patching the resolver in each consumer namespace (not the env) is
    deliberate: `load_settings()` needs DATABASE_URL/SECRETS_KEY, which
    unit tests legitimately lack. A new consumer of
    `page_bounds.edition_pages_max` must be added to this list.
    """
    import app.api.v1.editions as editions_api
    import app.composition.page_check as page_check
    import app.composition.sheet as sheet
    import app.services.layouts as layouts

    def set_ceiling(pages: int) -> None:
        for module in (sheet, page_check, layouts, editions_api):
            monkeypatch.setattr(module, "edition_pages_max", lambda: pages, raising=False)

    return set_ceiling
