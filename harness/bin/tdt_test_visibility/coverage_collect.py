"""Nightly-only per-test line coverage: collect in the pytest plugin, ingest here.

Opt-in via ``TDT_COVERAGE_NIGHTLY=1``. The ``coverage`` package is imported
lazily and never at module import time: with the env unset (every PR run)
collection costs nothing, and a missing/broken package disables collection
with one stderr warning instead of ever breaking the observed run.

Design (measured in the /tmp/covspike spike, 2026-12-13): one ``Coverage``
object per worker process, ``switch_context(nodeid)`` per test, a single
``save()`` at session finish. Saving per test dominated the cost and is
never done. The constructor ``context=`` is deliberately unused: it is a
*static* context that coverage.py joins onto every dynamic one with ``|``,
which would smear per-test attribution.
"""

from __future__ import annotations

import os
import re
import sys
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .common import digest_file

COVERAGE_ENV = "TDT_COVERAGE_NIGHTLY"

#: The spelling the **observed child** reads. `backend/app/config.py` refuses any unknown
#: `TDT_`-prefixed name (`_reject_typoed_env_vars`), and the FastAPI app is built inside those
#: children: hand it `COVERAGE_ENV` and every module that constructs `Settings` dies importing.
#: On 15 Dec that was 18 collection errors in the nightly feed, `not_run: 6569`, 0 tests
#: executed, for 4 minutes — the loop that should fill the lake could not collect, and said
#: nothing. The observer hands the child this name instead (`run_core.run_command`), so the
#: harness keeps its knob and the app keeps its contract.
CHILD_COVERAGE_ENV = "TDTOBS_COVERAGE_NIGHTLY"


def coverage_requested() -> bool:
    """Is coverage on for this process? Either spelling, one fact, decided once."""
    return any(os.environ.get(name) == "1" for name in (CHILD_COVERAGE_ENV, COVERAGE_ENV))


# Only repository source files are recorded in the lake. Test files, stdlib
# and site-packages executions are measurement noise for smart selection.
_SOURCE_PREFIXES = ("backend/app/", "frontend/src/")

_WORKER_UNSAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def compress_lines(lines: set[int]) -> list[int]:
    """Sorted line numbers -> flattened ``[start, end, ...]`` range pairs."""
    ranges: list[int] = []
    start: int | None = None
    previous = 0
    for line in sorted(lines):
        if start is None:
            start = previous = line
        elif line == previous + 1:
            previous = line
        else:
            ranges.extend((start, previous))
            start = previous = line
    if start is not None:
        ranges.extend((start, previous))
    return ranges


def expand_lines(line_ranges: list[int]) -> set[int]:
    """Inverse of :func:`compress_lines` (a trailing odd value is dropped)."""
    lines: set[int] = set()
    for index in range(0, len(line_ranges) - 1, 2):
        start, end = int(line_ranges[index]), int(line_ranges[index + 1])
        lines.update(range(start, end + 1))
    return lines


def _warn_once(state: dict[str, bool], message: str) -> None:
    if not state.get("warned"):
        state["warned"] = True
        print(message, file=sys.stderr, flush=True)


class CoverageCollector:
    """One coverage.py object per worker process; fail-soft throughout."""

    def __init__(
        self,
        run_dir: Path,
        worker_id: str = "master",
        *,
        module: Any = None,
    ) -> None:
        self.run_dir = Path(run_dir)
        self.worker_id = worker_id
        self._module = module
        self._coverage: Any = None
        self.failed = False
        self._warn_state: dict[str, bool] = {}

    @property
    def data_path(self) -> Path:
        safe = _WORKER_UNSAFE.sub("-", self.worker_id).strip("-") or "master"
        return self.run_dir / "coverage" / f"data-{safe}"

    def _load_module(self) -> Any:
        if self._module is None:
            import coverage

            self._module = coverage
        return self._module

    def _fail(self, exc: Exception) -> None:
        coverage = self._coverage
        self._coverage = None
        if coverage is not None:
            with suppress(Exception):
                coverage.stop()
        self.failed = True
        _warn_once(
            self._warn_state,
            f"visibility: coverage disabled after error: {type(exc).__name__}: {exc}",
        )

    def start_for_test(self, nodeid: str) -> None:
        if self.failed:
            return
        try:
            if self._coverage is None:
                module = self._load_module()
                self.data_path.parent.mkdir(parents=True, exist_ok=True)
                self._coverage = module.Coverage(data_file=str(self.data_path))
                self._coverage.start()
            self._coverage.switch_context(nodeid)
        except Exception as exc:  # fail-soft: never break the observed run
            self._fail(exc)

    def finish(self) -> None:
        coverage, self._coverage = self._coverage, None
        if coverage is None or self.failed:
            return
        try:
            coverage.stop()
            coverage.save()
        except Exception as exc:  # fail-soft: never break the observed run
            self._fail(exc)


def discover_data_files(run_dir: Path) -> list[Path]:
    cov_dir = Path(run_dir) / "coverage"
    if not cov_dir.is_dir():
        return []
    return sorted(
        path for path in cov_dir.glob("data-*") if path.is_file() and not path.is_symlink()
    )


def _load_coverage_module(module: Any) -> Any:
    if module is not None:
        return module
    import coverage

    return coverage


def read_worker_data(path: Path, *, module: Any = None) -> dict[str, dict[str, set[int]]]:
    """Read one worker data file via the coverage.py API.

    Returns ``{nodeid: {source_file: {lines}}}``. Dynamic contexts are the
    nodeids; a ``static|nodeid`` context (another producer's static prefix)
    attributes to its last segment, and the empty context (setup before the
    first test) is ignored.
    """
    cov_module = _load_coverage_module(module)
    cov = cov_module.Coverage(data_file=str(path))
    cov.load()
    data = cov.get_data()
    merged: dict[str, dict[str, set[int]]] = {}
    for filename in data.measured_files():
        for lineno, contexts in data.contexts_by_lineno(filename).items():
            for context in contexts:
                nodeid = str(context).rsplit("|", 1)[-1].strip()
                if not nodeid:
                    continue
                merged.setdefault(nodeid, {}).setdefault(str(filename), set()).add(int(lineno))
    return merged


def _relative_source(filename: str, repo_root: Path) -> str | None:
    raw = Path(filename)
    if raw.is_absolute():
        try:
            relative = raw.resolve().relative_to(repo_root.resolve())
        except ValueError:
            return None
    else:
        relative = Path(os.path.normpath(str(raw)))
        if relative.as_posix().startswith("../"):
            return None
    posix = relative.as_posix()
    return posix if posix.startswith(_SOURCE_PREFIXES) else None


def ingest_coverage_data(
    conn: Any,
    run_dir: Path,
    run_id: str,
    *,
    repo_root: Path,
    module: Any = None,
) -> dict[str, Any]:
    """Fold one run's worker data files into test_coverage/coverage_runs.

    ``ok`` is True only when at least one data file parsed and none failed.
    Partial/corrupt coverage still lands its good rows with ``ok=False``.
    No data files at all is not an attempt: no ``coverage_runs`` row.
    Re-ingesting a run replaces its previous coverage rows (idempotent).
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
        cov_module = _load_coverage_module(module)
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
                    relative = _relative_source(filename, repo_root)
                    if relative is None:
                        skipped.add((nodeid, filename))
                        continue
                    merged.setdefault((nodeid, relative), set()).update(lines)
    summary["skipped"] = len(skipped)
    summary["ok"] = summary["parsed"] >= 1 and summary["failed"] == 0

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
