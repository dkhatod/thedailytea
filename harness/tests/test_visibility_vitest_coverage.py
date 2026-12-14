"""Falsifiers for vitest file-level nightly coverage (step 2).

``coverage-final.json`` (istanbul, from ``@vitest/coverage-v8``) carries no
per-test attribution: one aggregate entry per source file. The lake rows
therefore use nodeid=<test file> (== ``test_results.file``) for every test
file in the run — a conservative over-attribution (never misses a covering
file) that the selector expands file -> tests in that file. Source rows are
restricted to ``frontend/src/**`` excluding test/spec files.

Nightly command (observer does not wrap frontend runs yet; see
lake_vitest_ingest): with ``TDT_COVERAGE_NIGHTLY=1``,
``vitest run --coverage --coverage.reporter=json
--coverage.reportsDirectory=<run>/native/coverage``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake  # noqa: E402
from tdt_test_visibility.coverage_collect import expand_lines  # noqa: E402
from tdt_test_visibility.lake_vitest_ingest import ingest_vitest_coverage_data  # noqa: E402
from tdt_test_visibility.vitest import vitest_versions  # noqa: E402

FILE = "frontend/src/example.test.ts"
SRC_A = "frontend/src/lib/a.ts"
SRC_B = "frontend/src/lib/b.ts"
RUN_ID = "20260101T120000-covv0001"
STARTED = "2026-01-01T12:00:00.000000Z"


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(runs))
    return runs


@pytest.fixture()
def work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "work"
    root.mkdir()
    monkeypatch.chdir(root)
    (root / FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / FILE).write_text("// synthetic vitest fixture\n", encoding="utf-8")
    monkeypatch.setenv("TDT_VITEST_NODE_VERSION", "v20.0.0-test")
    return root


def _stmt(line: int, end_line: int | None = None) -> dict[str, Any]:
    return {
        "start": {"line": line, "column": 0},
        "end": {"line": end_line if end_line is not None else line, "column": 9},
    }


def _entry(hits: list[tuple[int, int, int]]) -> dict[str, Any]:
    """istanbul entry from (start_line, end_line, count) statement hits."""
    return {
        "statementMap": {str(i): _stmt(start, end) for i, (start, end, _n) in enumerate(hits)},
        "s": {str(i): n for i, (_s, _e, n) in enumerate(hits)},
    }


def _coverage_file(run_dir: Path, work: Path, extra: dict[str, Any] | None = None) -> Path:
    cov_dir = run_dir / "native" / "coverage"
    cov_dir.mkdir(parents=True, exist_ok=True)
    data = {
        str(work / SRC_A): _entry([(1, 1, 1), (2, 2, 2), (3, 3, 0), (5, 5, 1), (7, 8, 1)]),
        str(work / SRC_B): _entry([(10, 10, 3)]),
        # Test files and non-frontend sources never become source rows.
        str(work / FILE): _entry([(1, 1, 1)]),
        str(work / "frontend/src/lib/uncovered.ts"): _entry([(1, 1, 0)]),
        str(work / "backend/app/outside.ts"): _entry([(1, 1, 1)]),
    }
    if extra:
        data.update(extra)
    path = cov_dir / "coverage-final.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _write_sources(work: Path) -> None:
    for rel, text in ((SRC_A, "a1\na2\na3\na4\na5\na6\na7\na8\n"), (SRC_B, "b\n" * 12)):
        path = work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


# (title, line, column, status)
_CASES = (("passes one", 10, 3), ("passes two", 20, 3))


def _seed_vitest_run(run_dir: Path, work: Path) -> Path:
    """Minimal synthetic vitest run (list + JSON + JUnit) for build_summary."""
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir(parents=True)
    discovery = [
        {
            "name": f"suite > {title}",
            "file": FILE,
            "location": {"line": line, "column": col},
        }
        for title, line, col in _CASES
    ]
    (run_dir / "native" / "vitest-list.json").write_text(json.dumps(discovery), encoding="utf-8")
    (run_dir / "native" / "vitest.json").write_text(
        json.dumps(
            {
                "success": True,
                "numTotalTests": len(_CASES),
                "numPassedTests": len(_CASES),
                "numFailedTests": 0,
                "numPendingTests": 0,
                "numTodoTests": 0,
                "testResults": [
                    {
                        "name": FILE,
                        "assertionResults": [
                            {
                                "ancestorTitles": ["suite"],
                                "title": title,
                                "status": "passed",
                                "duration": 5,
                            }
                            for title, _line, _col in _CASES
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    junit_cases = "".join(
        f'<testcase classname="{FILE}" name="suite > {title}" time="0.005"/>'
        for title, _line, _col in _CASES
    )
    (run_dir / "native" / "vitest.junit.xml").write_text(
        '<testsuites tests="2" failures="0" errors="0" skipped="0">'
        f'<testsuite name="example.test.ts" tests="2" failures="0" errors="0" '
        f'skipped="0">{junit_cases}</testsuite></testsuites>',
        encoding="utf-8",
    )
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": RUN_ID,
                "stage": "verify",
                "attempt": 1,
                "binding_id": "binding-1",
                "git_sha": "a" * 40,
                "runner": "vitest",
                "vitest_mode": "execute",
                "renderer": {"version": "3"},
                "command": ["vitest", "run", "--coverage"],
                "exit": 0,
                "started_utc": STARTED,
                "finished_at": "2026-01-01T12:00:01.000000Z",
                "runner_versions": {},
                "vitest": {"versions": vitest_versions(work)},
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "events.jsonl").write_text(
        json.dumps(
            {
                "kind": "run.exit",
                "run": RUN_ID,
                "stage": "verify",
                "pid": 4242,
                "local_sequence": 1,
                "ts_utc": STARTED,
                "mono_ms": 100,
                "payload": {"exit": 0, "termination": None, "wall_ms": 120},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (run_dir / "snapshot.json").write_text(
        json.dumps(
            {
                "env": {
                    "python_version": "3.13.0",
                    "pillow_version": "11.0.0",
                    "platform": "test-platform",
                    "corpus_present": True,
                    "model_files_present": True,
                    "knobs": {},
                    "extra": {"hostname": "testhost", "cwd": "/repo"},
                },
                "git": {
                    "sha": "b" * 40,
                    "branch": "feat/x",
                    "dirty": False,
                    "subject": "feat: x",
                    "committed_at": "2026-01-01T09:00:00+00:00",
                },
            }
        ),
        encoding="utf-8",
    )
    return run_dir


def _rows(conn: Any, run_id: str) -> dict[tuple[str, str], dict[str, Any]]:
    found = conn.execute(
        "SELECT nodeid, source_file, line_ranges, sha, runner FROM test_coverage "
        "WHERE run_id = ? ORDER BY source_file",
        [run_id],
    ).fetchall()
    return {
        (nodeid, source): {
            "lines": expand_lines(list(ranges)),
            "ranges": list(ranges),
            "sha": sha,
            "runner": runner,
        }
        for nodeid, source, ranges, sha, runner in found
    }


# --- end-to-end through the vitest ingestor -----------------------------------


def test_vitest_coverage_rows_ranges_sha_runner_and_filter(
    tmp_path: Path, home: Path, work: Path
) -> None:
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)
    _coverage_file(run_dir, work)

    assert lake.ingest_run(run_dir) == RUN_ID

    conn = lake.connect(read_only=True)
    try:
        rows = _rows(conn, RUN_ID)
        assert set(rows) == {(FILE, SRC_A), (FILE, SRC_B)}
        row_a = rows[(FILE, SRC_A)]
        assert row_a["lines"] == {1, 2, 5, 7, 8}  # count>0 only; 7-8 multi-line stmt
        assert row_a["ranges"] == [1, 2, 5, 5, 7, 8]
        assert row_a["sha"] == hashlib.sha256((work / SRC_A).read_bytes()).hexdigest()
        assert row_a["runner"] == "vitest"
        assert rows[(FILE, SRC_B)]["ranges"] == [10, 10]
        assert rows[(FILE, SRC_B)]["sha"] == hashlib.sha256((work / SRC_B).read_bytes()).hexdigest()
        run_row = conn.execute(
            "SELECT ok, runner FROM coverage_runs WHERE run_id = ?", [RUN_ID]
        ).fetchone()
        assert run_row == (True, "vitest")
        # The run itself ingested normally alongside coverage.
        assert (
            conn.execute("SELECT COUNT(*) FROM test_results WHERE run_id = ?", [RUN_ID]).fetchone()[
                0
            ]
            == 2
        )
    finally:
        conn.close()


def test_vitest_coverage_from_frontend_cwd_lands_repo_relative_rows(
    tmp_path: Path, home: Path, work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run started in `frontend/` must land the same keys as one at the root.

    istanbul writes absolute keys, and CI starts the observed vitest run in
    `frontend/` (discovery resolves `src/...` there). Before the repo-root
    resolution this filter saw `src/lib/a.ts`, dropped it as not
    `frontend/src/`, and the nightly produced an ok coverage run with zero
    rows.
    """
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)
    _coverage_file(run_dir, work)
    monkeypatch.chdir(work / "frontend")

    assert lake.ingest_run(run_dir) == RUN_ID

    conn = lake.connect(read_only=True)
    try:
        rows = _rows(conn, RUN_ID)
        assert set(rows) == {(FILE, SRC_A), (FILE, SRC_B)}
        assert rows[(FILE, SRC_A)]["sha"] == hashlib.sha256((work / SRC_A).read_bytes()).hexdigest()
        assert (
            conn.execute(
                "SELECT ok, runner FROM coverage_runs WHERE run_id = ?", [RUN_ID]
            ).fetchone()
            == (True, "vitest")
        )
    finally:
        conn.close()


