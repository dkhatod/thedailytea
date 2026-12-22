"""Shared test configuration.

**Isolate tests from the developer's `.env`.** `Settings` has
`env_file=".env"` (§10), so without this every test picks up whatever local
configuration happens to exist. A developer's real `DATABASE_URL` then changes
test outcomes, which makes failures unreproducible in CI.

Database tests are marked `slow` and excluded from `verify-fast` (§13).

This file is the hook wiring plus one import list. The fixtures live one subject
per module — `tests.fixtures_db`, `tests.fixtures_app`, `tests.fixtures_doubles`
and `tests.fixtures_isolation` — and pytest discovers them from *this* module's
namespace, so a new fixture belongs in one of those modules and its name in the
import list below. The xdist worker hooks live in `tests.db_workers`.
`tests/test_test_architecture.py` and `test_the_suite_can_fail.py` fail on a copy
of one of these in a test module or a nested `conftest.py`.
"""

from __future__ import annotations

import sys

import pytest

from app.db import event_loop_factory
from tests.connect_support import stack as stack
from tests.db_urls import require_database_marker
from tests.db_workers import pytest_configure, pytest_unconfigure
from tests.fixtures_app import api, client, users
from tests.fixtures_clock import pin_press_clock
from tests.fixtures_db import cleanup, database, session
from tests.fixtures_doubles import plugins, web
from tests.fixtures_isolation import _isolate_from_local_env, _no_live_worker

__all__ = [
    "_isolate_from_local_env",
    "_no_live_worker",
    "api",
    "cleanup",
    "client",
    "database",
    "pin_press_clock",
    "plugins",
    "pytest_configure",
    "pytest_unconfigure",
    "session",
    "users",
    "web",
]


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    require_database_marker(item)


if sys.platform == "win32":

    def pytest_asyncio_loop_factories(config: object, item: object) -> dict[str, object]:
        """Run async tests on a selector loop: psycopg's async mode cannot use
        Windows' default `ProactorEventLoop` (see `app.db.event_loop_factory`).

        Defined only on Windows, so CI and macOS keep pytest-asyncio's default.
        """
        return {"selector": event_loop_factory()}
