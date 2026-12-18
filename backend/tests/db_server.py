"""The disposable Postgres the tests run on, and the databases on it.

Two callers need a database of their own rather than the one shared test
database: the migration tests (they upgrade and downgrade real revisions) and
`conftest.py`'s xdist worker isolation. Both create, migrate and drop a database
here, so this module owns every `CREATE DATABASE`, every `DROP DATABASE` and the
Alembic invocations the test suite makes. The migration fixtures clone a prepared
template once per revision instead of migrating every test's own empty database.

`TEST_DATABASE_URL` names the shared database. It comes from the environment or
from `.env`, never from `Settings`, so a developer's real `DATABASE_URL` cannot
change what a test touches.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import pytest
from pydantic import PostgresDsn
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import OperationalError, ProgrammingError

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
    resolved = str(PostgresDsn(url))
    # The pre-existing-database path: whoever asks for this URL is about to run
    # database tests against it, so it must prove it is at head first. Cached
    # per database (see `require_database_at_head`), so this is one SELECT per
    # session, and unit tests that never call `db_url` never pay it.
    require_database_at_head(make_url(to_sync_url(resolved)))
    return resolved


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


#: How long a drop waits for another role's backend (autovacuum) to leave a scratch database.
#: A non-superuser test role cannot FORCE-terminate another role's process (42501); a superuser
#: test role never waits. Measured under concurrent migration tests on a brew Postgres where
#: dailytea is not superuser: `permission denied to terminate process`.
DROP_WAIT_S = 15.0
DROP_POLL_S = 0.05


def _other_role_backends(engine: Engine, name: str) -> int:
    """Backends on `name` whose role is not this connection's role (autovacuum, superuser)."""
    with engine.connect() as connection:
        return int(
            connection.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = :name AND usename IS DISTINCT FROM current_user"
                ),
                {"name": name},
            ).scalar_one()
        )


def _drop_with_force(engine: Engine, name: str) -> None:
    """Drop `name`, waiting out a transient other-role backend that FORCE cannot terminate.

    `WITH (FORCE)` closes our own leftover sessions, but Postgres refuses to terminate another
    role's process: an autovacuum worker that starts on a fresh scratch database while it is
    being torn down under load raises `permission denied to terminate process`. Wait for that
    named blocker to leave — bounded, and every other failure still raises unchanged.
    """
    deadline = time.monotonic() + DROP_WAIT_S
    while True:
        try:
            with engine.connect() as connection:
                connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            return
        except ProgrammingError as error:
            if "permission denied to terminate process" not in str(error):
                raise
            while _other_role_backends(engine, name) and time.monotonic() < deadline:
                time.sleep(DROP_POLL_S)
            if time.monotonic() >= deadline:
                raise


def create_database(server: URL, name: str, template: str | None = None) -> None:
    """Create database `name` on `server`, empty or as a copy of `template`.

    Any leftover is from a previous run that died before teardown, so replacing
    it is the point. `name` is quoted because it is never user input: it is built
    from a uuid, a pid and a worker id.
    """
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    create = f'CREATE DATABASE "{name}"'
    if template:
        create += f' TEMPLATE "{template}"'
    try:
        _drop_with_force(engine, name)
        with engine.connect() as connection:
            connection.execute(text(create))
    finally:
        engine.dispose()


def drop_database(server: URL, name: str) -> None:
    """Drop `name` on `server`, disconnecting whoever is left on it."""
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    try:
        _drop_with_force(engine, name)
    finally:
        engine.dispose()


def database_exists(server: URL, name: str) -> bool:
    """Whether `name` is on `server`, for proving teardown actually happened."""
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            return (
                connection.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
                ).first()
                is not None
            )
    finally:
        engine.dispose()


def schema_version(url: URL) -> str:
    """The Alembic revision recorded in the database at `url`."""
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    finally:
        engine.dispose()


# --- The head-revision guard ---------------------------------------------------
#
# A test database that silently drifts from this checkout's Alembic head
# (observed locally: revision 048 against a code head of 041) makes database
# tests exercise a schema nobody migrated to, and the failures that follow
# point at the wrong thing. The guard below costs one `SELECT` per database
# per process plus an in-process ScriptDirectory walk (cached); the happy
# path never spawns Alembic.


class TestDatabaseDriftError(RuntimeError):
    """The test database is not at this checkout's Alembic head.

    The message names the database (never its password), the revision it is
    actually at, the expected head, and the exact remedy for that case.
    """


# The `Test` prefix makes pytest try to collect it as a test class.
TestDatabaseDriftError.__test__ = False  # type: ignore[attr-defined]

#: The remedy shared by the behind/never-migrated cases. It points Alembic at
#: the same disposable database the tests use, via the env var, from the repo
#: root (where `alembic.ini` and `.env` live).
_UPGRADE_HEAD_COMMAND = (
    'DATABASE_URL="$TEST_DATABASE_URL" DATABASE_DIRECT_URL="$TEST_DATABASE_URL" '
    "uv run alembic upgrade head"
)


