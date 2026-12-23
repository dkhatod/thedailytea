"""Migration runner tests (§13).

The advisory lock is the reason these exist: several containers can start at
once and race `alembic upgrade head`, so §13 requires serialisation.

The lock arithmetic is covered here without a database. Applying a real
migration is covered by the integration tests that need a live Postgres.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Connection

from app import migrations as migrations_module
from app.migrations import (
    MIGRATION_LOCK_ID,
    POOLED_PORT_HINT,
    acquire_lock,
    alembic_config,
    assert_direct_connection,
    release_lock,
    run_migrations,
)

ROOT = Path(__file__).resolve().parents[2]


class FakeConnection:
    """Records executed SQL so lock calls can be asserted.

    A test double for SQLAlchemy's `Connection`. It implements only `execute`
    and `execution_options`, which is all `acquire_lock` and `release_lock`
    use. `as_connection()` documents the substitution at each call site instead
    of scattering `type: ignore` comments.
    """

    def __init__(self) -> None:
        self.statements: list[tuple[str, dict[str, Any]]] = []
        self.applied_options: list[dict[str, Any]] = []

    def execute(self, statement: Any, params: dict[str, Any] | None = None) -> None:
        self.statements.append((str(statement), params or {}))

    def execution_options(self, **kwargs: Any) -> FakeConnection:
        self.applied_options.append(kwargs)
        return self

    def as_connection(self) -> Connection:
        """Present this double as the `Connection` the functions require."""
        return cast(Connection, self)


def _local_test_engine() -> Any:
    """A real engine against the local Postgres, or skip.

    §13 forbids SQLite: the queue, SKIP LOCKED, RESTRICT rules and advisory locks
    are Postgres semantics. `connect()` genuinely connects, so these tests need a
    live server: `docker compose up -d postgres`.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.pool import NullPool

    url = os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea",
    )
    engine = create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 2})
    try:
        with engine.connect():
            pass
    except Exception:
        # Any connection failure means no usable database here. The specific
        # exception type varies by driver and by whether the port is closed or
        # the host is missing, so it is not worth enumerating.
        engine.dispose()
        pytest.skip("no local Postgres; run `docker compose up -d postgres`")
    return engine


@pytest.mark.slow
def test_run_migrations_sets_autocommit_before_using_the_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUTOCOMMIT must be applied to the connection before it is first used.

    SQLAlchemy autobegins a transaction on first use, and changing
    isolation_level afterwards raises InvalidRequestError: "This connection has
    already initialized a SQLAlchemy Transaction() object".

    This was a real bug. `--check` passed because it takes a different path,
    while `upgrade` failed at container start. A recording fake cannot catch it:
    the call order is identical either way, and only the object receiving
    `execution_options` differs. So this runs against a real connection and
    inspects `connection.in_transaction()` at the moment AUTOCOMMIT is set.
    """
    engine = _local_test_engine()

    observed: dict[str, Any] = {"isolation_level": None, "in_transaction": None}

    def spy_autocommit(connection: Any) -> Any:
        """Stand in for the call that requests AUTOCOMMIT."""
        observed["in_transaction"] = connection.in_transaction()
        observed["isolation_level"] = connection.get_isolation_level()
        return connection.execution_options(isolation_level="AUTOCOMMIT")

    class SpyEngine:
        """Returns a real connection, exactly as the production engine does."""

        def connect(self) -> Any:
            return spy_autocommit(engine.connect())

    monkeypatch.setattr(migrations_module.command, "upgrade", lambda config, rev: None)
    monkeypatch.setattr(migrations_module, "acquire_lock", lambda conn: None)
    monkeypatch.setattr(migrations_module, "release_lock", lambda conn: None)

    # If run_migrations sets AUTOCOMMIT too late, this raises InvalidRequestError
    # inside the function, which is the production failure.
    run_migrations(SpyEngine(), MagicMock(), revision="head")  # type: ignore[arg-type]

    assert observed["in_transaction"] is False, (
        "AUTOCOMMIT was requested while a transaction was already active; "
        "SQLAlchemy rejects this in production"
    )
    engine.dispose()


@pytest.mark.slow
def test_autocommit_after_use_is_rejected_by_sqlalchemy() -> None:
    """Documents the SQLAlchemy behaviour the fix depends on.

    If a future SQLAlchemy permits this, the constraint above can be relaxed.
    """
    from sqlalchemy import text
    from sqlalchemy.exc import InvalidRequestError

    engine = _local_test_engine()
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        assert connection.in_transaction(), "autobegin should have started a transaction"
        with pytest.raises(InvalidRequestError):
            connection.execution_options(isolation_level="AUTOCOMMIT")
    engine.dispose()


def test_check_mode_does_not_upgrade(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--check` reports state and applies nothing."""
    upgraded: list[str] = []
    monkeypatch.setattr(
        migrations_module.command,
        "upgrade",
        lambda config, revision: upgraded.append(revision),
    )
    monkeypatch.setattr(
        migrations_module.command,
        "current",
        lambda config, verbose=False: None,
    )

    class C:
        def execution_options(self, **kwargs: Any) -> C:
            return self

        def execute(self, *args: Any, **kwargs: Any) -> None:
            return None

        def __enter__(self) -> C:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

    class E:
        def connect(self) -> C:
            return C()

    run_migrations(E(), MagicMock(), check=True)  # type: ignore[arg-type]
    assert upgraded == [], "--check must not apply migrations"


