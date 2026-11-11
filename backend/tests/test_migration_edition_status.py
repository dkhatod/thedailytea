"""Exercise the repair and status migrations in disposable PostgreSQL databases."""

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


#: The key the alembic subprocess reads. `conftest`'s autouse isolation fixture removes
#: SECRETS_KEY from the environment of every test, and CI has no `.env` at the repository
#: root for the subprocess to fall back on, so a test that only passes on a developer's
#: machine is exactly what happened here before this line existed. The subprocess builds
#: `Settings` to read the database URL, and `secrets_key` is required by design (§10), so a
#: disposable key is stated rather than inherited.
SUBPROCESS_SECRETS_KEY = "migration-test-only-not-a-real-secret"


def migrate(url: URL, *arguments: str) -> subprocess.CompletedProcess[str]:
    direct_url = url.render_as_string(hide_password=False)
    env = {
        **os.environ,
        "DATABASE_URL": direct_url,
        "DATABASE_DIRECT_URL": direct_url,
        "SECRETS_KEY": SUBPROCESS_SECRETS_KEY,
    }
    return subprocess.run(  # noqa: S603 - fixed executable and test-controlled arguments
        [sys.executable, "-m", "alembic", *arguments],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_repairs_ambiguous_0015_and_status_upgrade_downgrade(migration_database: URL) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "000000000015").returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE editions DROP COLUMN notes"))
    assert migrate(url, "upgrade", "head").returncode == 0
    with engine.connect() as connection:
        assert connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.columns"
                " WHERE table_name='editions' AND column_name='notes')"
            )
        ).scalar_one()
        constraint = connection.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid='editions'::regclass AND conname='editions_status_check'"
            )
        ).scalar_one()
        assert "ready" in constraint and "partial" not in constraint
    assert migrate(url, "downgrade", "000000000016").returncode == 0
    with engine.connect() as connection:
        constraint = connection.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid='editions'::regclass AND conname='editions_status_check'"
            )
        ).scalar_one()
        assert "ready" in constraint and "partial" in constraint
    assert migrate(url, "downgrade", "000000000015").returncode == 0
    with engine.connect() as connection:
        assert connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.columns"
                " WHERE table_name='editions' AND column_name='notes')"
            )
        ).scalar_one()
    engine.dispose()


def test_history_repair_does_not_convert_sources(migration_database: URL) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "000000000015").returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        user = connection.execute(
            text(
                "INSERT INTO users (username,password_hash,role)"
                " VALUES ('migration_test','x','user') RETURNING id"
            )
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO sources (user_id,plugin_id,name,config,tags,config_hash)"
                " VALUES (:u,'rss','test',CAST(:config AS jsonb),ARRAY['substack'],'test')"
            ),
            {"u": user, "config": '{"url":"https://example.com/feed"}'},
        )
    assert migrate(url, "upgrade", "head").returncode == 0
    with engine.connect() as connection:
        assert connection.execute(text("SELECT plugin_id FROM sources")).scalar_one() == "rss"
    engine.dispose()


def test_status_migration_fails_closed_on_lock_contention(migration_database: URL) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "000000000016").returncode == 0
    engine = create_engine(url)
    with engine.connect() as locker:
        locker.execute(text("LOCK TABLE editions IN ACCESS SHARE MODE"))
        result = migrate(url, "upgrade", "head")
        assert result.returncode != 0
        assert "lock timeout" in result.stderr.lower()
        locker.rollback()
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "000000000016"
        )
        constraint = connection.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid='editions'::regclass AND conname='editions_status_check'"
            )
        ).scalar_one()
        assert "partial" in constraint
    engine.dispose()


def test_upgrade_refuses_partial_editions_without_modifying_them(migration_database: URL) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "000000000016").returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        user = connection.execute(
            text(
                "INSERT INTO users (username,password_hash,role)"
                " VALUES ('migration_test','x','user') RETURNING id"
            )
        ).scalar_one()
        profile = connection.execute(
            text(
                "INSERT INTO profiles (user_id,name,schedule,layout)"
                " VALUES (:u,'Test',CAST(:schedule AS jsonb),CAST(:layout AS jsonb)) RETURNING id"
            ),
            {"u": user, "schedule": '{"schema":1}', "layout": '{"schema":1}'},
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO editions (profile_id,user_id,number,local_date,composed_at,"
                "trigger,status,frozen_layout,frozen_sources,composer_version)"
                " VALUES (:p,:u,1,CURRENT_DATE,now(),'manual','partial','{}','{}','test')"
            ),
            {"p": profile, "u": user},
        )
    result = migrate(url, "upgrade", "head")
    assert result.returncode != 0
    assert "partial" in result.stderr.lower()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT status FROM editions")).scalar_one() == "partial"
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "000000000016"
        )
    engine.dispose()
