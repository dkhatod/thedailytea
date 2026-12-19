"""Exercise the repair and status migrations in disposable PostgreSQL databases."""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

from tests.db_server import (
    database_exists,
    migrate,
    migration_database,
    migration_schema_templates,
    migration_templates,
    schema_version,
    scratch_database,
    sync_test_url,
)

__all__ = ["migration_database", "migration_schema_templates"]  # imported fixtures

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("migration_database", ["000000000015"], indirect=True)
def test_repairs_ambiguous_0015_and_status_upgrade_downgrade(migration_database: URL) -> None:
    url = migration_database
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


@pytest.mark.parametrize("migration_database", ["000000000015"], indirect=True)
def test_history_repair_does_not_convert_sources(migration_database: URL) -> None:
    url = migration_database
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


@pytest.mark.parametrize("migration_database", ["000000000016"], indirect=True)
def test_status_migration_fails_closed_on_lock_contention(migration_database: URL) -> None:
    url = migration_database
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


@pytest.mark.parametrize("migration_database", ["000000000016"], indirect=True)
def test_upgrade_refuses_partial_editions_without_modifying_them(migration_database: URL) -> None:
    url = migration_database
    engine = create_engine(url)
    with engine.begin() as connection:
        user = connection.execute(
            text(
                "INSERT INTO users (username,password_hash,role)"
                " VALUES ('migration_test','x','user') RETURNING id"
            )
        ).scalar_one()
        # No composer named — and none can be: this seeds at revision 0016,
        # before migration 0025 adds the column. The one raw insert that
        # legitimately cannot name it (step 1b audit exception).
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


def test_prepared_schema_is_copied_not_shared_and_is_dropped() -> None:
    """Falsifier: a clone owns its rows, and each database made here is dropped."""
    server = sync_test_url()
    a_name, b_name = f"tdt_iso_a_{os.getpid()}", f"tdt_iso_b_{os.getpid()}"
    with migration_templates("falsifier") as templates:
        template = templates.get("head")
        with (
            scratch_database(a_name, template=template) as a_url,
            scratch_database(b_name, template=template) as b_url,
        ):
            assert schema_version(a_url) == schema_version(b_url) == templates.versions["head"]
            marker = uuid.uuid4().hex
            with create_engine(a_url, poolclass=NullPool).begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'user')"
                    ),
                    {"u": marker},
                )
            for url in (b_url, server.set(database=template)):
                with create_engine(url, poolclass=NullPool).connect() as connection:
                    assert (
                        connection.execute(
                            text("SELECT count(*) FROM users WHERE username = :u"),
                            {"u": marker},
                        ).scalar_one()
                        == 0
                    )
    assert not any(database_exists(server, name) for name in (a_name, b_name, template))
