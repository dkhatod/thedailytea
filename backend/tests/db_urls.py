"""The disposable test database URL: one parse, one password-preserving render.

`TEST_DATABASE_URL` names the shared database. It comes from the environment or from `.env`,
never from `Settings` and never from an implicit localhost default, so a developer's real
`DATABASE_URL` cannot change what a test touches.

SQLAlchemy's `URL.__str__` masks the password as `***`. `dsn(url)` renders the connection
string with `render_as_string(hide_password=False)`; tests must use it instead of `str(url)`.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest
from pydantic import PostgresDsn
from sqlalchemy.engine import URL, make_url

from app.db import to_sync_url

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

IDENTIFIER_LIMIT = 63
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
MISSING_TEST_DATABASE_URL = "no TEST_DATABASE_URL (set it to a disposable Postgres)"
MISSING_DATABASE_MARKER = (
    "this test reaches the test database but TEST_DATABASE_URL is unset"
    " and the test is not marked slow; set TEST_DATABASE_URL or mark the DB test slow"
)


def dsn(url: URL) -> str:
    """The connection string a driver can use: credentials intact, never masked."""
    return url.render_as_string(hide_password=False)


def parse_test_url(raw: str) -> URL:
    """Validate `raw` as a Postgres URL and return it with its password intact."""
    return make_url(to_sync_url(str(PostgresDsn(raw))))


def configured_test_url() -> str | None:
    """`TEST_DATABASE_URL` from the environment or `.env`, or `None` when unset.

    Separate from `db_url` because `pytest_configure` asks before the session starts, where a
    skip is not an answer. There is no localhost or `DATABASE_URL` fallback.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
                break
    return url or None


def sync_test_url_or_none() -> URL | None:
    """`TEST_DATABASE_URL` as a sync-driver URL, or `None` when unset."""
    raw = configured_test_url()
    return parse_test_url(raw) if raw else None


def sync_test_url() -> URL:
    """`TEST_DATABASE_URL` in sync-driver form, for `CREATE DATABASE` and Alembic.

    Skips when no test database is configured, as `db_url` does.
    """
    url = sync_test_url_or_none()
    if url is None:
        pytest.skip(MISSING_TEST_DATABASE_URL)
    return url


def slow_marked(item: object) -> bool:
    """Whether `item` carries `slow`, the one marker allowed to skip for an unset URL."""
    closest = getattr(item, "get_closest_marker", None)
    return closest is not None and closest("slow") is not None


def fixture_closure(item: object) -> frozenset[str]:
    """Every fixture `item` resolves, following each fixture's own parameter names.

    pytest already puts the closure in `item.fixturenames`; walking
    `_fixtureinfo.name2fixturedefs` as well keeps the guard honest for an item
    handed to it directly and shows the edge (`client` -> `api` -> `database`)
    rather than trusting the flat list.
    """
    info = getattr(item, "_fixtureinfo", None)
    definitions = getattr(info, "name2fixturedefs", None) or {}
    seen: set[str] = set()
    pending = list(getattr(item, "fixturenames", ()))
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        for definition in definitions.get(name) or ():
            pending.extend(getattr(definition, "argnames", ()))
    return frozenset(seen)


def require_database_marker(item: object) -> None:
    """Only the documented slow-marked DB tests may skip for an unset test database.

    A test that reaches the `database` fixture - directly, or through the fixtures
    it depends on - without the `slow` marker fails: real-PG coverage must not
    disappear silently because the environment was incomplete.
    """
    if configured_test_url() is not None or "database" not in fixture_closure(item):
        return
    if not slow_marked(item):
        pytest.fail(MISSING_DATABASE_MARKER)


def enforce_database_marker(item: object, report: Any) -> None:
    """Fail an unmarked test whose run skipped for a missing `TEST_DATABASE_URL`.

    `require_database_marker` only sees tests that depend on the `database` fixture.
    A fixture body (`app_settings`, `db_url`) or a local `client` reaches
    `sync_test_url` without that fixture edge, and must not turn a real coverage
    loss into a quiet skip: the `slow` marker is the only allowance.
    """
    if not getattr(report, "skipped", False):
        return
    if MISSING_TEST_DATABASE_URL not in str(getattr(report, "longrepr", "")):
        return
    if slow_marked(item):
        return
    report.outcome = "failed"
    report.longrepr = f"{getattr(item, 'nodeid', item)}: {MISSING_DATABASE_MARKER}"


def unmarked_database_items(items: Iterable[object]) -> list[object]:
    """Items whose fixture chain reaches `database` without the `slow` marker."""
    return [item for item in items if "database" in fixture_closure(item) and not slow_marked(item)]


def pytest_collection_modifyitems(items: list[object]) -> None:
    """Fail collection on an unmarked database test even when a test database is configured.

    CI always exports TEST_DATABASE_URL, so the runtime skip guard alone never sees a test
    that fails only on the documented no-Docker setup path.
    """
    wrong = unmarked_database_items(items)
    if wrong:
        names = ", ".join(str(getattr(item, "nodeid", item)) for item in wrong)
        raise pytest.UsageError(
            f"{len(wrong)} test(s) reach the database fixture without the `slow` marker: "
            f"{names}; mark them `slow` or remove the database dependency"
        )


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """Refuse an unmarked item whose fixture chain needs the test database."""
    require_database_marker(item)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """Apply the marker contract to whichever phase resolved the missing URL."""
    outcome = yield
    enforce_database_marker(item, outcome.get_result())


def is_local(url: URL) -> bool:
    """Whether `url` is a loopback database on this machine, ours to create databases on."""
    return url.host in LOCAL_HOSTS


def worker_database_name(base: str | None, worker: str) -> str:
    """The name of one xdist worker's copy of the test database.

    The pid keeps two runs that overlap on this machine (a gate and a full run,
    two agents) from dropping each other's databases; `worker` makes a leftover
    database name readable when a run dies. Postgres truncates identifiers past
    `IDENTIFIER_LIMIT`, so a long base name is shortened to fit.
    """
    suffix = f"_{worker}_{os.getpid()}"
    return (base or "dt_test")[: IDENTIFIER_LIMIT - len(suffix)] + suffix


def worker_url(server: URL, name: str) -> str:
    """The URL a test connects to: the database `name` on `server`."""
    return dsn(server.set(database=name))
