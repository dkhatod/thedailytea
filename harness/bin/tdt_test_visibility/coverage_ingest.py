"""Fold one finished run dir's coverage into the lake: the writing half of the nightly path.

`coverage_collect` collects inside the child (one ``Coverage`` object per worker, data files on
disk); this module reads those files back and writes ``test_coverage``/``coverage_runs``. Two
responsibilities, two files: this one was the tail of ``coverage_collect.py`` until that file hit
305 of 305 lines of budget with a shared lake upgrade still waiting for headroom.

The one fact this module owns: ``ok`` means "these rows are this run's whole coverage", decided by
``run_completion.ok_and_reason`` and by nothing here. A re-ingest **replaces** the run's rows and
rewrites its ``coverage_runs`` row: the ledger is a view of the newest ingest, not a history.
"""

from __future__ import annotations

from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .common import digest_file
from .coverage_collect import (
    compress_lines,
    load_coverage_module,
    read_worker_data,
    relative_source,
)
from .run_completion import ok_and_reason


def discover_data_files(run_dir: Path) -> list[Path]:
    cov_dir = Path(run_dir) / "coverage"
    if not cov_dir.is_dir():
        return []
    return sorted(
        path for path in cov_dir.glob("data-*") if path.is_file() and not path.is_symlink()
    )


def ingest_coverage_data(
    conn: Any,
    run_dir: Path,
    run_id: str,
    *,
    repo_root: Path,
    module: Any = None,
) -> dict[str, Any]:
    """Fold one run's worker data files into test_coverage/coverage_runs.

    ``ok`` needs a parsed data file, no failures, and the run's own recorded end
    (``run_completion.ok_and_reason``): partial, corrupt or killed runs still land their good
    rows with ``ok=False`` and a reason. No data files is no row; re-ingest replaces rows.
    """
    run_dir = Path(run_dir)
    repo_root = Path(repo_root)
    summary: dict[str, Any] = {
        "run_id": run_id,
        "ok": False,
        "parsed": 0,
        "failed": 0,
        "rows": 0,
        "nodeids": 0,
        "skipped": 0,
    }
    files = discover_data_files(run_dir)
    if not files:
        return summary

    merged: dict[tuple[str, str], set[int]] = {}
    try:
        cov_module = load_coverage_module(module)
    except Exception:
        cov_module = None
    skipped: set[tuple[str, str]] = set()
    if cov_module is None:
        summary["failed"] = len(files)
    else:
        for path in files:
            try:
                per_nodeid = read_worker_data(path, module=cov_module)
            except Exception:
                summary["failed"] += 1
                continue
            summary["parsed"] += 1
            for nodeid, per_file in per_nodeid.items():
                for filename, lines in per_file.items():
                    relative = relative_source(filename, repo_root)
                    if relative is None:
                        skipped.add((nodeid, filename))
                        continue
                    merged.setdefault((nodeid, relative), set()).update(lines)
    summary["skipped"] = len(skipped)
    ok_and_reason(summary, run_dir, run_id)

    sha_cache: dict[str, str | None] = {}

    def sha_for(relative: str) -> str | None:
        if relative not in sha_cache:
            source = repo_root / relative
            sha_cache[relative] = digest_file(source) if source.is_file() else None
        return sha_cache[relative]

    rows = [
        (
            run_id,
            nodeid,
            source_file,
            compress_lines(lines),
            sha_for(source_file),
            "pytest",
        )
        for (nodeid, source_file), lines in sorted(merged.items())
    ]
    summary["rows"] = len(rows)
    summary["nodeids"] = len({nodeid for nodeid, _source in merged})
    collected_at = datetime.now(UTC).replace(tzinfo=None)
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute("DELETE FROM test_coverage WHERE run_id = ?", [run_id])
        if rows:
            conn.executemany(
                "INSERT INTO test_coverage"
                " (run_id, nodeid, source_file, line_ranges, sha, runner)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at, runner)"
            " VALUES (?, ?, ?, 'pytest') "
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
