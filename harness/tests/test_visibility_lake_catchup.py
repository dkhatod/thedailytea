"""Lake ingest catch-up, freshness and corrupt-line handling."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = ROOT / "harness" / "bin"
SCRIPTS = ROOT / "scripts"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TOOL_DIR) not in sys.path:
    sys.path.append(str(TOOL_DIR))
if str(SCRIPTS) not in sys.path:
    sys.path.append(str(SCRIPTS))

from tdt_test_visibility import (  # noqa: E402
    cli,
    lake,
    lake_catchup,
    lake_freshness,
    lake_receipts,
    run_cache,
)
from tdt_test_visibility.lake_receipt_fields import receipt_run_id  # noqa: E402

from harness.core import proc  # noqa: E402

SHA = "a" * 40
FILE = "scripts/tests/test_mod.py"
N1 = f"{FILE}::test_one"
ENV: dict[str, Any] = {
    "python_version": "3.13.1",
    "pillow_version": "11.0.0",
    "platform": "macOS-test",
    "corpus_present": False,
    "model_files_present": False,
    "parameters": {"TDT_FOO": "1"},
}
BASE_RECEIPT: dict[str, Any] = {
    "seconds": 4,
    "peak_mb": 50,
    "cap_mb": 900,
    "timeout_s": 60,
    "exit": 0,
    "sha": SHA,
    "branch": "lane/test",
    "dirty": False,
    "cmd": "uv run python scripts/pytest_counts.py x.py -q",
}


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    runs.mkdir()
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return tmp_path


def receipt(ts: str, **over: Any) -> dict[str, Any]:
    return {**BASE_RECEIPT, "ts": ts, **over}


def receipts_file(home: Path) -> Path:
    return home / "runs" / "receipts.jsonl"


def seed_green(home: Path) -> None:
    conn = lake.connect()
    try:
        conn.execute(
            "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
            " passed, failed, skipped, xfail, host) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [
                "r1",
                "2026-01-01 10:00:00",
                "2026-01-01 10:01:00",
                "verify-changed",
                0,
                "green",
                1,
                0,
                0,
                0,
                "test",
            ],
        )
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, branch, dirty, subject, committed_at)"
            " VALUES (?,?,?,?,?,?)",
            ["r1", SHA, "lane/test", False, "x", "2026-01-01 10:00:00"],
        )
        conn.execute(
            "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
            " corpus_present, model_files_present, parameters, extra)"
            " VALUES (?,?,?,?,?,?,?,?)",
            [
                "r1",
                ENV["python_version"],
                ENV["pillow_version"],
                ENV["platform"],
                ENV["corpus_present"],
                ENV["model_files_present"],
                json.dumps(ENV["parameters"]),
                "{}",
            ],
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
            " signature, total_ms) VALUES (?,?,?,?,?,?,?,?)",
            ["r1", N1, FILE, 1, "passed", None, "", 1],
        )
    finally:
        conn.close()


def pending_run(
    home: Path,
    run_id: str = "20260101T110000-deadbeef",
    started: str = "2026-01-01T11:00:00Z",
) -> Path:
    run_dir = home / "runs" / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify-changed",
                "attempt": 1,
                "git_sha": SHA,
                "runner": "pytest",
                "is_pytest": True,
                "started_utc": started,
            }
        ),
        encoding="utf-8",
    )
    return run_dir


def test_corrupt_line_is_skipped_counted_and_warned_without_blocking_valid_receipts(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    conn = lake.connect()
    path = receipts_file(home)
    first = receipt("2026-12-20T10:00:00Z")
    second = receipt("2026-12-20T10:05:00Z", exit=1)
    path.write_text(
        json.dumps(first) + "\n" + '{"ts":"broken\n' + json.dumps(second) + "\n",
        encoding="utf-8",
    )
    try:
        assert lake_receipts.ingest_receipts(conn) == 2
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 2
        assert conn.execute(
            "SELECT rows, unparsed, runs_indexed FROM receipt_sources"
        ).fetchone() == (2, 1, 2)
    finally:
        conn.close()
    warning = capsys.readouterr().err
    assert "unparsed" in warning
    assert "1" in warning


def test_partial_ingest_catches_up_only_new_rows_idempotently_and_keeps_provenance(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = receipts_file(home)
    first = receipt("2026-12-20T10:00:00Z")
    second = receipt("2026-12-20T10:05:00Z", exit=1)
    path.write_text(json.dumps(first) + "\n", encoding="utf-8")
    conn = lake.connect()
    try:
        assert lake_receipts.ingest_receipts(conn) == 1
    finally:
        conn.close()
    path.write_text(
        json.dumps(first) + "\n" + "not-json\n" + json.dumps(second) + "\n",
        encoding="utf-8",
    )
    pending_run(home)
    first_pass = lake_catchup.catch_up()
    second_pass = lake_catchup.catch_up()
    assert first_pass.runs == ["20260101T110000-deadbeef"]
    assert first_pass.receipts == 1
    assert second_pass.runs == []
    assert second_pass.receipts == 0
    conn = lake.connect()
    try:
        ids = sorted(row[0] for row in conn.execute("SELECT run_id FROM runs").fetchall())
        receipt_ids = sorted([receipt_run_id(first), receipt_run_id(second)])
        assert [one for one in ids if one.startswith("receipt-")] == receipt_ids
        assert conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0] == 0
        assert conn.execute("SELECT unparsed FROM receipt_sources").fetchone()[0] == 1
    finally:
        conn.close()


def test_freshness_reports_lag_pending_receipts_unparsed_lines_and_heals(
    home: Path,
) -> None:
    path = receipts_file(home)
    first = receipt("2026-12-20T10:00:00Z")
    path.write_text(json.dumps(first) + "\n", encoding="utf-8")
    conn = lake.connect()
    try:
        lake_receipts.ingest_receipts(conn)
    finally:
        conn.close()
    path.write_text(
        json.dumps(first)
        + "\n"
        + "broken-line\n"
        + json.dumps(receipt("2026-12-20T12:00:00Z"))
        + "\n",
        encoding="utf-8",
    )
    fresh = lake_freshness.measure()
    assert fresh.pending_receipts == 1
    assert fresh.unparsed_lines == 1
    assert fresh.lag_seconds >= 7200
    assert fresh.lagging is True
    warning = fresh.warning()
    assert "observer warning" in warning
    assert "receipt" in warning
    assert "unparsed" in warning
    lake_catchup.catch_up()
    healed = lake_freshness.measure()
    assert healed.pending_receipts == 0
    assert healed.lag_seconds == 0


def test_pruned_run_dir_is_not_pending_or_reingested(home: Path) -> None:
    first = "20260101T100000-aaaa0001"
    second = "20260101T110000-bbbb0002"
    pending_run(home, first, "2026-01-01T10:00:00Z")
    pending_run(home, second, "2026-01-01T11:00:00Z")
    assert sorted(lake.ingest_all_pending()) == [first, second]
    conn = lake.connect()
    try:
        assert lake.prune_lake(conn, keep_runs=1, max_age_days=90) == 1
    finally:
        conn.close()
    fresh = lake_freshness.measure()
    assert fresh.pending_runs == 0
    assert fresh.warning() == ""
    assert lake.ingest_all_pending() == []


def test_freshness_surfaces_pending_run_and_last_ingest_error(home: Path) -> None:
    lake.connect().close()
    pending_run(home)
    lake_freshness.record_attempt(False, "duckdb lock held")
    fresh = lake_freshness.measure()
    assert fresh.pending_runs == 1
    assert fresh.last_error == "duckdb lock held"
    assert fresh.lagging is True
    warning = fresh.warning()
    assert "pending run" in warning or "run(s) un-ingested" in warning
    assert "duckdb lock held" in warning


def test_auto_ingest_folds_receipts_even_when_run_ingest_fails(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = receipts_file(home)
    path.write_text(json.dumps(receipt("2026-12-20T10:00:00Z")) + "\n", encoding="utf-8")

    def boom() -> list[str]:
        raise RuntimeError("run ingest boom")

    monkeypatch.setattr(lake, "ingest_all_pending", boom)
    cli._auto_ingest()
    err = capsys.readouterr().err
    assert "run ingest boom" in err
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM runs WHERE stage = 'receipt'").fetchone()[0] == 1
    finally:
        conn.close()


def test_observe_ingest_surfaces_health_fields_and_corrupt_warning(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lake.connect().close()
    path = receipts_file(home)
    path.write_text(
        json.dumps(receipt("2026-12-20T10:00:00Z")) + "\n" + "not-json\n",
        encoding="utf-8",
    )
    rc = cli._ingest_command([])
    out, err = capsys.readouterr()
    assert rc == 0
    assert "ingested=0 receipts=1" in out
    assert "pending_receipts=0" in out
    assert "pending_runs=0" in out
    assert "unparsed_lines=1" in out
    assert "unparsed" in err
    assert cli._ingest_command([]) == 0


def test_run_cache_refuses_hit_when_a_pending_run_could_poison_green(home: Path) -> None:
    seed_green(home)
    pending_run(home)
    plan = run_cache.check(
        ROOT,
        (FILE,),
        head=lambda _root: (SHA, True),
        env=ENV,
        collect=lambda _root, _files: {FILE: {N1}},
    )
    assert plan.hit is False
    assert "ingest lag" in plan.reason
    assert plan.pending_runs == 1
    assert plan.lag_seconds > 0


def test_run_cache_exposes_pending_receipt_warning_on_hit(home: Path) -> None:
    seed_green(home)
    receipts_file(home).write_text(
        json.dumps(receipt("2026-12-20T10:00:00Z")) + "\n", encoding="utf-8"
    )
    plan = run_cache.check(
        ROOT,
        (FILE,),
        head=lambda _root: (SHA, True),
        env=ENV,
        collect=lambda _root, _files: {FILE: {N1}},
    )
    assert plan.hit is True
    assert plan.pending_receipts == 1
    assert plan.warning


def test_kit_guarded_run_auto_ingests_its_receipt(home: Path) -> None:
    lake.connect().close()
    env = {key: value for key, value in os.environ.items() if key != "MEMGUARD_RECEIPTS"}
    env.update(
        {
            "VISIBILITY_HOME": str(home / "runs"),
            "MEMGUARD_QUIET": "1",
            "MEMGUARD_KIT": "log-lint",
        }
    )
    done = proc.run(
        ("sh", str(ROOT / "scripts" / "memguard.sh"), "512", "30", "true"),
        cwd=ROOT,
        env=env,
        timeout=120,
    )
    assert done.code == 0, done.stderr
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM runs WHERE stage = 'receipt'").fetchone()[0] == 1
    finally:
        conn.close()
