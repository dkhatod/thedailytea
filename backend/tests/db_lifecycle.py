"""Creating and dropping the disposable test databases, including the FORCE-drop wait.

Split from `db_server.py` so the lifecycle of a scratch database (CREATE/DROP, and the bounded
wait for another role's backend) has one owner without growing the test-database module.
"""

from __future__ import annotations

import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.exc import ProgrammingError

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