@lru_cache(maxsize=1)
def _script_directory():
    """The Alembic script directory, resolved from the repo layout not the cwd."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(REPO_ROOT / "backend" / "migrations"))
    return ScriptDirectory.from_config(config)


def code_heads() -> tuple[str, ...]:
    """Every Alembic head in this checkout (exactly one, when healthy)."""
    return tuple(_script_directory().get_heads())


def known_revisions() -> frozenset[str]:
    """Every revision id this checkout's migrations know about."""
    return frozenset(revision.revision for revision in _script_directory().walk_revisions())


def code_head() -> str:
    """The single Alembic head of this checkout."""
    heads = code_heads()
    if len(heads) != 1:
        raise TestDatabaseDriftError(
            f"this checkout has {len(heads)} Alembic heads ({', '.join(heads) or 'none'});"
            " merge them into one head before running database tests"
        )
    return heads[0]


def _drift_label(url: URL) -> str:
    """Which database, without credentials: password never reaches a message."""
    where = url.host or "?"
    if url.port:
        where = f"{where}:{url.port}"
    return f'"{url.database}" on {where}'


def describe_drift(
    url: URL,
    actual: str | None,
    *,
    heads: tuple[str, ...] | None = None,
    known_revisions: frozenset[str] | None = None,
) -> str | None:
    """Why `actual` is not usable, or None when it is this checkout's head.

    Pure given `heads`/`known_revisions`, so every drift shape (behind,
    ahead of this checkout, never migrated, broken code heads) is testable
    without a database.
    """
    heads = code_heads() if heads is None else heads
    # (the parameter shadows `known_revisions()` here, hence the direct walk)
    known = (
        known_revisions
        if known_revisions is not None
        else frozenset(revision.revision for revision in _script_directory().walk_revisions())
    )
    label = _drift_label(url)
    if len(heads) != 1:
        return (
            f"test database guard: this checkout has multiple Alembic heads "
            f"({', '.join(heads)}); merge them into one head before running database tests"
        )
    head = heads[0]
    if actual == head:
        return None
    if actual is None:
        return (
            f"test database {label} has no Alembic revision (empty or never migrated), "
            f"not this checkout's head {head}; database tests would run against the "
            f"wrong schema, so the session stops here. Fix it from the repo root: "
            f"{_UPGRADE_HEAD_COMMAND} (or point TEST_DATABASE_URL at a fresh database "
            f"and run the same command)."
        )
    if actual in known:
        return (
            f"test database {label} is at Alembic revision {actual}, behind this "
            f"checkout's head {head}; database tests would run against the wrong "
            f"schema, so the session stops here. Fix it from the repo root: "
            f"{_UPGRADE_HEAD_COMMAND}."
        )
    return (
        f"test database {label} is at Alembic revision {actual}, which is ahead of "
        f"this checkout (its head is {head}) and unknown to these migrations; it was "
        f"migrated by other code, and `alembic upgrade head` cannot fix that. Check "
        f"out the code that migrated it, or recreate the disposable database fresh "
        f"and migrate it from the repo root: {_UPGRADE_HEAD_COMMAND}."
    )


def check_revision_at_head(
    url: URL,
    actual: str | None,
    *,
    heads: tuple[str, ...] | None = None,
    known_revisions: frozenset[str] | None = None,
) -> str:
    """Return the head when `actual` is at it; raise `TestDatabaseDriftError` otherwise."""
    message = describe_drift(url, actual, heads=heads, known_revisions=known_revisions)
    if message is not None:
        raise TestDatabaseDriftError(f"test database drift: {message}")
    resolved = code_heads() if heads is None else heads
    return resolved[0]


def database_revision(url: URL) -> str | None:
    """The revision recorded at `url`, or None when never migrated.

    A missing or empty `alembic_version` is drift, not an exception type the
    caller should have to know about. More than one row is likewise drift:
    the joined value matches no head and is reported as-is.
    """
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            if not inspect(connection).has_table("alembic_version"):
                return None
            rows = (
                connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
            )
    finally:
        engine.dispose()
    if len(rows) == 1:
        return rows[0]
    return ", ".join(rows) if rows else None


#: One head verdict per database per process. Successes are cached (the happy
#: path pays one SELECT per session, not one per test); failures are not, so a
#: database migrated mid-session — or fixed in another shell — is re-proved on
#: the next attempt instead of failing it forever.
_head_verdicts: dict[str, str] = {}


