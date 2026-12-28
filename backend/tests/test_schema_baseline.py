from __future__ import annotations

import re
import uuid

import pytest
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Identity, UniqueConstraint, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.schema import DefaultClause

from app.models import Base
from app.models.triggers import (
    APPEND_GUARD_TABLES,
    POINTER_UPDATE_EXCEPTIONS,
    SET_UPDATED_AT_TABLES,
    append_guard_trigger_name,
    set_updated_at_trigger_name,
)
from tests.db_server import migrate, scratch_database


def test_catalog_declares_43_tables_and_complete_trigger_inventory() -> None:
    assert len(Base.tables) == 43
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
    "edition_pictures",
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


_CAST = re.compile(r"::[A-Za-z_][A-Za-z0-9_]*(?:\[\])?")


def _lower_outside_quotes(sql: str) -> str:
    parts = re.split(r"('(?:[^']|'')*')", sql)
    return "".join(part if index % 2 else part.lower() for index, part in enumerate(parts))


def _normalize_sql(sql: str) -> str:
    normalized = _CAST.sub("", _lower_outside_quotes(sql))
    normalized = re.sub(
        r"=\s*any\s*\(\s*array\s*\[(.*?)\]\s*\)", r"in (\1)", normalized, flags=re.S
    )
    normalized = re.sub(
        r"([a-z_][a-z0-9_.]*(?:\([^)]*\))?)\s+between\s+([^\s]+)\s+and\s+([^\s)]+)",
        lambda match: (
            f"{match.group(1)} >= {match.group(2)} and {match.group(1)} <= {match.group(3)}"
        ),
        normalized,
    )
    normalized = re.sub(r"'(-?\d+(?:\.\d+)?)'", r"\1", normalized)
    parts = re.split(r"('(?:[^']|'')*')", normalized)
    cleaned = []
    for index, part in enumerate(parts):
        if index % 2:
            literal = part
            if literal.startswith("'$"):
                literal = literal.replace('"', "").replace("(", "").replace(")", "")
            cleaned.append(re.sub(r"\s+", "", literal))
        else:
            cleaned.append(re.sub(r"[\s()]+", "", part.replace('"', "")))
    return "".join(cleaned)


def _split_top_level(expression: str) -> list[str]:
    parts: list[str] = []
    current = ""
    depth = 0
    quoted = False
    for char in expression:
        if char == "'":
            quoted = not quoted
        if not quoted:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == "," and depth == 0:
                parts.append(current)
                current = ""
                continue
        current += char
    parts.append(current)
    return parts


def _normalize_index_expression(expression: str, table: str) -> str:
    cleaned = re.sub(rf"\b{re.escape(table)}\.", "", expression.replace('"', ""))
    return re.sub(r"\s+", "", _CAST.sub("", cleaned).lower())


def _normalize_delete(expression: str | None) -> str:
    return re.sub(r"\s+", " ", (expression or "NO ACTION").strip().upper())


@pytest.mark.slow
async def test_live_columns_match_types_nullability_defaults_and_identity(
    session: AsyncSession,
) -> None:
    rows = await session.execute(
        text(
            "SELECT c.table_name, c.column_name, c.is_nullable, c.column_default,"
            " c.is_generated, c.generation_expression,"
            " format_type(a.atttypid, a.atttypmod), c.is_identity"
            " FROM information_schema.columns c"
            " JOIN pg_attribute a ON a.attrelid = ('public.' || c.table_name)::regclass"
            " AND a.attname = c.column_name"
            " WHERE c.table_schema = 'public' AND c.table_name <> 'alembic_version'"
        )
    )
    live = {(row[0], row[1]): row[2:] for row in rows}
    expected_columns = {
        (table, column.name) for table in Base.tables for column in Base.tables[table].columns
    }
    assert set(live) == expected_columns
    dialect = postgresql.dialect()
    for table in sorted(Base.tables):
        for column in Base.tables[table].columns:
            key = (table, column.name)
            nullable, default, generated, generation, live_type, identity = live[key]
            assert (nullable == "YES") == bool(column.nullable), key
            expected_type = re.sub(r"\s+", "", column.type.compile(dialect=dialect)).upper()
            assert re.sub(r"\s+", "", live_type).upper() == expected_type, key
            assert (identity == "YES") == (column.identity is not None), key
            if column.computed is not None:
                assert generated == "ALWAYS", key
                assert _normalize_sql(generation) == _normalize_sql(str(column.computed.sqltext)), (
                    key
                )
                assert default is None, key
            elif column.identity is not None or isinstance(column.server_default, Identity):
                assert default is None, key
            elif isinstance(column.server_default, DefaultClause):
                argument = column.server_default.arg
                expected_default = (
                    str(argument.compile(dialect=dialect))
                    if hasattr(argument, "compile")
                    else str(argument)
                )
                assert _normalize_sql(default or "") == _normalize_sql(expected_default), key
            elif column.server_default is not None:
                raise AssertionError(f"unsupported server default for {key}")
            else:
                assert default is None, key


