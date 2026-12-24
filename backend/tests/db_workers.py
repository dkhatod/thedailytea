"""One disposable database per xdist worker, and the hooks that provision it.

`backend/tests/conftest.py` imports these hooks so pytest still discovers them; the state and
teardown live here with the URL helpers rather than in the fixture import list.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy.engine import URL

from tests.db_server import drop_database, provision_worker_database
from tests.db_urls import worker_url

_worker_database: tuple[URL, str] | None = None


def pytest_configure(config: pytest.Config) -> None:
    """Under xdist, point every worker at a database of its own.

    They all start on `TEST_DATABASE_URL`, so without this one worker's writes
    land in another's rows: a wildcard `DELETE FROM users`, two whole-table
    `UPDATE papers` deadlocking, and `work_tick` claiming another worker's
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
