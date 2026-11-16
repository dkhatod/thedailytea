"""The curated engine's migration: `curated` on the paper, and a table for page plans.

Gated path (ADR-0089 is the ADR). Three things must be true of a disposable database, not
of the developer's: the upgrade reaches the new CHECK and the new table, the CHECK refuses
an engine nobody defined, and the downgrade returns the schema to 0019 — refusing the
downgrade is only acceptable for a paper that already names the curated engine, and this
test starts from an empty database, so the downgrade runs.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import IntegrityError

from app.db import to_sync_url
from tests.support import db_url

pytestmark = pytest.mark.slow
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def migration_database() -> Iterator[URL]:
    url = make_url(to_sync_url(db_url()))
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.skip("migration database creation is restricted to local PostgreSQL")
    name = f"tdt_migration_{uuid.uuid4().hex}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))  # UUID-only identifier
    try:
        yield url.set(database=name)
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


def migrate(url: URL, *arguments: str) -> subprocess.CompletedProcess[str]:
    direct_url = url.render_as_string(hide_password=False)
    env = {
        **os.environ,
        "DATABASE_URL": direct_url,
        "DATABASE_DIRECT_URL": direct_url,
        "SECRETS_KEY": "migration-test-only-key-32-bytes",
    }
    return subprocess.run(  # noqa: S603 - fixed executable and test-controlled arguments
        [sys.executable, "-m", "alembic", *arguments],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def composer_check(engine: object) -> str:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        return connection.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid = 'profiles'::regclass AND conname = 'profiles_composer_known'"
            )
        ).scalar_one()


def page_plan_columns(engine: object) -> list[str]:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        rows = connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'edition_page_plans'"
                " ORDER BY ordinal_position"
            )
        )
        return [row[0] for row in rows]


def test_upgrade_adds_the_engine_and_the_table_then_downgrade_removes_them(
    migration_database: URL,
) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "000000000019").returncode == 0
    engine = create_engine(url)
    assert "curated" not in composer_check(engine)
    assert page_plan_columns(engine) == []

    assert migrate(url, "upgrade", "head").returncode == 0
    check = composer_check(engine)
    assert "'curated'" in check, "a paper must be able to select the curated engine"
    assert page_plan_columns(engine) == [
        "edition_id",
        "user_id",
        "frame_id",
        "schema_version",
        "page_plan",
        "created_at",
    ]

    assert migrate(url, "downgrade", "000000000019").returncode == 0
    assert "'curated'" not in composer_check(engine)
    assert page_plan_columns(engine) == []
    engine.dispose()


SCHEDULE = '{"schema": 1, "days": [1], "time": "07:00", "timezone": "UTC"}'
LAYOUT = '{"schema": 1, "sections": []}'

INSERT_PROFILE = text(
    "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
    " VALUES (:u, 'Paper', CAST(:schedule AS jsonb), CAST(:layout AS jsonb), :composer)"
)


def insert_profile(connection: object, user_id: uuid.UUID, composer: str) -> None:
    connection.execute(  # type: ignore[attr-defined]
        INSERT_PROFILE,
        {"u": user_id, "schedule": SCHEDULE, "layout": LAYOUT, "composer": composer},
    )


def test_the_check_refuses_an_engine_nobody_defined(migration_database: URL) -> None:
    """The CHECK is the gate: `curated` is known, a fourth name is not."""
    url = migration_database
    assert migrate(url, "upgrade", "head").returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id = connection.execute(
            text(
                "INSERT INTO users (username, password_hash, role)"
                " VALUES (:u, 'x', 'user') RETURNING id"
            ),
            {"u": f"u{uuid.uuid4().hex[:12]}"},
        ).scalar_one()
        for engine_name in ("legacy", "curated"):
            insert_profile(connection, user_id, engine_name)
        with pytest.raises(IntegrityError):
            insert_profile(connection, user_id, "bogus")
    engine.dispose()
