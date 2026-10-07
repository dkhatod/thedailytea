"""Migration running, guarded by a Postgres advisory lock (§13).

§13: migrations run as a one-shot step before `api` and `worker` start. The lock
matters because several containers can start at once. Without it, two of them
racing `alembic upgrade head` can both attempt the same revision.

This module is importable and testable; `scripts/migrate.py` is the CLI over it.
"""

from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, text

logger = logging.getLogger(__name__)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

# Arbitrary but fixed. Must not collide with any other advisory lock the app
# takes. Changing it would let an old and a new migrator run concurrently.
MIGRATION_LOCK_ID = 8_165_231_907_744_112_003

# Supabase's transaction-mode pooler port. A session-level advisory lock is not
# supported there, so running migrations against it provides no protection.
POOLED_PORT_HINT = ":6543"

# Advisory-lock statements. Literal SQL with a named bind parameter: the lock id
# is a bigint passed server-side, never formatted into the statement.
ACQUIRE_LOCK_SQL = text("SELECT pg_advisory_lock(:key)")
RELEASE_LOCK_SQL = text("SELECT pg_advisory_unlock(:key)")


def alembic_config(root: Path) -> Config:
    """Build the Alembic config.

    The URL is deliberately not set here: `migrations/env.py` takes it from the
    typed settings object, so credentials stay env-only (§10).
    """
    ini = root / "alembic.ini"
    if not ini.exists():
        raise FileNotFoundError(f"missing {ini}")
    config = Config(str(ini))
    config.set_main_option("script_location", str(root / "backend" / "migrations"))
    return config


def assert_direct_connection(url: str) -> None:
    """Warn when the direct URL looks like a transaction pooler (§13).

    A warning rather than an error: a self-hosted operator may legitimately run
    a pooler on a non-standard port, and refusing to start would be worse than
    telling them the lock may not hold.
    """
    if POOLED_PORT_HINT in url:
        logger.warning(
            "DATABASE_DIRECT_URL appears to use a transaction pooler (port %s). "
            "Advisory locks do not work there, so concurrent migration runs are "
            "not serialised. Set DATABASE_DIRECT_URL to a direct or session-mode "
            "connection (%%13).",
            POOLED_PORT_HINT.lstrip(":"),
        )


def acquire_lock(connection: Connection) -> None:
    """Take a blocking session-level advisory lock.

    Blocking rather than `pg_try_advisory_lock`: a slow first migrator should
    make the others wait, not fail.

    The key is a bound parameter, never interpolated. `pg_advisory_lock` takes a
    bigint, so the value is passed server-side rather than formatted into SQL.

    The parameter is annotated with SQLAlchemy's `Connection` so the intent is
    explicit. Static SQL-injection heuristics flag any
    `<receiver>.execute(<identifier>, ...)` whose receiver they cannot prove,
    and `connection` is not in their allowlist; the annotation and the bound
    `:key` parameter are the actual guarantee here.
    """
    connection.execute(ACQUIRE_LOCK_SQL, {"key": MIGRATION_LOCK_ID})


def release_lock(connection: Connection) -> None:
    """Release the lock taken by `acquire_lock`. Same bound key."""
    connection.execute(RELEASE_LOCK_SQL, {"key": MIGRATION_LOCK_ID})


def run_migrations(
    engine: Engine,
    config: Config,
    *,
    revision: str = "head",
    check: bool = False,
) -> None:
    """Apply migrations to `revision` under the advisory lock.

    `check=True` reports the current revision and applies nothing.

    AUTOCOMMIT is requested at connect time, not afterwards. SQLAlchemy
    autobegins a transaction on first use, and changing isolation_level once a
    Transaction() exists raises InvalidRequestError.
    """
    # The advisory lock is session-scoped, and Alembic manages one transaction
    # per migration. An enclosing transaction would hold the lock past release.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        acquire_lock(connection)
        try:
            if check:
                command.current(config, verbose=True)
                return
            command.upgrade(config, revision)
        finally:
            release_lock(connection)
