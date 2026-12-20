"""Followups: vitest liveness on fresh heartbeat and read-only un-migrated lake reports."""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports  # noqa: E402
from tdt_test_visibility.summary import build_summary  # noqa: E402
from tdt_test_visibility.vitest import vitest_versions  # noqa: E402

FILE = "frontend/src/example.test.ts"
RUN_ID = "20261220T080000-deadbeef"
STARTED = "2026-12-20T08:00:00.000000Z"


def _event(kind: str, pid: int, sequence: int, ts: str, **extra: object) -> dict[str, object]:
    event: dict[str, object] = {
        "kind": kind,
        "run": RUN_ID,
        "stage": "verify",
        "pid": pid,
        "ppid": 1,
        "attempt": 1,
        "local_sequence": sequence,
        "ts_utc": ts,
        "mono_ms": sequence,
        "payload": {},
    }
    event.update(extra)
    return event


def _dead_pid() -> int:
    return 2**31 - 1


def _vitest_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pid: int) -> tuple[Path, Path]:
    work = tmp_path / f"work-{pid}"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("TDT_VITEST_NODE_VERSION", "v20.0.0-test")
    (work / FILE).parent.mkdir(parents=True)
    (work / FILE).write_text("// fixture\n", encoding="utf-8")
    run_dir = tmp_path / f"run-{pid}"
    (run_dir / "native").mkdir(parents=True)
    discovery = [{"name": "suite > waits", "file": FILE, "location": {"line": 1, "column": 1}}]
    (run_dir / "native" / "vitest-list.json").write_text(json.dumps(discovery), encoding="utf-8")
    outcome = {
        "success": False,
        "numTotalTests": 1,
        "numPassedTests": 0,
        "numFailedTests": 0,
        "numPendingTests": 1,
        "numTodoTests": 0,
        "testResults": [
            {
                "name": FILE,
                "assertionResults": [
                    {
                        "ancestorTitles": ["suite"],
                        "title": "waits",
                        "status": "pending",
                        "duration": 0,
                    }
                ],
            }
        ],
    }
    (run_dir / "native" / "vitest.json").write_text(json.dumps(outcome), encoding="utf-8")
    junit = (
        '<testsuites tests="1" failures="0" errors="0" skipped="0">'
        '<testsuite name="example.test.ts" tests="1" failures="0" errors="0" skipped="0">'
        f'<testcase classname="{FILE}" name="suite > waits" time="0.001"/>'
        "</testsuite></testsuites>"
    )
    (run_dir / "native" / "vitest.junit.xml").write_text(junit, encoding="utf-8")
    manifest = {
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
        "exit": None,
        "started_utc": STARTED,
        "finished_at": None,
        "runner_versions": {},
        "vitest": {"versions": vitest_versions(work)},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    now = datetime.now(UTC)
    earlier = (now - timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    just_now = now.isoformat().replace("+00:00", "Z")
    events = [
        _event("run.begin", pid, 1, earlier),
        _event("stage.begin", pid, 2, earlier),
        _event(
            "phase.begin",
            pid,
            3,
            earlier,
            phase="call",
            phase_id=f"{RUN_ID}:verify:1:{pid}:3",
        ),
        _event("heartbeat", pid, 4, just_now),
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return work, run_dir


def test_vitest_fresh_heartbeat_with_dead_observer_reads_killed_and_live_reads_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dead_work, dead_run = _vitest_run(tmp_path, monkeypatch, _dead_pid())
    dead = build_summary(dead_run, cwd=dead_work, require_published=False)
    assert dead["verdict"] == "killed"
    assert dead["counts"]["killed"] >= 1
    assert dead["counts"]["still_running"] == 0
    assert dead["killer"]["termination"] == "unreported"
    assert dead["units"][0]["status"] == "not_run"
    live_work, live_run = _vitest_run(tmp_path, monkeypatch, os.getpid())
    live = build_summary(live_run, cwd=live_work, require_published=False)
    assert live["verdict"] != "killed"
    assert live["counts"]["killed"] == 0
    assert live["units"][0]["status"] == "still_running"


def test_read_only_run_health_on_unmigrated_lake_names_schema_not_missing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "home" / "runs"))
    path = Path(lake.lake_path())
    path.parent.mkdir(parents=True)
    conn = duckdb.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
            " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER, verdict VARCHAR,"
            " passed INTEGER, failed INTEGER, skipped INTEGER, xfail INTEGER, host VARCHAR)"
        )
        conn.execute(
            "INSERT INTO runs VALUES ('r1', '2026-01-01T09:00:00',"
            " '2026-01-01T09:05:00', 'suite', 0, 'trustworthy', 2, 0, 0, 0, 'mac')"
        )
    finally:
        conn.close()
    rendered = reports.run_report("run-health")
    assert "Run health" in rendered
    assert "no lake file" not in rendered
    assert "killer" in rendered
    assert "schema" in rendered and "migrat" in rendered and "visibility-ingest" in rendered
    assert str(path) in rendered
    check = duckdb.connect(str(path), read_only=True)
    try:
        columns = {row[0] for row in check.execute("DESCRIBE runs").fetchall()}
    finally:
        check.close()
    assert "killer" not in columns
    writable = lake.connect()
    writable.close()
    after = reports.run_report("run-health")
    assert "Run health" in after
    assert "query failed" not in after