def require_database_at_head(url: URL) -> str:
    """Prove the database at `url` is at this checkout's Alembic head.

    Returns the head. Raises `TestDatabaseDriftError` — with the remedy — when
    the database is behind, ahead, never migrated, or unreachable. A success
    is cached per database for the process; a failure is re-proved next time.
    """
    key = url.render_as_string(hide_password=True)
    cached = _head_verdicts.get(key)
    if cached is not None:
        return cached
    try:
        head = check_revision_at_head(url, database_revision(url))
    except OperationalError as error:
        reason = str(error.orig).splitlines()[0] if error.orig else str(error)
        raise TestDatabaseDriftError(
            f"test database drift: cannot verify {_drift_label(url)} is at "
            f"head {code_head()} ({reason}); is local Postgres running and "
            "TEST_DATABASE_URL pointing at it?"
        ) from error
    _head_verdicts[key] = head
    return head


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
def scratch_database(name: str, template: str | None = None) -> Iterator[URL]:
    """A freshly created database called `name`, dropped afterwards.

    With `template`, the new database is a copy of that schema; without one it
    is empty. Skips rather than fails on a non-local server: a contributor
    pointing at a remote database has not broken anything, they just cannot
    create databases there.
    """
    server = sync_test_url()
    if not is_local(server):
        pytest.skip("database creation is restricted to local PostgreSQL")
    create_database(server, name, template)
    try:
        yield server.set(database=name)
    finally:
        drop_database(server, name)


class MigrationTemplates:
    """One migrated schema per revision, owned by one test process.

    Tests clone a template into their own database, so no test can change the
    template or another test's rows. `close` is the only teardown: no template
    outlives the process that made it.
    """

    def __init__(self, server: URL, worker: str) -> None:
        self.server = server
        self.worker = worker
        self.names: dict[str, str] = {}
        self.versions: dict[str, str] = {}

    def get(self, revision: str) -> str:
        """Return the template at `revision`, migrating it on first use."""
        name = self.names.get(revision)
        if name is None:
            name = worker_database_name(f"tdt_tpl_{revision}", self.worker)
            create_database(self.server, name)
            # Register before the migration: a failure here must still be dropped.
            self.names[revision] = name
            migrated = migrate(self.server.set(database=name), "upgrade", revision)
            if migrated.returncode != 0:
                drop_database(self.server, name)
                del self.names[revision]
                pytest.exit(
                    f"could not prepare migration template {name} at {revision}:"
                    f"\n{migrated.stderr}",
                    returncode=pytest.ExitCode.USAGE_ERROR,
                )
            migrated_url = self.server.set(database=name)
            actual = schema_version(migrated_url)
            expected = code_head() if revision == "head" else revision
            if actual != expected:
                # A template at the wrong revision would clone that wrongness
                # into every test database built from it.
                drop_database(self.server, name)
                del self.names[revision]
                detail = (
                    describe_drift(migrated_url, actual)
                    if revision == "head"
                    else f"expected {expected}, got {actual}"
                )
                pytest.exit(
                    f"could not prepare migration template {name} at {revision}: {detail}",
                    returncode=pytest.ExitCode.USAGE_ERROR,
                )
            self.versions[revision] = actual
        return name

    def close(self) -> None:
        """Drop every template this process made."""
        for name in self.names.values():
            drop_database(self.server, name)
        self.names.clear()


@contextmanager
def migration_templates(worker: str | None = None) -> Iterator[MigrationTemplates]:
    """Prepared migration schemas for one worker, dropped on exit."""
    server = sync_test_url()
    if not is_local(server):
        pytest.skip("database creation is restricted to local PostgreSQL")
    templates = MigrationTemplates(
        server, worker or os.environ.get("PYTEST_XDIST_WORKER", "master")
    )
    try:
        yield templates
    finally:
        templates.close()


#: One cache per process. Each migration test module imports the fixture below,
#: and pytest would otherwise give each module its own session-scoped copy.
_process_templates: MigrationTemplates | None = None


@pytest.fixture(scope="session")
def migration_schema_templates() -> Iterator[MigrationTemplates]:
    """The worker's prepared schemas, shared only as clone sources."""
    global _process_templates
    if _process_templates is None:
        server = sync_test_url()
        if not is_local(server):
            pytest.skip("database creation is restricted to local PostgreSQL")
        _process_templates = MigrationTemplates(
            server, os.environ.get("PYTEST_XDIST_WORKER", "master")
        )
    try:
        yield _process_templates
    finally:
        if _process_templates is not None:
            _process_templates.close()
            _process_templates = None


@pytest.fixture()
def migration_database(
    request: pytest.FixtureRequest, migration_schema_templates: MigrationTemplates
) -> Iterator[URL]:
    """A private clone at the revision named by indirect parametrization.

    Parametrize this fixture with the starting revision (`head` by default) so
    each test states the schema version its assertions begin from.
    """
    revision: str = getattr(request, "param", "head")
    template = migration_schema_templates.get(revision)
    with scratch_database(f"tdt_migration_{uuid.uuid4().hex}", template=template) as url:
        assert schema_version(url) == migration_schema_templates.versions[revision], (
            f"{revision} template was not copied into this test's database"
        )
        yield url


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
    # The fresh-database path is not trusted on the subprocess's say-so: prove
    # the revision that actually landed before any test connects to it.
    worker_url_obj = server.set(database=name)
    drift = describe_drift(worker_url_obj, schema_version(worker_url_obj))
    if drift is not None:
        drop_database(server, name)
        pytest.exit(
            f"could not migrate {worker}'s test database {name} to head: {drift}",
            returncode=pytest.ExitCode.USAGE_ERROR,
        )
    _head_verdicts[worker_url_obj.render_as_string(hide_password=True)] = code_head()
    return server, name
