"""The disposable test database URL: one parse, one password-preserving render.

`TEST_DATABASE_URL` names the shared database. It comes from the environment or from `.env`,
never from `Settings` and never from an implicit localhost default, so a developer's real
`DATABASE_URL` cannot change what a test touches.

SQLAlchemy's `URL.__str__` masks the password as `***`. `dsn(url)` renders the connection
string with `render_as_string(hide_password=False)`; tests must use it instead of `str(url)`.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from pydantic import PostgresDsn
from sqlalchemy.engine import URL, make_url

from app.db import to_sync_url

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

IDENTIFIER_LIMIT = 63
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
MISSING_TEST_DATABASE_URL = "no TEST_DATABASE_URL (set it to a disposable Postgres)"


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


def require_database_marker(item: object) -> None:
    """Only the documented slow-marked DB tests may skip for an unset test database.

    A test that reaches the `database` fixture without the `slow` marker fails: real-PG
    coverage must not disappear silently because the environment was incomplete.
    """
    fixturenames = getattr(item, "fixturenames", ())
    if "database" not in fixturenames or configured_test_url() is not None:
        return
    closest = getattr(item, "get_closest_marker", None)
    if closest is None or closest("slow") is None:
        pytest.fail(
            "this test reaches the test database but TEST_DATABASE_URL is unset"
            " and the test is not marked slow; set TEST_DATABASE_URL or mark the DB test slow"
        )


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