@pytest.mark.slow
async def test_live_checks_indexes_and_constraints_match_metadata(session: AsyncSession) -> None:
    check_rows = await session.execute(
        text(
            "SELECT c.relname, con.conname, pg_get_constraintdef(con.oid)"
            " FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'public' AND con.contype = 'c'"
        )
    )
    live_checks = {}
    for table, name, definition in check_rows:
        match = re.match(r"CHECK \((.*)\)$", definition, re.S)
        assert match is not None, definition
        live_checks[(table, name)] = _normalize_sql(match.group(1))
    expected_checks = {
        (table, constraint.name): _normalize_sql(str(constraint.sqltext))
        for table in Base.tables
        for constraint in Base.tables[table].constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert set(live_checks) == set(expected_checks)
    for key, expression in expected_checks.items():
        assert live_checks[key] == expression, key

    index_rows = await session.execute(
        text(
            "SELECT tablename, indexname, indexdef FROM pg_indexes"
            " WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
        )
    )

    def split_opclass(item: str) -> tuple[str, str]:
        match = re.match(r"^(.*?)\s+([a-z_][a-z0-9_]*_ops)$", item.strip())
        if match is None:
            return item, ""
        return match.group(1), match.group(2)

    live_indexes = {}
    for table, name, definition in index_rows:
        match = re.match(r"CREATE (UNIQUE )?INDEX \S+ ON public\.\S+ USING ([a-z]+) ", definition)
        assert match is not None, definition
        method = match.group(2)
        rest = definition.split(f" USING {method} ", 1)[1]
        if " WHERE " in rest:
            columns_part, where = rest.split(" WHERE ", 1)
        else:
            columns_part, where = rest, ""
        columns = []
        ops = []
        for item in _split_top_level(columns_part.strip()[1:-1]):
            expression, opclass = split_opclass(item)
            columns.append(_normalize_index_expression(expression, table))
            ops.append(opclass)
        live_indexes[(table, name)] = (
            bool(match.group(1)),
            method,
            tuple(columns),
            tuple(ops),
            _normalize_sql(where) if where else "",
        )
    constraint_indexes = set()
    expected_indexes = {}
    for table in Base.tables:
        primary = Base.tables[table].primary_key
        constraint_indexes.add((table, primary.name or f"{table}_pkey"))
        for constraint in Base.tables[table].constraints:
            if isinstance(constraint, UniqueConstraint):
                assert constraint.name is not None
                constraint_indexes.add((table, constraint.name))
        for index in Base.tables[table].indexes:
            where = index.dialect_kwargs.get("postgresql_where")
            ops_map = index.dialect_kwargs.get("postgresql_ops") or {}
            expressions = []
            ops = []
            for expression in index.expressions:
                normalized = _normalize_index_expression(str(expression), table)
                expressions.append(normalized)
                ops.append(str(ops_map.get(normalized, "")))
            expected_indexes[(table, index.name)] = (
                bool(index.unique),
                str(index.dialect_kwargs.get("postgresql_using") or "btree"),
                tuple(expressions),
                tuple(ops),
                _normalize_sql(str(where)) if where is not None else "",
            )
    assert set(live_indexes) - constraint_indexes == set(expected_indexes)
    for key, expression in expected_indexes.items():
        assert live_indexes[key] == expression, key

    constraint_rows = await session.execute(
        text(
            "SELECT c.relname, con.conname, con.contype, pg_get_constraintdef(con.oid)"
            " FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'public' AND c.relname <> 'alembic_version'"
            " AND con.contype IN ('p', 'u')"
        )
    )
    live_constraints = {}
    for table, name, kind, definition in constraint_rows:
        match = re.match(r"^(?:PRIMARY KEY|UNIQUE) \((.*)\)$", definition)
        assert match is not None, definition
        live_constraints[(table, name)] = (
            kind,
            tuple(part.strip().strip('"') for part in match.group(1).split(", ")),
        )
    expected_constraints = {}
    for table in Base.tables:
        primary = Base.tables[table].primary_key
        expected_constraints[(table, primary.name or f"{table}_pkey")] = (
            "p",
            tuple(column.name for column in primary.columns),
        )
        for constraint in Base.tables[table].constraints:
            if isinstance(constraint, UniqueConstraint):
                assert constraint.name is not None
                expected_constraints[(table, constraint.name)] = (
                    "u",
                    tuple(column.name for column in constraint.columns),
                )
    assert live_constraints == expected_constraints


@pytest.mark.slow
async def test_live_foreign_keys_match_columns_targets_and_delete_actions(
    session: AsyncSession,
) -> None:
    rows = await session.execute(
        text(
            "SELECT c.relname, con.conname, pg_get_constraintdef(con.oid)"
            " FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'public' AND con.contype = 'f'"
        )
    )
    live = {(table, name): definition for table, name, definition in rows}
    expected = {
        (table, constraint.name): constraint
        for table in Base.tables
        for constraint in Base.tables[table].constraints
        if isinstance(constraint, ForeignKeyConstraint)
    }
    assert set(live) == set(expected)
    for key, constraint in expected.items():
        definition = live[key]
        match = re.match(
            r"FOREIGN KEY \((?P<local>[^)]+)\) REFERENCES (?P<target>[^(]+)"
            r"\((?P<remote>[^)]+)\)(?: ON DELETE (?P<delete>.+?))?"
            r"(?:(?: DEFERRABLE INITIALLY DEFERRED)|(?: NOT DEFERRABLE))?$",
            definition,
        )
        assert match is not None, definition
        local = tuple(part.strip().strip('"') for part in match.group("local").split(","))
        remote = tuple(part.strip().strip('"') for part in match.group("remote").split(","))
        target = match.group("target").strip().split(".")[-1]
        targets = [element.target_fullname for element in constraint.elements]
        assert (
            local,
            target,
            remote,
            _normalize_delete(match.group("delete")),
        ) == (
            tuple(element.parent.name for element in constraint.elements),
            targets[0].split(".")[0],
            tuple(element.split(".")[1] for element in targets),
            _normalize_delete(constraint.ondelete),
        ), key
