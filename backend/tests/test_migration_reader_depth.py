"""The reader-depth migration (ADR-0096 amendment 1 §3.2) on a disposable database.

The DDL is the phase: four facts join the row `item_reads` already keys, `read_at` becomes
nullable because a page seen unopened now writes a row, and three CHECKs state the invariants the
repository would otherwise have to trust. Three properties must hold on a database nobody has used:

- a row that existed before the change keeps its open, reads as depth 0, and is not a pass;
- the database itself refuses a row with no act, a depth outside 0…10000, and a depth without an
  open;
- the downgrade returns the table to "an open is a row", dropping the rows that are only a page
  seen and keeping the ones that state an open.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError

from tests.db_server import migrate, migration_database, migration_schema_templates

__all__ = ["migration_database", "migration_schema_templates"]  # imported fixtures

pytestmark = pytest.mark.slow

#: The revision before the widened record: `item_reads` is `(user, edition, item, read_at)`.
BEFORE = "000000000029"

INSERT_USER = text(
    "INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'user') RETURNING id"
)


def seed_printed_item(connection: object) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """One reader, one paper, one edition printing one item — the three keys a read row needs."""
    user_id = connection.execute(  # type: ignore[attr-defined]
        INSERT_USER, {"u": f"u{uuid.uuid4().hex[:12]}"}
    ).scalar_one()
    source_id = connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, config_hash)"
            " VALUES (:u, 'test', 'example', '{}'::jsonb, :hash) RETURNING id"
        ),
        {"u": user_id, "hash": uuid.uuid4().hex},
    ).scalar_one()
    item_id = connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO items (source_id, external_id, user_id)"
            " VALUES (:s, 'one', :u) RETURNING id"
        ),
        {"s": source_id, "u": user_id},
    ).scalar_one()
    # The seed runs at 0029 (layout/composer still exist) and at head (0043 dropped them):
    # reader-depth facts do not depend on either column.
    legacy_columns = connection.execute(  # type: ignore[attr-defined]
        text(
            "SELECT 1 FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'profiles'"
            " AND column_name = 'composer'"
        )
    ).scalar_one_or_none()
    profile_sql = (
        "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
        " VALUES (:u, 'paper', '{\"schema\": 1}'::jsonb, '{\"schema\": 1}'::jsonb, 'curated')"
        " RETURNING id"
        if legacy_columns
        else "INSERT INTO profiles (user_id, name, schedule)"
        " VALUES (:u, 'paper', '{\"schema\": 1}'::jsonb) RETURNING id"
    )
    profile_id = connection.execute(text(profile_sql), {"u": user_id}).scalar_one()
    edition_id = connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO editions (profile_id, number, local_date, composed_at, trigger, status,"
            " frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:p, 1, '2026-11-24', now(), 'manual', 'ready',"
            " '{\"schema\": 1}'::jsonb, '{}'::jsonb,"
            " 'curated/13', :u) RETURNING id"
        ),
        {"p": profile_id, "u": user_id},
    ).scalar_one()
    return user_id, edition_id, item_id


@pytest.mark.parametrize("migration_database", [BEFORE], indirect=True)
def test_an_existing_open_keeps_its_meaning_and_reads_as_depth_zero(
    migration_database: URL,
) -> None:
    url = migration_database
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id, edition_id, item_id = seed_printed_item(connection)
        # The old table wrote its own time: a row could exist with no stated act.
        connection.execute(
            text("INSERT INTO item_reads (user_id, edition_id, item_id) VALUES (:u, :e, :i)"),
            {"u": user_id, "e": edition_id, "i": item_id},
        )
    assert migrate(url, "upgrade", "head").returncode == 0
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT read_at IS NOT NULL, depth_bp, seen_at, passed_at, dismissed_at"
                " FROM item_reads WHERE user_id = :u"
            ),
            {"u": user_id},
        ).one()
    engine.dispose()
    assert row == (True, 0, None, None, None), "an old open stays an open, at depth 0, no pass"


@pytest.mark.parametrize("migration_database", ["head"], indirect=True)
def test_the_database_refuses_a_row_with_no_act_or_a_depth_without_an_open(
    migration_database: URL,
) -> None:
    url = migration_database
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id, edition_id, item_id = seed_printed_item(connection)
    values = {"u": user_id, "e": edition_id, "i": item_id}
    refused = {
        "item_reads_act_check": (
            "INSERT INTO item_reads (user_id, edition_id, item_id) VALUES (:u, :e, :i)"
        ),
        "item_reads_depth_check": (
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at, depth_bp)"
            " VALUES (:u, :e, :i, now(), 10001)"
        ),
        "item_reads_depth_open": (
            "INSERT INTO item_reads (user_id, edition_id, item_id, seen_at, depth_bp)"
            " VALUES (:u, :e, :i, now(), 500)"
        ),
    }
    for constraint, statement in refused.items():
        with pytest.raises(IntegrityError) as caught, engine.begin() as connection:
            connection.execute(text(statement), values)
        assert constraint in str(caught.value), f"{constraint} must be what refuses the row"
    with engine.begin() as connection:
        # The two rows the record exists for: a page seen unopened writes a row, and an open may
        # carry a depth. Both pass, so the CHECKs refuse only what the design refuses.
        connection.execute(
            text(
                "INSERT INTO item_reads (user_id, edition_id, item_id, seen_at)"
                " VALUES (:u, :e, :i, now())"
            ),
            values,
        )
        second = connection.execute(  # type: ignore[attr-defined]
            text(
                "INSERT INTO items (source_id, external_id, user_id)"
                " SELECT source_id, 'two', user_id FROM items WHERE id = :i RETURNING id"
            ),
            {"i": item_id},
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO item_reads (user_id, edition_id, item_id, read_at, depth_bp)"
                " VALUES (:u, :e, :i, now(), 10000)"
            ),
            {"u": user_id, "e": edition_id, "i": second},
        )
    engine.dispose()


@pytest.mark.parametrize("migration_database", ["head"], indirect=True)
def test_the_downgrade_drops_the_pass_rows_and_keeps_the_opens(migration_database: URL) -> None:
    url = migration_database
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id, edition_id, item_id = seed_printed_item(connection)
        connection.execute(
            text(
                "INSERT INTO item_reads (user_id, edition_id, item_id, read_at, depth_bp)"
                " VALUES (:u, :e, :i, now(), 9000)"
            ),
            {"u": user_id, "e": edition_id, "i": item_id},
        )
        other = connection.execute(  # type: ignore[attr-defined]
            text(
                "INSERT INTO items (source_id, external_id, user_id)"
                " SELECT source_id, 'two', user_id FROM items WHERE id = :i RETURNING id"
            ),
            {"i": item_id},
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO item_reads (user_id, edition_id, item_id, seen_at)"
                " VALUES (:u, :e, :i, now())"
            ),
            {"u": user_id, "e": edition_id, "i": other},
        )
    assert migrate(url, "downgrade", BEFORE).returncode == 0
    with engine.connect() as connection:
        columns = {
            row[0]
            for row in connection.execute(
                text(
                    "SELECT column_name FROM information_schema.columns"
                    " WHERE table_schema = 'public' AND table_name = 'item_reads'"
                )
            )
        }
        kept = connection.execute(
            text("SELECT item_id FROM item_reads WHERE user_id = :u"), {"u": user_id}
        ).all()
    engine.dispose()
    assert not {"seen_at", "passed_at", "depth_bp", "dismissed_at"} & columns
    assert [row[0] for row in kept] == [item_id], "a pass with no open cannot survive the downgrade"
