"""Shared DuckDB-lake seeding for the visibility tests.

One seeding path owned by the lake itself: :func:`seed_conn` opens a
throwaway database and runs ``lake.ensure_schema`` on it, so test fixtures
never hand-copy the lake DDL. A copied DDL silently drifts every time the
lake gains an additive column (``skip_reason``, ``name_fingerprint``,
``total_us``, ``runner`` ...), and whichever copy runs reports SQL then
degrades to plausible empty markdown instead of failing.

Rows are inserted with NAMED columns (:func:`insert_row` and its
``runs``/``test_results`` shortcuts): additive schema changes stay immune,
unlike positional ``INSERT INTO t VALUES (...)`` whose meaning shifts
underneath the fixture.

Hand-written DDL remains only where a test's whole point is a
pre-migration schema (the ``test_visibility_*`` migration tests) or an
external file format (the perf span files in ``test_visibility_lake``);
those sites say so and must not be "modernized" to :func:`seed_conn`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import duckdb

_TOOL_DIR = Path(__file__).resolve().parents[1] / "bin"
if str(_TOOL_DIR) not in sys.path:
    # Appended: `harness/bin/harness.py` would shadow the `harness` package at position 0.
    sys.path.append(str(_TOOL_DIR))

from tdt_test_visibility import lake  # noqa: E402

__all__ = [
    "ensure_schema",
    "insert_result",
    "insert_row",
    "insert_run",
    "seed_conn",
]


def ensure_schema(conn: Any) -> None:
    """Run the lake's own schema (idempotent) on an already-open connection."""
    lake.ensure_schema(conn)


def seed_conn(target: str | Path = ":memory:") -> Any:
    """Open a throwaway lake at ``target`` (default in-memory), schema ensured."""
    conn = duckdb.connect(str(target))
    lake.ensure_schema(conn)
    return conn


_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def insert_row(conn: Any, table: str, **columns: Any) -> None:
    """Insert one row into ``table``, naming every column explicitly."""
    if not columns:
        raise ValueError(f"insert_row({table!r}) needs at least one named column")
    # Identifiers cannot be bound parameters, so they are validated as plain
    # SQL identifiers before interpolation (values stay parameterized).
    if not _IDENTIFIER.fullmatch(table) or not all(_IDENTIFIER.fullmatch(name) for name in columns):
        raise ValueError(f"insert_row: unsafe SQL identifier in {table!r} {sorted(columns)}")
    names = ", ".join(columns)
    placeholders = ", ".join("?" for _ in columns)
    conn.execute(
        f"INSERT INTO {table} ({names}) VALUES ({placeholders})",  # noqa: S608
        list(columns.values()),
    )


def insert_run(conn: Any, **columns: Any) -> None:
    """Insert one ``runs`` row, naming every column."""
    insert_row(conn, "runs", **columns)


def insert_result(conn: Any, **columns: Any) -> None:
    """Insert one ``test_results`` row, naming every column."""
    insert_row(conn, "test_results", **columns)