def test_vitest_coverage_partial_and_malformed_semantics(
    tmp_path: Path, home: Path, work: Path
) -> None:
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)
    _coverage_file(run_dir, work, extra={str(work / SRC_B): {"statementMap": {}}})

    conn = lake.connect()
    try:
        summary = ingest_vitest_coverage_data(conn, run_dir, RUN_ID, cwd=work, test_files=[FILE])
        # One malformed entry: good rows land, the attempt is not ok.
        assert summary["ok"] is False
        assert summary["parsed"] == 1 and summary["failed"] == 1
        assert summary["runner"] == "vitest"
        assert set(_rows(conn, RUN_ID)) == {(FILE, SRC_A)}
        assert conn.execute(
            "SELECT ok, runner FROM coverage_runs WHERE run_id = ?", [RUN_ID]
        ).fetchone() == (False, "vitest")

        # Whole-file corruption: no rows, still an (unsuccessful) attempt row.
        (run_dir / "native" / "coverage" / "coverage-final.json").write_text(
            "not json", encoding="utf-8"
        )
        summary = ingest_vitest_coverage_data(conn, run_dir, RUN_ID, cwd=work, test_files=[FILE])
        assert summary["ok"] is False
        assert summary["parsed"] == 0 and summary["failed"] == 1
        assert _rows(conn, RUN_ID) == {}
        assert (
            conn.execute("SELECT ok FROM coverage_runs WHERE run_id = ?", [RUN_ID]).fetchone()[0]
            is False
        )

        # Absent file: not an attempt at all (mirrors the pytest no-files rule).
        (run_dir / "native" / "coverage" / "coverage-final.json").unlink()
        summary = ingest_vitest_coverage_data(
            conn, run_dir, "never-attempted", cwd=work, test_files=[FILE]
        )
        assert summary["parsed"] == 0 and summary["failed"] == 0
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM coverage_runs WHERE run_id = 'never-attempted'"
            ).fetchone()[0]
            == 0
        )
    finally:
        conn.close()


