"""Fold one Vitest run's istanbul report into ``test_coverage``.

Split out of ``lake_vitest_ingest`` at its recorded size budget: that module
owns one run's *test rows*, this one owns the file-level coverage report that
rides beside them (nightly only, behind the same ``TDT_COVERAGE_NIGHTLY``
opt-in as the pytest lane).

Two facts decide every row, and both are about paths, not about coverage:

- istanbul writes **absolute** file paths, so resolution is against the
  repository root (``repo_paths.repo_root``), never the process cwd: a run
  started in ``frontend/`` must land the same ``frontend/src/…`` keys a run
  started at the top would.
- Only ``frontend/src`` sources that are not test files become rows; the rest
  is measurement noise for selection.

The report is aggregate (no per-test attribution), so every test file of the
run is paired with every covered source file. ``ok`` is True only when the
file parsed and nothing failed; partial data still lands its good rows with
``ok=False``; no file is not an attempt (no ``coverage_runs`` row).
"""

from __future__ import annotations

import json
import os
import re
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import lake_ingest as _ingest
from .common import digest_file
from .coverage_collect import compress_lines
from .repo_paths import repo_root

_VITEST_SOURCE_PREFIX = "frontend/src/"
_VITEST_TEST_FILE_RE = re.compile(r"\.(test|spec)\.[^/]+$")


def _vitest_coverage_rel_source(raw: Any, cwd: Path) -> str | None:
    """Repo-relative frontend source path for a coverage key, or None."""
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(raw)
    if path.is_absolute():
        try:
            relative = path.resolve().relative_to(cwd.resolve())
        except ValueError:
            return None
    else:
        relative = Path(os.path.normpath(raw))
        if relative.as_posix().startswith("../") or relative.as_posix() == "..":
            return None
    posix = relative.as_posix()
    if not posix.startswith(_VITEST_SOURCE_PREFIX):
        return None
    if _VITEST_TEST_FILE_RE.search(posix):
        return None
    return posix


def _vitest_executed_lines(entry: Any) -> set[int] | None:
    """Executed lines from one istanbul entry; None when the entry is malformed.

    A statement counts as executed when its ``s`` count is > 0; it then
    contributes its whole ``statementMap`` line span (start..end inclusive).
    """
    if not isinstance(entry, dict):
        return None
    statement_map = entry.get("statementMap")
    counts = entry.get("s")
    if not isinstance(statement_map, dict) or not isinstance(counts, dict):
        return None
    lines: set[int] = set()
    for sid, stmt in statement_map.items():
        count = _ingest._int_or_none(counts.get(sid, 0))
        if count is None:
            return None
        if count <= 0:
            continue
        if not isinstance(stmt, dict):
            return None
        start, end = stmt.get("start"), stmt.get("end")
        if not isinstance(start, dict) or not isinstance(end, dict):
            return None
        lo = _ingest._int_or_none(start.get("line"))
        hi = _ingest._int_or_none(end.get("line"))
        if lo is None or hi is None or lo < 1 or hi < lo:
            return None
        lines.update(range(lo, hi + 1))
    return lines


def ingest_vitest_coverage_data(
    conn: Any,
    run_dir: Path,
    run_id: str,
    *,
    cwd: Path,
    test_files: list[str],
) -> dict[str, Any]:
    """Fold one run's ``native/coverage/coverage-final.json`` into the lake.

    Mirrors the pytest ingestor: ``parsed`` counts coverage files read
    (0/1 here), ``failed`` counts an unreadable file plus malformed
    entries; ``ok`` is True only when the file parsed and nothing failed.
    ``skipped`` counts distinct source entries excluded by the
    frontend/src (non-test) filter or with no executed statements.
    Partial data still lands its good rows with ``ok=False``. No coverage
    file is not an attempt: no ``coverage_runs`` row. Re-ingesting a run
    replaces its previous vitest coverage rows (idempotent).
    """
    run_dir = Path(run_dir)
    # istanbul writes absolute keys (`/repo/frontend/src/lib/x.ts`); resolve
    # them against the repo root, not wherever this ingest was started.
    cwd = repo_root(Path(cwd))
    summary: dict[str, Any] = {
        "run_id": run_id,
        "ok": False,
        "parsed": 0,
        "failed": 0,
        "rows": 0,
        "nodeids": 0,
        "skipped": 0,
        "runner": "vitest",
    }
    path = run_dir / "native" / "coverage" / "coverage-final.json"
    if not path.is_file():
        return summary
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    merged: dict[str, set[int]] = {}
    skipped: set[str] = set()
    if not isinstance(data, dict):
        summary["failed"] = 1
    else:
        summary["parsed"] = 1
        for raw_key, entry in data.items():
            relative = _vitest_coverage_rel_source(
                entry.get("path") if isinstance(entry, dict) else None, cwd
            ) or _vitest_coverage_rel_source(raw_key, cwd)
            if relative is None:
                skipped.add(str(raw_key))
                continue
            lines = _vitest_executed_lines(entry)
            if lines is None:
                summary["failed"] += 1
                continue
            if not lines:
                skipped.add(relative)
                continue
            merged.setdefault(relative, set()).update(lines)
    summary["skipped"] = len(skipped)
    summary["ok"] = summary["parsed"] >= 1 and summary["failed"] == 0

    sha_cache: dict[str, str | None] = {}

    def sha_for(relative: str) -> str | None:
        if relative not in sha_cache:
            source = cwd / relative
            sha_cache[relative] = digest_file(source) if source.is_file() else None
        return sha_cache[relative]

    files = sorted({f for f in test_files if isinstance(f, str) and f})
    rows = [
        (
            run_id,
            nodeid,
            source_file,
            compress_lines(merged[source_file]),
            sha_for(source_file),
            "vitest",
        )
        for nodeid in files
        for source_file in sorted(merged)
    ]
    summary["rows"] = len(rows)
    summary["nodeids"] = len(files) if merged else 0
    collected_at = datetime.now(UTC).replace(tzinfo=None)
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute(
            "DELETE FROM test_coverage WHERE run_id = ? AND runner = 'vitest'",
            [run_id],
        )
        if rows:
            conn.executemany(
                "INSERT INTO test_coverage"
                " (run_id, nodeid, source_file, line_ranges, sha, runner)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at, runner)"
            " VALUES (?, ?, ?, 'vitest') "
            "ON CONFLICT (run_id) DO UPDATE SET ok = excluded.ok, "
            "collected_at = excluded.collected_at, runner = excluded.runner",
            [run_id, bool(summary["ok"]), collected_at],
        )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise
    return summary
