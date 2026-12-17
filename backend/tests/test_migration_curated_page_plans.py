"""The curated engine's migration: `curated` on the paper, and a table for page plans.

Gated path (ADR-0089 is the ADR). Three things must be true of a disposable database, not
of the developer's: the upgrade reaches the new CHECK and the new table, the CHECK refuses
an engine nobody defined, and the downgrade returns the schema to 0025, the revision
before this migration — refusing the downgrade is only acceptable for a paper that
already names the curated engine, and this test starts from an empty database, so the
downgrade runs. (0025, not the 0019 this test named before the weather/curated merge
renumbered the chain in 0031: 0019 is now weather prefs on the other branch, where
`profiles_composer_known` does not exist yet — it is created by 0025.)
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.db_server import migrate, migration_database, migration_schema_templates

__all__ = ["migration_database", "migration_schema_templates"]  # imported fixtures

pytestmark = pytest.mark.slow

BEFORE = "000000000025"  # composer-engine revision, down_revision of 0026
AFTER = "000000000026"  # this migration's own revision; 0043 later drops the column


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


@pytest.mark.parametrize("migration_database", [BEFORE], indirect=True)
def test_upgrade_adds_the_engine_and_the_table_then_downgrade_removes_them(
    migration_database: URL,
) -> None:
    url = migration_database
    engine = create_engine(url)
    assert "curated" not in composer_check(engine)
    assert page_plan_columns(engine) == []

    assert migrate(url, "upgrade", AFTER).returncode == 0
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

    assert migrate(url, "downgrade", BEFORE).returncode == 0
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


@pytest.mark.parametrize("migration_database", ["head"], indirect=True)
def test_at_head_the_engine_column_and_its_check_are_gone(migration_database: URL) -> None:
    """0043 (ADR-0088 am.38) drops the flag this CHECK guarded."""
    engine = create_engine(migration_database)
    with engine.connect() as connection:
        columns = connection.execute(
            text(
                "SELECT count(*) FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'profiles'"
                " AND column_name = 'composer'"
            )
        ).scalar_one()
        checks = connection.execute(
            text(
                "SELECT count(*) FROM pg_constraint"
                " WHERE conname = 'profiles_composer_known'"
            )
        ).scalar_one()
    assert columns == 0 and checks == 0
    engine.dispose()
