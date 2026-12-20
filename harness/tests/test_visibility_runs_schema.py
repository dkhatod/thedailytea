"""Every `runs` writer names its columns through one insert owner, pinned to the migrated schema."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility import lake  # noqa: E402

RUN_COLUMNS = [
    "run_id",
    "started_at",
    "finished_at",
    "stage",
    "exit_code",
    "verdict",
    "passed",
    "failed",
    "skipped",
    "xfail",
    "host",
    "killer",
    "killer_reason",
    "killer_cap_s",
    "killer_cap_mb",
    "killer_peak_mb",
    "killed_s",
    "killed_count",
]

RECEIPT: dict[str, object] = {
    "ts": "2026-12-20T09:00:00Z",
    "seconds": 2,
    "peak_mb": 120,
    "cap_mb": 4000,
    "timeout_s": 600,
    "exit": 0,
    "sha": "abc1234def5678",
    "branch": "main",
    "dirty": False,
    "cmd": "uv run pytest -q",
}


def _run_dir(tmp_path: Path, run_id: str = "named-run") -> Path:
    run_dir = tmp_path / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "run": run_id,
                "stage": "verify-fast",
                "runner": "generic",
                "started_utc": "2026-12-20T09:00:00Z",
                "ended_utc": "2026-12-20T09:01:00Z",
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify-fast",
                "verdict": "green",
                "exit": 0,
                "counts": {"passed": 0, "failed": 0, "skipped": 0, "xfail": 0},
                "killer": {"termination": "exit", "exit": 0, "peak_mb": 12, "elapsed_s": 1.0},
            }
        ),
        encoding="utf-8",
    )
    events = [
        {
            "ts_utc": "2026-12-20T09:00:00Z",
            "kind": "run.begin",
            "run": run_id,
            "stage": "verify-fast",
            "payload": {"command_shape": "pytest"},
        },
        {
            "ts_utc": "2026-12-20T09:01:00Z",
            "kind": "run.exit",
            "run": run_id,
            "stage": "verify-fast",
            "payload": {
                "exit": 0,
                "wall_ms": 1000,
                "killer": {"termination": "exit", "exit": 0, "peak_mb": 12, "elapsed_s": 1.0},
            },
        },
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return run_dir


def test_every_runs_writer_goes_through_the_one_named_insert_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tdt_test_visibility import lake_receipts, lake_run_row

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    calls: list[dict[str, object]] = []
    real = lake_run_row.insert_run_row

    def spy(conn: object, values: dict[str, object]) -> None:
        calls.append(dict(values))
        real(conn, values)

    monkeypatch.setattr(lake_run_row, "insert_run_row", spy)
    run_dir = _run_dir(tmp_path)
    receipts = tmp_path / "receipts.jsonl"
    receipts.write_text(json.dumps(RECEIPT) + "\n", encoding="utf-8")

    assert lake.ingest_run(run_dir) == "named-run"
    conn = lake.connect()
    try:
        assert lake_receipts.ingest_receipts(conn, path=receipts) == 1
    finally:
        conn.close()

    assert len(calls) == 2
    assert list(calls[0]) == RUN_COLUMNS
    assert calls[1]["run_id"] and calls[1]["stage"] == lake_receipts.STAGE
    assert calls[1]["verdict"] == lake_receipts.VERDICT
    assert set(calls[1]) <= set(RUN_COLUMNS)
    conn = lake.connect(read_only=True)
    try:
        rows = conn.execute(
            "SELECT stage, killer, killed_count FROM runs ORDER BY stage"
        ).fetchall()
    finally:
        conn.close()
    assert rows == [("receipt", "exit", 0), ("verify-fast", "exit", 0)]


def _killed_run_dir(tmp_path: Path, run_id: str = "killed-run") -> Path:
    run_dir = tmp_path / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "run": run_id,
                "stage": "verify-fast",
                "runner": "generic",
                "started_utc": "2026-12-20T09:05:00Z",
                "ended_utc": "2026-12-20T09:05:04Z",
            }
        ),
        encoding="utf-8",
    )
    killer = {"termination": "cap", "cap_s": 2, "peak_mb": 64, "elapsed_s": 3.5}
    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify-fast",
                "verdict": "killed",
                "exit": 124,
                "counts": {"passed": 0, "failed": 0, "skipped": 0, "xfail": 0, "killed": 1},
                "killer": killer,
            }
        ),
        encoding="utf-8",
    )
    events = [
        {
            "ts_utc": "2026-12-20T09:05:00Z",
            "kind": "run.begin",
            "run": run_id,
            "stage": "verify-fast",
            "payload": {"command_shape": "pytest"},
        },
        {
            "ts_utc": "2026-12-20T09:05:04Z",
            "kind": "run.exit",
            "run": run_id,
            "stage": "verify-fast",
            "payload": {"exit": 124, "termination": "cap", "wall_ms": 3500, "killer": killer},
        },
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return run_dir


def _legacy_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    path = Path(lake.lake_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
            " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER, verdict VARCHAR,"
            " passed INTEGER, failed INTEGER, skipped INTEGER, xfail INTEGER, host VARCHAR)"
        )
        conn.execute(
            "INSERT INTO runs VALUES ('legacy', TIMESTAMP '2026-01-01 00:00:00',"
            " TIMESTAMP '2026-01-01 00:01:00', 'suite', 0, 'green', 1, 0, 0, 0, 'mac')"
        )
    finally:
        conn.close()
    return path


def test_fresh_and_migrated_lakes_share_the_full_runs_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "fresh" / "runs"))
    conn = lake.connect()
    try:
        columns = [row[0] for row in conn.execute("DESCRIBE runs").fetchall()]
    finally:
        conn.close()
    assert columns == RUN_COLUMNS
    assert len(columns) == 18

    _legacy_lake(tmp_path, monkeypatch)
    conn = lake.connect()
    try:
        migrated = [row[0] for row in conn.execute("DESCRIBE runs").fetchall()]
        legacy = conn.execute(
            "SELECT run_id, killer, killer_cap_s, killed_s, killed_count FROM runs"
        ).fetchall()
    finally:
        conn.close()
    assert migrated == RUN_COLUMNS
    assert legacy == [("legacy", None, None, None, None)]


def test_migrated_pre_killer_lake_ingests_clean_and_killed_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _legacy_lake(tmp_path, monkeypatch)
    clean = _run_dir(tmp_path, "clean-run")
    killed = _killed_run_dir(tmp_path)

    assert lake.ingest_run(clean) == "clean-run"
    assert lake.ingest_run(killed) == "killed-run"

    conn = lake.connect(read_only=True)
    try:
        columns = [row[0] for row in conn.execute("DESCRIBE runs").fetchall()]
        rows = conn.execute(
            "SELECT run_id, verdict, killer, killer_reason, killer_cap_s, killer_cap_mb,"
            " killer_peak_mb, killed_s, killed_count FROM runs ORDER BY run_id"
        ).fetchall()
    finally:
        conn.close()
    assert columns == RUN_COLUMNS
    assert rows == [
        ("clean-run", "green", "exit", None, None, None, 12, None, 0),
        ("killed-run", "killed", "cap", None, 2, None, 64, 3.5, 1),
        ("legacy", "green", None, None, None, None, None, None, None),
    ]