def test_vitest_coverage_cross_product_attribution_and_no_files(
    tmp_path: Path, home: Path, work: Path
) -> None:
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)
    _coverage_file(run_dir, work)
    other = "frontend/src/other.test.ts"

    conn = lake.connect()
    try:
        summary = ingest_vitest_coverage_data(
            conn, run_dir, RUN_ID, cwd=work, test_files=[FILE, other, FILE]
        )
        # Aggregate coverage has no per-test attribution: every test file in
        # the run is credited with every covered source (over-, never
        # under-selection), nodeids deduped.
        assert summary["rows"] == 4 and summary["nodeids"] == 2
        assert set(_rows(conn, RUN_ID)) == {
            (FILE, SRC_A),
            (FILE, SRC_B),
            (other, SRC_A),
            (other, SRC_B),
        }

        # No test files known: nothing to attribute to, but still an attempt.
        summary = ingest_vitest_coverage_data(conn, run_dir, RUN_ID, cwd=work, test_files=[])
        assert summary["ok"] is True and summary["rows"] == 0
        assert _rows(conn, RUN_ID) == {}
    finally:
        conn.close()


def test_vitest_coverage_idempotent_and_late_arrival_reopens(
    tmp_path: Path, home: Path, work: Path
) -> None:
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)

    assert lake.ingest_all_pending() == [RUN_ID]
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM coverage_runs").fetchone()[0] == 0
    finally:
        conn.close()
    before = lake._fingerprint_run(run_dir)

    _coverage_file(run_dir, work)
    assert lake._fingerprint_run(run_dir) != before
    assert lake.ingest_all_pending() == [RUN_ID]
    assert lake.ingest_run(run_dir) == RUN_ID  # re-ingest replaces, never dupes

    conn = lake.connect(read_only=True)
    try:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM test_coverage WHERE run_id = ?", [RUN_ID]
            ).fetchone()[0]
            == 2
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM coverage_runs WHERE run_id = ?", [RUN_ID]
            ).fetchone()[0]
            == 1
        )
    finally:
        conn.close()