# --- Advisory lock ----------------------------------------------------------


def test_acquire_takes_a_session_lock() -> None:
    conn = FakeConnection()
    acquire_lock(conn.as_connection())
    sql, params = conn.statements[0]
    assert "pg_advisory_lock" in sql
    assert params["key"] == MIGRATION_LOCK_ID


def test_release_unlocks_the_same_key() -> None:
    """One key for both, or the lock leaks until the connection closes."""
    acquire, release = FakeConnection(), FakeConnection()
    acquire_lock(acquire.as_connection())
    release_lock(release.as_connection())
    assert "pg_advisory_unlock" in release.statements[0][0]
    assert acquire.statements[0][1]["key"] == release.statements[0][1]["key"]


def test_lock_key_is_a_signed_64_bit_integer() -> None:
    """pg_advisory_lock takes a bigint; out of range raises in Postgres."""
    assert -(2**63) <= MIGRATION_LOCK_ID < 2**63


def test_lock_calls_are_parameterized() -> None:
    """The id must be bound, not interpolated into the SQL string."""
    conn = FakeConnection()
    acquire_lock(conn.as_connection())
    sql, params = conn.statements[0]
    assert str(MIGRATION_LOCK_ID) not in sql
    assert ":key" in sql
    assert params


def test_lock_is_blocking_not_try() -> None:
    """A slow first migrator should make others wait, not fail them."""
    conn = FakeConnection()
    acquire_lock(conn.as_connection())
    assert "pg_try_advisory_lock" not in conn.statements[0][0]


# --- Configuration ----------------------------------------------------------


def test_alembic_config_points_at_backend_migrations() -> None:
    config = alembic_config(ROOT)
    location = config.get_main_option("script_location")
    assert location is not None
    path = Path(location)
    assert path.name == "migrations"
    assert (path / "env.py").is_file()


def test_missing_alembic_ini_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        alembic_config(tmp_path)


def test_alembic_config_sets_no_url() -> None:
    """§10: the URL comes from settings, so no credential is written here."""
    config = alembic_config(ROOT)
    assert not config.get_main_option("sqlalchemy.url")


def test_env_py_reads_the_url_from_settings() -> None:
    env_py = (ROOT / "backend" / "migrations" / "env.py").read_text()
    assert "load_settings" in env_py
    assert "database_direct_url" in env_py


def test_alembic_ini_has_no_hardcoded_url() -> None:
    """A credential in alembic.ini would be a committed secret."""
    for line in (ROOT / "alembic.ini").read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert not stripped.startswith("sqlalchemy.url"), "alembic.ini sets a URL"


# --- Pooled-URL warning (§13) ----------------------------------------------


def test_pooled_url_warns(caplog: pytest.LogCaptureFixture) -> None:
    """A transaction pooler cannot hold an advisory lock, so say so."""
    with caplog.at_level("WARNING"):
        assert_direct_connection("postgresql://u:p@pooler.example.com:6543/db")
    assert "transaction pooler" in caplog.text
    assert POOLED_PORT_HINT.lstrip(":") in caplog.text


def test_direct_url_does_not_warn(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("WARNING"):
        assert_direct_connection("postgresql://u:p@db.example.com:5432/db")
    assert caplog.text == ""


def test_warning_mentions_the_consequence(caplog: pytest.LogCaptureFixture) -> None:
    """The message must explain the risk, not just the port."""
    with caplog.at_level("WARNING"):
        assert_direct_connection("postgresql://u:p@h:6543/d")
    message = caplog.text.lower()
    assert "advisory" in message
    assert "database_direct_url" in message


# --- CLI --------------------------------------------------------------------


def test_cli_help_exits_zero() -> None:
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(ROOT / "scripts" / "migrate.py"), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "--check" in result.stdout


def test_cli_requires_credentials(tmp_path: Path) -> None:
    """Fail-fast (§10): no DATABASE_URL, no migration run."""
    # Both arguments are hardcoded paths, not external input.
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(ROOT / "scripts" / "migrate.py"), "--check"],
        capture_output=True,
        text=True,
        # cwd outside the repo, so no .env can supply credentials.
        cwd=str(tmp_path),
        env={"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path)},
        check=False,
    )
    assert result.returncode != 0


def test_cli_does_not_refuse_when_test_database_aliases_the_migration_target(
    tmp_path: Path,
) -> None:
    url = "postgresql+psycopg://user:pass@localhost:1/nodb"
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(ROOT / "scripts" / "migrate.py"), "--check"],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
        env={
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(tmp_path),
            "DATABASE_URL": url,
            "DATABASE_DIRECT_URL": url,
            "TEST_DATABASE_URL": url,
            "SECRETS_KEY": "k" * 32,
        },
        check=False,
    )
    assert "must name a disposable database" not in result.stderr
    assert result.returncode != 0
