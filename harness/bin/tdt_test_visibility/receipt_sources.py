"""The index of what an ingest read: one row per `receipts.jsonl`, and the lines it lost.

The lake only ever sees the rows that parsed, so on its own it cannot state its own denominator: how
many lines the file held, and how many were not a row. `scripts/adoption.py` can, because it reads
the file. This is how the lake says the same thing without reading the file twice -- an **index of
the read**, never a second copy of what was read. The receipts stay in the append-only JSONL the
guard writes; this row is how a report over the lake is caught if it prints a different denominator
than the record it came from.

A separate module because it is a separate responsibility: `lake_receipts` folds rows into the
tables a verdict reads, and this records the file that folding was done from.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

#: The one DDL statement that creates the index. Here, not in `schema.py`'s manifest: this table is
#: not per-run and never federates, so `TABLES` (which drives both) is the wrong owner for it.
DDL = (
    "CREATE TABLE IF NOT EXISTS receipt_sources (path VARCHAR PRIMARY KEY, bytes BIGINT,"
    " sha256 VARCHAR, rows BIGINT, unparsed BIGINT, first_ts VARCHAR, last_ts VARCHAR,"
    " ingested_at TIMESTAMP)"
)


def record_source(conn: Any, source: Path, parsed: list[dict[str, Any]], unparsed: int) -> None:
    """Write the index row for the file just read: identity, size, rows, and the lines it lost.

    An index, never a copy: the receipts stay in the append-only JSONL the guard writes, and this
    row says what was read *of* it, so a report over the lake can print the same denominator and
    the same unparsed count as a reader of the raw file -- and be caught if it cannot.
    """
    stamps = [row["ts"] for row in parsed if isinstance(row.get("ts"), str)]
    try:
        raw = source.read_bytes()
    except OSError:
        return
    conn.execute(
        "INSERT OR REPLACE INTO receipt_sources"
        " (path, bytes, sha256, rows, unparsed, first_ts, last_ts, ingested_at)"
        " VALUES (?,?,?,?,?,?,?, now())",
        [
            str(source),
            len(raw),
            hashlib.sha256(raw).hexdigest(),
            len(parsed),
            unparsed,
            min(stamps) if stamps else None,
            max(stamps) if stamps else None,
        ],
    )


def parse(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Every parseable receipt line, and how many lines were not one.

    The count is returned rather than swallowed because it is a denominator fact: a torn or
    mangled line leaves every fraction silently, and a reader that cannot say how many left is
    reading a rate over an unknown population. One owner for the parse -- `_rows` below is this
    without the count.
    """
    rows: list[dict[str, Any]] = []
    unparsed = 0
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            unparsed += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            unparsed += 1
    return rows, unparsed
