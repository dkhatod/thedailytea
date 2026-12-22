from __future__ import annotations

import uuid

import pytest
from sqlalchemy import ForeignKeyConstraint, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Base
from app.models.triggers import (
    APPEND_GUARD_TABLES,
    POINTER_UPDATE_EXCEPTIONS,
    SET_UPDATED_AT_TABLES,
    append_guard_trigger_name,
    set_updated_at_trigger_name,
)
from tests.db_server import migrate, scratch_database


def test_catalog_declares_39_tables_and_complete_trigger_inventory() -> None:
    assert len(Base.tables) == 39
    for table in SET_UPDATED_AT_TABLES:
        assert table in Base.tables
    for table in APPEND_GUARD_TABLES:
        assert table in Base.tables
    for table, columns in POINTER_UPDATE_EXCEPTIONS.items():
        assert table in APPEND_GUARD_TABLES
        assert all(column in Base.tables[table].c for column in columns)
    assert set(BOOTSTRAP_TABLES) <= set(Base.tables)


BOOTSTRAP_TABLES = (
    "users",
    "sessions",
    "papers",
    "paper_sources",
    "paper_sections",
    "sources",
    "source_state",
    "source_runs",
    "items",
    "item_versions",
    "editions",
    "edition_items",
    "edition_cuts",
    "edition_page_plans",
    "edition_plan_wire",
    "publication_requests",
    "qualifications",
    "qualification_matches",
    "item_reads",
    "read_clearings",
    "item_highlights",
    "notes",
    "note_marks",
    "note_sources",
    "note_aside_marks",
    "plugins",
    "jobs",
    "job_requests",
    "worker_heartbeat",
    "instance_settings",
    "instance_secrets",
)


@pytest.mark.slow
def test_baseline_migrates_empty_database_twice_and_downgrade_is_refused() -> None:
    with scratch_database(f"tdt_baseline_{uuid.uuid4().hex}") as url:
        first = migrate(url, "upgrade", "head")
        assert first.returncode == 0, first.stderr
        second = migrate(url, "upgrade", "head")
        assert second.returncode == 0, second.stderr
        current = migrate(url, "current")
        assert "0001_baseline" in (current.stdout + current.stderr)
        down = migrate(url, "downgrade", "base")
        assert down.returncode != 0
        assert "NotImplementedError" in (down.stdout + down.stderr)


@pytest.mark.slow
async def test_live_catalog_matches_the_core_metadata_catalog(session: AsyncSession) -> None:
    tables = {
        row[0]
        for row in await session.execute(
            text(
                "SELECT table_name FROM information_schema.tables"
                " WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                " AND table_name <> 'alembic_version'"
            )
        )
    }
    assert tables == set(Base.tables)
    for table in sorted(tables):
        live_columns = {
            row[0]
            for row in await session.execute(
                text(
                    "SELECT column_name FROM information_schema.columns"
                    " WHERE table_schema = 'public' AND table_name = :t"
                ),
                {"t": table},
            )
        }
        assert live_columns == set(Base.tables[table].c.keys()), table
    fk_rows = await session.execute(
        text(
            "SELECT c.relname, con.conname, pg_get_constraintdef(con.oid)"
            " FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'public' AND con.contype = 'f'"
        )
    )
    live_fks = {(row[0], row[1]): row[2] for row in fk_rows}
    expected_fks = {}
    for table in Base.tables.values():
        for constraint in table.constraints:
            if isinstance(constraint, ForeignKeyConstraint):
                expected_fks[(table.name, constraint.name)] = [
                    e.target_fullname for e in constraint.elements
                ]
    assert set(live_fks) == set(expected_fks)
    for key, targets in expected_fks.items():
        definition = live_fks[key]
        for target in targets:
            assert f"REFERENCES {target.split('.')[0]}" in definition
    trigger_rows = await session.execute(
        text(
            "SELECT c.relname, t.tgname FROM pg_trigger t"
            " JOIN pg_class c ON c.oid = t.tgrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE NOT t.tgisinternal AND n.nspname = 'public'"
        )
    )
    live_triggers = {(row[0], row[1]) for row in trigger_rows}
    expected_triggers = {
        (table, set_updated_at_trigger_name(table)) for table in SET_UPDATED_AT_TABLES
    } | {(table, append_guard_trigger_name(table)) for table in APPEND_GUARD_TABLES}
    assert live_triggers == expected_triggers
