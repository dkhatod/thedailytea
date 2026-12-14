"""Shared test configuration.

**Isolate tests from the developer's `.env`.** `Settings` has
`env_file=".env"` (§10), so without this every test picks up whatever local
configuration happens to exist. A developer's real `DATABASE_URL` then changes
test outcomes, which makes failures unreproducible in CI.

Database tests are marked `slow` and excluded from `verify-fast` (§13).

This file is the hooks plus one import list. The fixtures themselves live one
subject per module — `tests.fixtures_db` (the disposable database and sessions
on it), `tests.fixtures_app` (the app under test and its doubles) and
`tests.fixtures_isolation` (a test's own environment, including `page_ceiling`)
— and pytest discovers them from *this* module's namespace, so a new fixture
belongs in one of those modules and its name in the import list below.
`tests/test_test_architecture.py` and `test_the_suite_can_fail.py` fail on a copy
of one of these in a test module or a nested `conftest.py`.
"""

from __future__ import annotations

import os
import sys

import pytest
from sqlalchemy.engine import URL

from app.db import event_loop_factory
from tests.connect_support import stack as stack
from tests.db_server import (
    drop_database,
    provision_worker_database,
    worker_url,
)
from tests.fixtures_app import api, client, plugins, users, web
from tests.fixtures_db import cleanup, database, session
from tests.fixtures_isolation import (
    _isolate_from_local_env,
    _no_live_worker,
    page_ceiling,
)

__all__ = [
    "_isolate_from_local_env",
    "_no_live_worker",
    "api",
    "cleanup",
    "client",
    "database",
    "page_ceiling",
    "plugins",
    "session",
    "users",
    "web",
]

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
