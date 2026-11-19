"""The disposable Postgres the tests run on, and the databases on it.

Two callers need a database of their own rather than the one shared test
database: the migration tests (they upgrade and downgrade real revisions) and
`conftest.py`'s xdist worker isolation. Both create, migrate and drop a database
here, so this module owns every `CREATE DATABASE`, every `DROP DATABASE` and the
one Alembic invocation the test suite makes.

`TEST_DATABASE_URL` names the shared database. It comes from the environment or
from `.env`, never from `Settings`, so a developer's real `DATABASE_URL` cannot
change what a test touches.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from pydantic import PostgresDsn
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError

from app.db import to_sync_url

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

#: Postgres truncates identifiers past this many bytes.
IDENTIFIER_LIMIT = 63

#: A Postgres server on this machine, which is ours to create databases on.
#: A test database on any other host belongs to someone else.
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def configured_test_url() -> str | None:
    """`TEST_DATABASE_URL` from the environment or `.env`, or `None` when unset.

    Separate from `db_url` because `pytest_configure` asks before the session
    starts, where a skip is not an answer.
    """
    # conftest chdir's into a temp directory and strips DATABASE_* to isolate
    # tests from the developer's shell. Point at the real .env.
    url = os.environ.get("TEST_DATABASE_URL")
    if not url and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
                break
    return url or None


def db_url() -> str:
    """The disposable test database (`.env`: `TEST_DATABASE_URL`).

    The value is validated as a Postgres URL. Skips when unset: a contributor
    without a database should see skips, not failures (§1).
    """
    url = configured_test_url()
    if not url:
        pytest.skip("no TEST_DATABASE_URL (set it to a disposable Postgres)")
    return str(PostgresDsn(url))


def sync_test_url() -> URL:
    """`TEST_DATABASE_URL` in sync-driver form, for `CREATE DATABASE` and Alembic.

    Skips when no test database is configured, as `db_url` does.
    """
    url = sync_test_url_or_none()
    if url is None:
        pytest.skip("no TEST_DATABASE_URL (set it to a disposable Postgres)")
    return url


def sync_test_url_or_none() -> URL | None:
    """`sync_test_url` without the skip, for `pytest_configure`."""
    raw = configured_test_url()
    return make_url(to_sync_url(raw)) if raw else None


def is_local(url: URL) -> bool:
    """Whether `url` is a database on this machine."""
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
    return server.set(database=name).render_as_string(hide_password=False)


def create_database(server: URL, name: str) -> None:
    """Create an empty database `name` on `server`, replacing any leftover.

    A leftover is a previous run that died before its teardown, so replacing it
    is the point. `name` is quoted because it is never user input: it is built
    from a uuid, a pid and a worker id.
    """
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        engine.dispose()


def drop_database(server: URL, name: str) -> None:
    """Drop `name` on `server`, disconnecting whoever is left on it."""
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        engine.dispose()


def migrate(url: URL, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Run `alembic <arguments>` against `url`, as the container start does.

    A subprocess rather than an in-process `command.upgrade`: `migrations/env.py`
    reads the URL from settings at import time, so an in-process call would have
    to mutate the environment and would be stuck with the first URL it saw.
    """
    direct_url = url.render_as_string(hide_password=False)
    # conftest strips SECRETS_KEY and CI has no `.env` to fall back on, so it is
    # stated here.
    env = {
        **os.environ,
        "DATABASE_URL": direct_url,
        "DATABASE_DIRECT_URL": direct_url,
        "SECRETS_KEY": "migration-test-only-key-32-bytes",
    }
    return subprocess.run(  # noqa: S603 - fixed executable and test-controlled arguments
        [sys.executable, "-m", "alembic", *arguments],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@contextmanager
def scratch_database(name: str) -> Iterator[URL]:
    """A freshly created, empty database called `name`, dropped afterwards.

    Skips rather than fails on a non-local server: a contributor pointing at a
    remote database has not broken anything, they just cannot create databases
    there.
    """
    server = sync_test_url()
    if not is_local(server):
        pytest.skip("database creation is restricted to local PostgreSQL")
    create_database(server, name)
    try:
        yield server.set(database=name)
    finally:
        drop_database(server, name)


def provision_worker_database(worker: str, warn: Callable[[str], None]) -> tuple[URL, str] | None:
    """Create and migrate one xdist worker's own database, and return it.

    `--dist loadfile` gives each worker a process, not a world: they all connect
    to `TEST_DATABASE_URL`, so one worker's writes land in another's rows. Three
    failures, all reproducible at base, all gone with one database per worker:

    - `test_reader_prefs` tears down with `DELETE FROM users WHERE username LIKE
      't%'`, so it deletes a session another worker minted in the same instant
      and that worker's request answers 401.
    - `test_scheduler_db`'s `park_due_profiles` runs a whole-table `UPDATE
      profiles` before every test; two of those in flight deadlock.
    - `work_tick` claims jobs with `FOR UPDATE SKIP LOCKED`, so a worker's tick
      runs another worker's queued source check with *its* fake network and
      answers `source_unreachable`.

    Serial semantics are exactly what a private database restores: a file's
    tests still run in order and still see each other's leftovers, and nothing
    crosses a process.

    Returns `(server, name)`, or None when the worker keeps the shared database:
    none is configured, it is not on this machine (not ours to create databases
    on), or this role may not create databases. `warn` receives the reason for
    the last two. A migration failure is fatal: a database that is not at head
    makes every database test meaningless, so the session stops instead.
    """
    server = sync_test_url_or_none()
    if server is None or not is_local(server):
        return None
    name = worker_database_name(server.database, worker)
    try:
        create_database(server, name)
    except OperationalError as error:
        reason = str(error.orig).splitlines()[0] if error.orig else str(error)
        warn(f"it cannot create databases on this server ({reason})")
        return None
    migrated = migrate(server.set(database=name), "upgrade", "head")
    if migrated.returncode != 0:
        drop_database(server, name)
        pytest.exit(
            f"could not migrate {worker}'s test database {name}:\n{migrated.stderr}",
            returncode=pytest.ExitCode.USAGE_ERROR,
        )
    return server, name
