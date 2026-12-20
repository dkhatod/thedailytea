"""The one owner for inserting a `runs` row: named columns, never a positional count."""

from __future__ import annotations

import re
from typing import Any

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def insert_run_row(conn: Any, values: dict[str, Any]) -> None:
    """Insert one `runs` row from a column -> value mapping, naming every column."""
    if not values:
        raise ValueError("insert_run_row needs at least one named column")
    if not all(_IDENTIFIER.fullmatch(name) for name in values):
        raise ValueError(f"insert_run_row: unsafe SQL identifier in {sorted(values)}")
    names = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    conn.execute(
        f"INSERT INTO runs ({names}) VALUES ({placeholders})",  # noqa: S608
        list(values.values()),
    )
