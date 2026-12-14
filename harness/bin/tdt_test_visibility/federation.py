"""Lake federation: merge another visibility lake file into this one.

Split from lake.py (which re-exports ``merge_lake_file``) so the lake module
stays under its size ceiling. The target lake's connect/schema helpers are
reached through the lake module object at call time: lake.py imports this
module for the re-export, so a top-level name import would be a cycle.
"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

from . import lake as _lake
from .lake_ingest import _refresh_signatures
from .schema import SCHEMA_VERSION, LakeVersionError, merge_tables

# --------------------------------------------------------------------------
# Lake federation: merge another lake file into this one
# --------------------------------------------------------------------------

#: Tables whose PK collisions are probed for differing payload before insert. Which tables travel at
#: all, and their keys, are `schema.merge_tables()` -- one owner, so a new table is one edit there.
_CONFLICT_TABLES = ("runs", "test_results")
_MERGE_ALIAS = "merge_src"


def _source_version(conn: Any) -> int | None:
    """The layout version the source lake was written with; ``None`` for a lake from before it.

    A lake older than `lake_meta` predates versioning and is version 1: it merges what it has
    (federation's whole purpose). A source *newer* than this tool is the hazard -- named-column
    intersection would silently drop the columns only that tool knows -- so it is refused by
    `merge_lake_file` rather than half-copied.
    """
    try:
        row = conn.execute(
            f"SELECT value FROM {_MERGE_ALIAS}.lake_meta WHERE key = 'schema_version'"  # noqa: S608
        ).fetchone()
    except Exception:  # no lake_meta: written before this version existed
        return None
    if row is None or row[0] is None:
        return None
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return SCHEMA_VERSION + 1  # an unreadable stamp is not a licence to guess


def _refuse_newer(source: Path, conn: Any) -> None:
    """Refuse a source lake this tool cannot read, before anything is inserted."""
    version = _source_version(conn)
    if version is not None and version > SCHEMA_VERSION:
        raise LakeVersionError(
            f"refused: {source.name} was written by lake schema version {version},"
            f" and this tool reads up to {SCHEMA_VERSION}. Nothing was merged: columns only that"
            " tool knows would have been dropped. Upgrade the reader, or re-ingest the runs here."
        )


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _row_count(conn: Any, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) FROM main.{_quoted(table)}").fetchone()  # noqa: S608 - fixed table list, quoted
    return int(row[0]) if row else 0


def _table_columns(conn: Any, qualified: str) -> list[str] | None:
    """Column names of a table, or None when the table does not exist."""
    try:
        cursor = conn.execute(f"SELECT * FROM {qualified} LIMIT 0")  # noqa: S608 - internal qualified name, no values
    except Exception:
        return None
    return [found[0] for found in cursor.description or []]


def _conflict_count(conn: Any, table: str, pk: tuple[str, ...], columns: list[str]) -> int:
    """PK collisions whose intersected payload differs (full-row compare)."""
    if not set(pk) <= set(columns):
        return 0
    compare = [column for column in columns if column not in pk]
    if not compare:
        return 0
    join = " AND ".join(f"tgt.{_quoted(key)} = src.{_quoted(key)}" for key in pk)
    differs = " OR ".join(
        f"tgt.{_quoted(column)} IS DISTINCT FROM src.{_quoted(column)}" for column in compare
    )
    row = conn.execute(
        f"SELECT COUNT(*) FROM main.{_quoted(table)} AS tgt"  # noqa: S608 - quoted identifiers from schema.merge_tables(), no values
        f" JOIN {_MERGE_ALIAS}.{_quoted(table)} AS src ON {join}"
        f" WHERE {differs}"
    ).fetchone()
    return int(row[0]) if row else 0


def merge_lake_file(source_path: str | Path, conn: Any = None) -> dict[str, Any]:
    """Merge another visibility lake file into this lake, first writer wins.

    The target is ensure_schema-upgraded first (a writable ``connect()``
    when ``conn`` is not given; a caller's connection is left open). The
    source is ATTACHed READ_ONLY and every federated table (``schema.merge_tables()``)
    is copied in ONE transaction by named-column intersection with
    ``INSERT OR IGNORE`` semantics, so an older source missing newer
    columns (or whole tables) merges what exists and NULLs the rest.
    Which tables travel, and why the operator-local ones do not, is
    ``schema.TABLES`` -- one owner instead of a second hand-kept list here.
    A source written by a *newer* tool is refused before any insert
    (`LakeVersionError`, both versions named), because the intersection
    would silently drop what only that tool knows.

    Before inserting, PK collisions with differing payload are probed on
    ``runs`` and ``test_results`` (full-row compare over intersected
    columns, covering outcome/signature/total_ms); collisions are counted,
    never raised, and the target row always wins. After the inserts every
    signature is value-reconciled via ``_refresh_signatures`` (counts/
    first/last recomputed, orphans deleted) inside the same transaction.

    Returns ``{table: added_count, ..., "conflicts": {table: n}}`` with
    added_count the net row delta (signatures measured after refresh).
    """
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"lake file not found: {source}")
    if conn is None and source.resolve() == _lake.lake_path().resolve():
        # Merging the target lake into itself is the identity; ATTACHing
        # the open file would only raise a DuckDB handle conflict.
        return {
            **dict.fromkeys((table for table, _pk in merge_tables()), 0),
            "conflicts": dict.fromkeys(_CONFLICT_TABLES, 0),
        }
    own_conn = conn is None
    conn = _lake.connect() if own_conn else conn
    federated = merge_tables()
    attached = False
    try:
        _lake.ensure_schema(conn)
        conn.execute(f"ATTACH ? AS {_MERGE_ALIAS} (READ_ONLY)", [str(source)])
        attached = True
        _refuse_newer(source, conn)
        # Plan first (target-ordered column intersection per table), probe
        # conflicts before any insert, then copy everything atomically.
        plan: list[tuple[str, tuple[str, ...], list[str]]] = []
        conflicts: dict[str, int] = {}
        for table, pk in federated:
            target_columns = _table_columns(conn, f"main.{_quoted(table)}") or []
            source_columns = _table_columns(conn, f"{_MERGE_ALIAS}.{_quoted(table)}")
            columns = (
                [] if source_columns is None else [c for c in target_columns if c in source_columns]
            )
            plan.append((table, pk, columns))
            if table in _CONFLICT_TABLES and columns:
                conflicts[table] = _conflict_count(conn, table, pk, columns)
        conflicts = {t: conflicts.get(t, 0) for t in _CONFLICT_TABLES}
        before = {table: _row_count(conn, table) for table, _pk in federated}
        conn.execute("BEGIN TRANSACTION")
        try:
            for table, _pk, columns in plan:
                if not columns:
                    continue
                column_sql = ", ".join(_quoted(column) for column in columns)
                conn.execute(
                    f"INSERT INTO main.{_quoted(table)} ({column_sql})"  # noqa: S608 - quoted identifiers from schema.merge_tables(), no values
                    f" SELECT {column_sql} FROM {_MERGE_ALIAS}.{_quoted(table)}"
                    " ON CONFLICT DO NOTHING"
                )
            all_signatures = [
                row[0]
                for row in conn.execute(
                    "SELECT signature FROM signatures"
                    " UNION SELECT signature FROM test_results"
                    " WHERE signature IS NOT NULL"
                ).fetchall()
            ]
            _refresh_signatures(conn, all_signatures)
            conn.execute("COMMIT")
        except Exception:
            with suppress(Exception):
                conn.execute("ROLLBACK")
            raise
        result: dict[str, Any] = {
            table: _row_count(conn, table) - before[table] for table, _pk in federated
        }
        result["conflicts"] = conflicts
        return result
    finally:
        if attached:
            with suppress(Exception):
                conn.execute(f"DETACH {_MERGE_ALIAS}")
        if own_conn:
            conn.close()