# --- completeness branch -------------------------------------------------------


def test_completeness_branches_on_runner(tmp_path: Path, home: Path, work: Path) -> None:
    _write_sources(work)
    run_dir = _seed_vitest_run(home / RUN_ID, work)
    _coverage_file(run_dir, work)
    assert lake.ingest_run(run_dir) == RUN_ID

    conn = lake.connect()
    try:
        result = lake.coverage_completeness(conn)
        assert result["latest_run_id"] == RUN_ID
        assert result["latest_runner"] == "vitest"
        assert result["latest_nodeids_with_coverage"] == 1  # the one test file
        # Denominator branches: distinct test *files* (1), not test rows (2).
        assert result["latest_nodeids_total"] == 1

        # A newer pytest attempt keeps the byte-identical pytest denominator:
        # COUNT(test_results rows), with nodeids in test_results.nodeid.
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at, runner)"
            " VALUES (?, TRUE, now() + INTERVAL 1 DAY, 'pytest')",
            ["pyrun"],
        )
        for nodeid in ("t.py::test_one", "t.py::test_two", "t.py::test_three"):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid) VALUES (?, ?)",
                ["pyrun", nodeid],
            )
        conn.execute(
            "INSERT INTO test_coverage (run_id, nodeid, source_file, line_ranges,"
            " sha, runner) VALUES (?, ?, ?, ?, ?, 'pytest')",
            ["pyrun", "t.py::test_one", "backend/app/a.py", [1, 1], None],
        )
        result = lake.coverage_completeness(conn)
        assert result["latest_run_id"] == "pyrun"
        assert result["latest_runner"] == "pytest"
        assert result["latest_nodeids_total"] == 3
        assert result["latest_nodeids_with_coverage"] == 1
    finally:
        conn.close()


# --- schema migration + pytest runner stamping -------------------------------


def test_pre_runner_schema_migrates_in_place(tmp_path: Path, home: Path) -> None:
    import duckdb

    path = lake.lake_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = duckdb.connect(str(path))
    try:
        # Intentional pre-runner schema: the in-place migration below is
        # the point — do not modernize to seedutil/ensure_schema.
        raw.execute(
            "CREATE TABLE test_coverage (run_id VARCHAR, nodeid VARCHAR,"
            " source_file VARCHAR, line_ranges INTEGER[], sha VARCHAR,"
            " PRIMARY KEY (run_id, nodeid, source_file))"
        )
        raw.execute(
            "INSERT INTO test_coverage VALUES ('old', 't.py::test_one',"
            " 'backend/app/a.py', [1, 2], NULL)"
        )
        raw.execute(
            "CREATE TABLE coverage_runs (run_id VARCHAR PRIMARY KEY,"
            " ok BOOLEAN, collected_at TIMESTAMP)"
        )
        raw.execute("INSERT INTO coverage_runs VALUES ('old', TRUE, now())")
    finally:
        raw.close()

    conn = lake.connect()
    try:
        for table in ("test_coverage", "coverage_runs"):
            columns = {
                row[0]
                for row in conn.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
                    [table],
                ).fetchall()
            }
            assert "runner" in columns
        # Legacy rows keep NULL runner: documented NULL == pytest semantics.
        assert (
            conn.execute("SELECT runner FROM test_coverage WHERE run_id = 'old'").fetchone()[0]
            is None
        )
        assert (
            conn.execute("SELECT runner FROM coverage_runs WHERE run_id = 'old'").fetchone()[0]
            is None
        )
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at, runner)"
            " VALUES ('new', TRUE, now(), 'vitest')"
        )
    finally:
        conn.close()


def test_pytest_coverage_rows_carry_runner_pytest(tmp_path: Path, home: Path) -> None:
    spec = importlib.util.spec_from_file_location(
        "test_visibility_coverage_seed", HERE / "test_visibility_coverage.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    fake, _shim_dir = module._load_fake_coverage(tmp_path)
    run_dir = module._seed_minimal_run(home, "run-pytest-runner")
    module._worker_file(run_dir, "data-master", {"backend/app/a.py": {"1": ["t.py::test_one"]}})

    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(run_dir, conn=conn, coverage_module=fake, repo_root=tmp_path)
        assert summary["ok"] is True
        assert conn.execute(
            "SELECT runner FROM test_coverage WHERE run_id = 'run-pytest-runner'"
        ).fetchall() == [("pytest",)]
        assert (
            conn.execute(
                "SELECT runner FROM coverage_runs WHERE run_id = 'run-pytest-runner'"
            ).fetchone()[0]
            == "pytest"
        )
    finally:
        conn.close()
