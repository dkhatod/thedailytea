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
from typing import Any

import pytest

from app.migrations import (
    MIGRATION_LOCK_ID,
    POOLED_PORT_HINT,
    acquire_lock,
    alembic_config,
    assert_direct_connection,
    release_lock,
)

ROOT = Path(__file__).resolve().parents[2]


class FakeConnection:
    """Records executed SQL so lock calls can be asserted."""

    def __init__(self) -> None:
        self.statements: list[tuple[str, dict[str, Any]]] = []
        self.applied_options: list[dict[str, Any]] = []

    def execute(self, statement: Any, params: dict[str, Any] | None = None) -> None:
        self.statements.append((str(statement), params or {}))

    def execution_options(self, **kwargs: Any) -> FakeConnection:
        self.applied_options.append(kwargs)
        return self


# --- Advisory lock ----------------------------------------------------------


def test_acquire_takes_a_session_lock() -> None:
    conn = FakeConnection()
    acquire_lock(conn)
    sql, params = conn.statements[0]
    assert "pg_advisory_lock" in sql
    assert params["key"] == MIGRATION_LOCK_ID


def test_release_unlocks_the_same_key() -> None:
    """One key for both, or the lock leaks until the connection closes."""
    acquire, release = FakeConnection(), FakeConnection()
    acquire_lock(acquire)
    release_lock(release)
    assert "pg_advisory_unlock" in release.statements[0][0]
    assert acquire.statements[0][1]["key"] == release.statements[0][1]["key"]


def test_lock_key_is_a_signed_64_bit_integer() -> None:
    """pg_advisory_lock takes a bigint; out of range raises in Postgres."""
    assert -(2**63) <= MIGRATION_LOCK_ID < 2**63


def test_lock_calls_are_parameterized() -> None:
    """The id must be bound, not interpolated into the SQL string."""
    conn = FakeConnection()
    acquire_lock(conn)
    sql, params = conn.statements[0]
    assert str(MIGRATION_LOCK_ID) not in sql
    assert ":key" in sql
    assert params


def test_lock_is_blocking_not_try() -> None:
    """A slow first migrator should make others wait, not fail them."""
    conn = FakeConnection()
    acquire_lock(conn)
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
