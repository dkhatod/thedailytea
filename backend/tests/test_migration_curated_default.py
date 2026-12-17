"""The curated-default migration (ADR-0088 amendment 09, step 1b).

At the parent revision (0041) the column still defaults to `legacy`
(migration 0025) even though app creation already names `curated`
explicitly (step 1). The upgrade must flip both halves together: the
server default for future raw inserts *and* every existing `legacy`
row, while curated rows stay curated. The downgrade is lossy by
design: it restores only the `legacy` server default — a row flipped
to `curated` by the upgrade cannot be told apart from a row that was
always curated, so no data flips back. That boundary is asserted
here, not just documented: after downgrade the data stays curated
while a fresh raw insert inherits `legacy` again.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.db_server import migrate, migration_database, migration_schema_templates

__all__ = ["migration_database", "migration_schema_templates"]  # imported fixtures

pytestmark = pytest.mark.slow

BEFORE = "000000000041"  # parent revision; step 1b is its child
AFTER = "000000000042"  # this migration's own revision; 0043 later drops the column

INSERT_USER = text(
    "INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'user') RETURNING id"
)
INSERT_PROFILE = text(
    "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
    " VALUES (:u, :name, '{\"schema\": 1}'::jsonb, '{\"schema\": 1}'::jsonb, :composer)"
    " RETURNING id"
)
INSERT_PROFILE_DEFAULTED = text(
    "INSERT INTO profiles (user_id, name, schedule, layout)"
    " VALUES (:u, :name, '{\"schema\": 1}'::jsonb, '{\"schema\": 1}'::jsonb) RETURNING id"
)


def server_default(engine: object) -> str:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        return connection.execute(
            text(
                "SELECT column_default FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'profiles'"
                " AND column_name = 'composer'"
            )
        ).scalar_one()


def composers(engine: object, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        rows = connection.execute(
            text("SELECT id, composer FROM profiles WHERE id = ANY(:ids)"), {"ids": ids}
        ).all()
    return {row[0]: row[1] for row in rows}


def insert_profile(connection: object, user_id: uuid.UUID, name: str, composer: str) -> uuid.UUID:
    return connection.execute(  # type: ignore[attr-defined]
        INSERT_PROFILE, {"u": user_id, "name": name, "composer": composer}
    ).scalar_one()


def insert_profile_defaulted(connection: object, user_id: uuid.UUID, name: str) -> uuid.UUID:
    return connection.execute(  # type: ignore[attr-defined]
        INSERT_PROFILE_DEFAULTED, {"u": user_id, "name": name}
    ).scalar_one()


@pytest.mark.parametrize("migration_database", [BEFORE], indirect=True)
def test_upgrade_flips_default_and_legacy_rows_then_downgrade_restores_only_the_default(
    migration_database: URL,
) -> None:
    url = migration_database
    engine = create_engine(url)
    assert "'legacy'" in server_default(engine), "parent revision still defaults to legacy"

    with engine.begin() as connection:
        user_id = connection.execute(INSERT_USER, {"u": f"u{uuid.uuid4().hex[:12]}"}).scalar_one()
        legacy_id = insert_profile(connection, user_id, "legacy-row", "legacy")
        curated_id = insert_profile(connection, user_id, "curated-row", "curated")
        defaulted_id = insert_profile_defaulted(connection, user_id, "defaulted-row")
    seeded = [legacy_id, curated_id, defaulted_id]
    assert composers(engine, seeded) == {
        legacy_id: "legacy",
        curated_id: "curated",
        defaulted_id: "legacy",  # inherited from the parent server_default
    }

    upgraded = migrate(url, "upgrade", AFTER)
    assert upgraded.returncode == 0, upgraded.stderr
    assert "'curated'" in server_default(engine), "upgrade flips the server default"
    assert composers(engine, seeded) == {
        legacy_id: "curated",
        curated_id: "curated",
        defaulted_id: "curated",
    }, "upgrade flips every legacy row; curated rows are untouched"
    with engine.begin() as connection:
        fresh_id = insert_profile_defaulted(connection, user_id, "fresh-after-upgrade")
    assert composers(engine, [fresh_id]) == {fresh_id: "curated"}, (
        "a raw insert that names no composer now inherits curated"
    )

    downgraded = migrate(url, "downgrade", BEFORE)
    assert downgraded.returncode == 0, downgraded.stderr
    assert "'legacy'" in server_default(engine), "downgrade restores the legacy default"
    assert composers(engine, [*seeded, fresh_id]) == {
        legacy_id: "curated",
        curated_id: "curated",
        defaulted_id: "curated",
        fresh_id: "curated",
    }, "lossy boundary: flipped rows stay curated — the data flip is irreversible"
    with engine.begin() as connection:
        after_downgrade_id = insert_profile_defaulted(connection, user_id, "fresh-after-downgrade")
    assert composers(engine, [after_downgrade_id]) == {after_downgrade_id: "legacy"}, (
        "only future raw inserts see the restored legacy default"
    )

    reupgraded = migrate(url, "upgrade", AFTER)
    assert reupgraded.returncode == 0, reupgraded.stderr
    assert "'curated'" in server_default(engine)
    assert composers(engine, [after_downgrade_id]) == {after_downgrade_id: "curated"}, (
        "re-upgrade flips the post-downgrade legacy row cleanly"
    )
    engine.dispose()
