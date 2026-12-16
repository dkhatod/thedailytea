"""Falsifiers for the vitest lake ingestor (synthetic run, no real vitest).

The summary builder is the source of truth for identity/outcome/duration
(discovery list owns identity); the ingestor re-reads only the native JSON
failure messages, scrubs them at ingest, and stores bounded excerpts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, lake_ingest  # noqa: E402
from tdt_test_visibility.summary import build_summary  # noqa: E402
from tdt_test_visibility.vitest import name_fingerprint, unit_key, vitest_versions  # noqa: E402

FILE = "frontend/src/example.test.ts"
RUN_ID = "20260101T110000-bbbb0002"
STARTED = "2026-01-01T11:00:00.000000Z"
# `+` pieces keep the fixture path and the token out of scrub's own patterns (the
# `test_scrub.py` idiom): no single piece matches, while the ingestor still receives a token-shaped
# value and a machine path. Both must never reach the lake.
SECRET_REPO = "/Users/" + "someone" + "/secret-repo"
LEAKED_VALUE = "ghp_" + "ABCDEFGHIJKLMNOP" + "1234"
FAILURE_FIRST_LINE = (
    f"AssertionError: token {LEAKED_VALUE} leaked at {SECRET_REPO}/{FILE}:42 value=" + "y" * 200
)
FAILURE_MESSAGE = (
    FAILURE_FIRST_LINE
    + f"\n    at Object.<anonymous> ({SECRET_REPO}/{FILE}:42:11)"
    + f"\n    at runCase ({SECRET_REPO}/node_modules/vitest/dist/run.js:10:5)"
)
# (title, line, column, summary status, json status, duration_ms)
CASES = (
    ("passes", 10, 3, "passed", "passed", 12),
    ("fails", 20, 3, "failed", "fail", 34),
    ("skips", 30, 3, "skipped", "skip", 0),
)


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return runs


def _full_name(title: str) -> str:
    return f"suite > {title}"


def _write_native_json(run_dir: Path, *, with_failure_message: bool = True) -> None:
    results = []
    for title, _line, _col, _status, json_status, duration in CASES:
        case: dict[str, Any] = {
            "ancestorTitles": ["suite"],
            "title": title,
            "status": json_status,
            "duration": duration,
        }
        if json_status == "fail":
            case["failureMessages"] = [FAILURE_MESSAGE] if with_failure_message else []
        results.append(case)
    data = {
        "success": False,
        "numTotalTests": 3,
        "numPassedTests": 1,
        "numFailedTests": 1,
        "numPendingTests": 1,
        "numTodoTests": 0,
        "testResults": [{"name": FILE, "assertionResults": results}],
    }
    (run_dir / "native" / "vitest.json").write_text(json.dumps(data), encoding="utf-8")


def seed_vitest_run(
    work: Path,
    run_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    with_failure_message: bool = True,
    with_native: bool = True,
) -> Path:
    """Write a synthetic vitest run shaped for the list/JSON/JUnit parsers."""
    monkeypatch.setenv("TDT_VITEST_NODE_VERSION", "v20.0.0-test")
    (work / FILE).parent.mkdir(parents=True, exist_ok=True)
    (work / FILE).write_text("// synthetic fixture\n", encoding="utf-8")
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir(parents=True)

    discovery = [
        {
            "name": _full_name(title),
            "file": FILE,
            "location": {"line": line, "column": column},
        }
        for title, line, column, _s, _j, _d in CASES
    ]
    (run_dir / "native" / "vitest-list.json").write_text(json.dumps(discovery), encoding="utf-8")
    if with_native:
        _write_native_json(run_dir, with_failure_message=with_failure_message)
    junit_cases = []
    for title, _line, _col, status, _j, duration in CASES:
        inner = ""
        if status == "failed":
            inner = '<failure message="failed">failed</failure>'
        elif status == "skipped":
            inner = "<skipped/>"
        junit_cases.append(
            f'<testcase classname="{FILE}" name="{_full_name(title)}" '
            f'time="{duration / 1000:.3f}">{inner}</testcase>'
        )
    junit = (
        '<testsuites tests="3" failures="1" errors="0" skipped="1">'
        '<testsuite name="example.test.ts" tests="3" failures="1" errors="0" skipped="1">'
        + "".join(junit_cases)
        + "</testsuite></testsuites>"
    )
    (run_dir / "native" / "vitest.junit.xml").write_text(junit, encoding="utf-8")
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
                "command": ["vitest", "run"],
                "exit": 1,
                "started_utc": STARTED,
                "finished_at": "2026-01-01T11:00:01.000000Z",
                "runner_versions": {},
                "vitest": {"versions": vitest_versions(work)},
            }
        ),
        encoding="utf-8",
    )
    events = [
        {
            "kind": "run.exit",
            "run": RUN_ID,
            "stage": "verify",
            "pid": 4242,
            "local_sequence": 1,
            "ts_utc": STARTED,
            "mono_ms": 100,
            "payload": {"exit": 1, "termination": None, "wall_ms": 120},
        }
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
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
                    "parameters": {"TDT_FOO": "bar"},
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


def _work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def _query_all(conn: Any, sql: str) -> list[tuple[Any, ...]]:
    return list(conn.execute(sql).fetchall())


def test_vitest_ingest_populates_lake_and_is_idempotent(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert lake.INGESTORS["vitest"] is lake_ingest.ingest_vitest_run
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)

    built = build_summary(run_dir, cwd=work, require_published=False)
    assert [unit["status"] for unit in built["units"]] == ["passed", "failed", "skipped"]
    assert LEAKED_VALUE not in json.dumps(built)  # summary stays fingerprint-only

    assert lake.ingest_run(run_dir) == RUN_ID
    assert lake.ingest_run(run_dir) == RUN_ID

    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1
        run = conn.execute(
            "SELECT stage, exit_code, verdict, passed, failed, skipped, xfail, host FROM runs"
        ).fetchone()
        assert run == ("verify", 1, "red", 1, 1, 1, 0, "testhost")
        rows = _query_all(
            conn,
            "SELECT nodeid, file, line, outcome, reason_code, signature, setup_ms, "
            "call_ms, teardown_ms, total_ms, attempt, skip_reason, name_fingerprint "
            "FROM test_results ORDER BY line",
        )
        assert [row[3] for row in rows] == ["passed", "failed", "skipped"]
        for row, (title, line, column, _s, _j, duration) in zip(rows, CASES, strict=True):
            assert row[0] == unit_key(_full_name(title), FILE, line, column, "")
            assert row[1:3] == (FILE, line)
            assert row[9] == duration
            assert row[6:9] == (None, None, None)
            assert row[10] == 1
            assert row[11] is None
            assert row[12] == name_fingerprint(_full_name(title))
        assert rows[0][4:6] == ("ok", None)
        assert rows[1][4] == "assertion"
        assert rows[1][5] is not None and len(rows[1][5]) == 16
        assert rows[2][4:6] == ("SKIPPED", None)

        signatures = _query_all(conn, "SELECT normalized, sample, seen_count FROM signatures")
        assert len(signatures) == 1
        normalized, sample, seen_count = signatures[0]
        assert seen_count == 1
        for text in (normalized, sample):
            assert len(text) <= 120
            assert LEAKED_VALUE not in text
            assert "<redacted>" in text
            assert SECRET_REPO not in text
            assert "y" * 150 not in text
        assert sample.startswith("example.test.ts:42: AssertionError: token <redacted>")
        assert len(sample) == 120  # long body truncated at the lake bound

        env = conn.execute(
            "SELECT python_version, pillow_version, corpus_present, "
            "model_files_present, parameters FROM env_snapshots"
        ).fetchone()
        assert env == ("3.13.0", "11.0.0", True, True, '{"TDT_FOO":"bar"}')
        git = conn.execute("SELECT sha, branch, dirty, subject FROM git_snapshots").fetchone()
        assert git == ("b" * 40, "feat/x", False, "feat: x")
    finally:
        conn.close()


def test_vitest_missing_failure_message_rows_without_signature(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch, with_failure_message=False)
    assert lake.ingest_run(run_dir) == RUN_ID
    conn = lake.connect(read_only=True)
    try:
        failed = conn.execute(
            "SELECT outcome, signature FROM test_results WHERE outcome = 'failed'"
        ).fetchall()
        assert failed == [("failed", None)]  # fail-soft: one unsigned failure, counted
        assert conn.execute("SELECT COUNT(*) FROM signatures").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0] == 3
    finally:
        conn.close()


def test_pre_fingerprint_column_db_migrates(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import duckdb

    work = _work(tmp_path, monkeypatch)
    raw = duckdb.connect(str(lake.lake_path()))
    try:
        # Intentional pre-name_fingerprint schema: in-place migration is
        # the point — do not modernize to seedutil/ensure_schema.
        raw.execute(
            "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
            " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
            " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
            " attempt INTEGER, skip_reason VARCHAR, PRIMARY KEY (run_id, nodeid))"
        )
        raw.execute(
            "INSERT INTO test_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "legacy-run",
                "tests/old.py::test_old",
                "tests/old.py",
                1,
                "passed",
                "ok",
                None,
                None,
                None,
                None,
                None,
                1,
                None,
            ),
        )
    finally:
        raw.close()

    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)
    assert lake.ingest_run(run_dir) == RUN_ID

    conn = lake.connect(read_only=True)
    try:
        legacy = conn.execute(
            "SELECT outcome, name_fingerprint FROM test_results WHERE run_id = 'legacy-run'"
        ).fetchone()
        assert legacy == ("passed", None)
        migrated = conn.execute(
            "SELECT COUNT(*) FROM test_results WHERE name_fingerprint IS NOT NULL"
        ).fetchone()[0]
        assert migrated == 3
    finally:
        conn.close()


def test_fingerprint_covers_native_vitest_json_and_late_arrival_reopens(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch, with_native=False)
    before = lake._fingerprint_run(run_dir)

    assert lake.ingest_all_pending() == [RUN_ID]
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0] == 0
    finally:
        conn.close()

    _write_native_json(run_dir)
    assert lake._fingerprint_run(run_dir) != before
    assert lake.ingest_all_pending() == [RUN_ID]
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0] == 3
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Observer reporter artifact (native/vitest-observer.json): skip notes +
# attempt arrays join summary units by (file, name fingerprint). Absence or
# malformation must never change the rows ingest writes without it.
# ---------------------------------------------------------------------------
SKIP_NOTE = f"needs seeded DB at {SECRET_REPO}/{FILE} token {LEAKED_VALUE} " + "x" * 200


def _write_observer(run_dir: Path, entries: Any) -> None:
    (run_dir / "native" / "vitest-observer.json").write_text(json.dumps(entries), encoding="utf-8")


def _observer_entries() -> list[dict[str, Any]]:
    return [
        {
            "file": FILE,
            "name": _full_name("skips"),
            "state": "skipped",
            "note": SKIP_NOTE,
            "mode": "skip",
            "attempts": [{"state": "skipped", "errors": []}],
        },
        {
            "file": FILE,
            "name": _full_name("fails"),
            "state": "failed",
            "note": None,
            "mode": "run",
            "attempts": [
                {"state": "failed", "errors": [{"message": "boom-1 " + "y" * 600}]},
                {"state": "failed", "errors": [{"message": "boom-2"}]},
                {"state": "failed", "errors": [{"message": "boom-3"}]},
            ],
        },
        {
            # A note on a non-skipped unit must never stick as skip_reason,
            # but its attempt count still joins.
            "file": FILE,
            "name": _full_name("passes"),
            "state": "passed",
            "note": "should not stick",
            "mode": "run",
            "attempts": [
                {"state": "passed", "errors": []},
                {"state": "passed", "errors": []},
            ],
        },
    ]


def _rows_by_line(conn: Any) -> dict[int, tuple[Any, ...]]:
    rows = _query_all(
        conn,
        "SELECT line, outcome, attempt, skip_reason FROM test_results ORDER BY line",
    )
    return {row[0]: row for row in rows}


def test_vitest_observer_join_sets_skip_reason_and_attempt_counts(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)
    _write_observer(run_dir, _observer_entries())

    assert lake.ingest_run(run_dir) == RUN_ID
    conn = lake.connect(read_only=True)
    try:
        rows = _rows_by_line(conn)
        passed, failed, skipped = rows[10], rows[20], rows[30]
        assert passed[1:] == ("passed", 2, None)
        assert failed[1] == "failed" and failed[2] == 3 and failed[3] is None
        assert skipped[1] == "skipped" and skipped[2] == 1
        note = skipped[3]
        assert note is not None and len(note) <= 120
        assert note == lake_ingest._scrub_sample(SKIP_NOTE)
        assert LEAKED_VALUE not in note
        assert SECRET_REPO not in note
        assert "x" * 150 not in note
    finally:
        conn.close()


def test_vitest_observer_malformed_json_fail_soft_rows_intact(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)
    (run_dir / "native" / "vitest-observer.json").write_text("{not json", encoding="utf-8")

    assert lake.ingest_run(run_dir) == RUN_ID
    conn = lake.connect(read_only=True)
    try:
        rows = _rows_by_line(conn)
        assert [rows[line][1:] for line in (10, 20, 30)] == [
            ("passed", 1, None),
            ("failed", 1, None),
            ("skipped", 1, None),
        ]
    finally:
        conn.close()


def test_vitest_observer_wrong_shape_entries_ignored(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)
    _write_observer(
        run_dir,
        {
            "file": FILE,
            "name": _full_name("skips"),
            "note": "dict, not a list",
            "attempts": [{"state": "skipped", "errors": []}],
        },
    )
    assert lake.ingest_run(run_dir) == RUN_ID
    conn = lake.connect(read_only=True)
    try:
        rows = _rows_by_line(conn)
        assert rows[30][1:] == ("skipped", 1, None)
    finally:
        conn.close()

    _write_observer(
        run_dir,
        [
            "junk",
            {"file": FILE},
            {"name": _full_name("skips"), "note": "no file"},
            {"file": FILE, "name": 42, "note": "bad name"},
            {
                "file": FILE,
                "name": _full_name("skips"),
                "note": "kept",
                "attempts": "not-a-list",
            },
        ],
    )
    assert lake.ingest_run(run_dir) == RUN_ID
    conn = lake.connect(read_only=True)
    try:
        rows = _rows_by_line(conn)
        assert rows[30][1:] == ("skipped", 1, "kept")
    finally:
        conn.close()


def test_fingerprint_covers_vitest_observer_json_and_late_arrival_reopens(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _work(tmp_path, monkeypatch)
    run_dir = seed_vitest_run(work, home / RUN_ID, monkeypatch)
    assert lake.ingest_run(run_dir) == RUN_ID
    before = lake._fingerprint_run(run_dir)

    _write_observer(run_dir, _observer_entries())
    assert lake._fingerprint_run(run_dir) != before
    assert lake.ingest_all_pending() == [RUN_ID]
    conn = lake.connect(read_only=True)
    try:
        rows = _rows_by_line(conn)
        assert rows[20][2] == 3
        assert rows[30][3] == lake_ingest._scrub_sample(SKIP_NOTE)
    finally:
        conn.close()
