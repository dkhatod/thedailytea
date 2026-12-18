"""Guarded in-place upgrades for a lake written by an older schema version.

DuckDB has no ``ALTER PRIMARY KEY``, so a table whose live key predates the
manifest is rebuilt in place: rename it aside, re-create the manifest DDL,
copy the rows with the declared NOT NULL key defaults, drop the old table.
Guarded against the live constraint, so a lake already at the new key is
untouched and a second writable connect is a no-op.
"""

from __future__ import annotations

from typing import Any

from .schema import COLUMN_RENAMES, KEY_DEFAULTS, SCHEMA_VERSION, TABLES, statements


def apply_column_renames(conn: Any) -> None:
    """Rename each :data:`COLUMN_RENAMES` column present under its old name and absent new."""
    for table, old, new in COLUMN_RENAMES:
        found = {
            row[0]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = ?", [table]
            ).fetchall()
        }
        if old in found and new not in found:
            conn.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{old}" TO "{new}"')


def _primary_key(conn: Any, table: str) -> tuple[str, ...]:
    rows = conn.execute(
        "SELECT constraint_column_names FROM duckdb_constraints()"
        " WHERE table_name = ? AND constraint_type = 'PRIMARY KEY'",
        [table],
    ).fetchall()
    return tuple(rows[0][0]) if rows else ()


def apply_key_migrations(conn: Any) -> None:
    """Rebuild any table whose live primary key differs from the manifest's."""
    by_name = {table.name: table for table in TABLES}
    for table_name, defaults in KEY_DEFAULTS.items():
        table = by_name[table_name]
        if _primary_key(conn, table_name) == tuple(table.pk):
            continue
        columns = [
            row[0]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = ? ORDER BY ordinal_position",
                [table_name],
            ).fetchall()
        ]
        projected = ", ".join(
            f'{defaults[column]} AS "{column}"' if column in defaults else f'"{column}"'
            for column in columns
        )
        quoted = ", ".join(f'"{column}"' for column in columns)
        conn.execute(f'ALTER TABLE "{table_name}" RENAME TO "{table_name}__old"')
        conn.execute(table.ddl)
        insert_sql = (
            f'INSERT INTO "{table_name}" ({quoted}) SELECT {projected} FROM "{table_name}__old"'  # noqa: S608
        )
        conn.execute(insert_sql)
        conn.execute(f'DROP TABLE "{table_name}__old"')


def ensure_schema(conn: Any) -> None:
    """Create or migrate the lake's tables, then stamp the layout version.

    `schema.statements()` is read now (not frozen) so one `schema.TABLES` entry is the whole
    change; `apply_column_renames` upgrades a renamed column and `apply_key_migrations`
    rebuilds a table whose primary key changed. The stamp is an upsert: a lake reaches the
    current version on its next writable connect, and a merge reads it to refuse a newer tool.
    """
    for statement in statements():
        conn.execute(statement)
    apply_column_renames(conn)
    apply_key_migrations(conn)
    conn.execute(
        "INSERT INTO lake_meta (key, value) VALUES ('schema_version', ?)"
        " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        [str(SCHEMA_VERSION)],
    )
