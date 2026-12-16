"""Lake federation: merge another visibility lake file into this one.

Split from lake.py (which re-exports ``merge_lake_file``) to keep the lake module under its size
ceiling; the lake module is reached at call time, since a top-level import would be a cycle.
"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

from . import lake as _lake
from .lake_ingest import _refresh_signatures
from .schema import COLUMN_RENAMES, SCHEMA_VERSION, LakeVersionError, merge_tables

#: Tables whose PK collisions are probed before insert; which travel and their keys are
#: `schema.merge_tables()` -- one owner, so a new table is one edit there.
_CONFLICT_TABLES = ("runs", "test_results")
_MERGE_ALIAS = "merge_src"


def _source_version(conn: Any) -> int | None:
    """The layout version the source lake was written with; ``None`` for a lake from before it.

    A lake older than `lake_meta` predates versioning and is version 1: it merges what it has.
    A source *newer* than this tool is the hazard -- named-column intersection would silently drop
    the columns only that tool knows -- so `merge_lake_file` refuses it rather than half-copying.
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


def _conflict_count(
    conn: Any, table: str, pk: tuple[str, ...], pairs: list[tuple[str, str]]
) -> int:
    """PK collisions whose intersected payload differs (full-row compare)."""
    if not set(pk) <= {target for target, _source in pairs}:
        return 0
    compare = [(target, source) for target, source in pairs if target not in pk]
    if not compare:
        return 0
    join = " AND ".join(f"tgt.{_quoted(key)} = src.{_quoted(key)}" for key in pk)
    differs = " OR ".join(
        f"tgt.{_quoted(target)} IS DISTINCT FROM src.{_quoted(source)}"
        for target, source in compare
    )
    row = conn.execute(
        f"SELECT COUNT(*) FROM main.{_quoted(table)} AS tgt"  # noqa: S608 - quoted identifiers from schema.merge_tables(), no values
        f" JOIN {_MERGE_ALIAS}.{_quoted(table)} AS src ON {join}"
        f" WHERE {differs}"
    ).fetchone()
    return int(row[0]) if row else 0


def merge_lake_file(source_path: str | Path, conn: Any = None) -> dict[str, Any]:
    """Merge another visibility lake file into this lake, first writer wins.

    The target is ensure_schema-upgraded first (a writable ``connect()`` when ``conn`` is not
    given; a caller's connection is left open). The source is ATTACHed READ_ONLY and every
    federated table (``schema.merge_tables()``) is copied in ONE transaction by named-column
    intersection with ``INSERT OR IGNORE`` semantics, so an older source missing newer columns (or
    whole tables) merges what exists and NULLs the rest. A target column renamed since
    (``schema.COLUMN_RENAMES``) maps from the source's old name instead of intersecting away. Which
    tables travel, and why the operator-local ones do not, is ``schema.TABLES`` -- one owner
    instead of a hand-kept list here. A source written by a *newer* tool is refused before any
    insert (`LakeVersionError`, both versions named), because the intersection would silently drop
    what only that tool knows.

    Before inserting, PK collisions with differing payload are probed on ``runs`` and
    ``test_results`` (full-row compare over intersected columns, covering outcome/signature/
    total_ms); collisions are counted, never raised, and the target row always wins. After the
    inserts every signature is value-reconciled via ``_refresh_signatures`` (counts/first/last
    recomputed, orphans deleted) inside the same transaction.

    Returns ``{table: added_count, ..., "conflicts": {table: n}}`` with added_count the net row
    delta (signatures measured after refresh).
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
        # Plan first (target-ordered intersection; renamed columns map from the old name).
        plan: list[tuple[str, tuple[str, ...], list[tuple[str, str]]]] = []
        conflicts: dict[str, int] = {}
        for table, pk in federated:
            target_columns = _table_columns(conn, f"main.{_quoted(table)}") or []
            source_columns = _table_columns(conn, f"{_MERGE_ALIAS}.{_quoted(table)}")
            aliases = {new: old for owner, old, new in COLUMN_RENAMES if owner == table}
            pairs: list[tuple[str, str]] = []
            if source_columns is not None:
                for target in target_columns:
                    source = target if target in source_columns else aliases.get(target, "")
                    if source in source_columns:
                        pairs.append((target, source))
            plan.append((table, pk, pairs))
            if table in _CONFLICT_TABLES and pairs:
                conflicts[table] = _conflict_count(conn, table, pk, pairs)
        conflicts = {t: conflicts.get(t, 0) for t in _CONFLICT_TABLES}
        before = {table: _row_count(conn, table) for table, _pk in federated}
        conn.execute("BEGIN TRANSACTION")
        try:
            for table, _pk, pairs in plan:
                if not pairs:
                    continue
                column_sql = ", ".join(_quoted(target) for target, _source in pairs)
                select_sql = ", ".join(
                    f"{_quoted(source)} AS {_quoted(target)}" for target, source in pairs
                )
                conn.execute(
                    f"INSERT INTO main.{_quoted(table)} ({column_sql})"  # noqa: S608 - quoted identifiers from schema.merge_tables(), no values
                    f" SELECT {select_sql} FROM {_MERGE_ALIAS}.{_quoted(table)}"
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
