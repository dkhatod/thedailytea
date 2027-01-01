"""Falsifiers for lake federation (step 1+2): whole-lake merge + `ingest --from`.

Spike verdict (judge-scale copies): ATTACH merge with named-column
intersection + ensure_schema-first + post-merge signature refresh merges
46,527 rows in 0.1s with verdicts intact, while the run-dir path degrades
verdicts (red -> unknown) and costs ~30s/1.75GB. So the lake file is the
merge unit; run dirs are only a fallback when no lake file is present.

Merge semantics under test: first writer wins (INSERT OR IGNORE), PK
collisions with differing payload are counted as conflicts and never
raise, signatures are value-reconciled by a post-merge refresh, the
operator-local friction_filed table never travels, and selection_runs
travels so a truth run in another lake can judge it.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
sys.path.insert(0, str(ROOT))

from tools.test_visibility import cli, impact_numbers, lake  # noqa: E402

# Shared lake seeding, loaded by path: pytest's importlib mode never puts
# this directory on sys.path (see test_schemathesis_app.py).
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_run = _seedutil.insert_run

SIG = "sig-failure-1"


def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    """Point VISIBILITY_HOME at tmp_path/<name>/runs; lake sits beside it."""
    runs = tmp_path / name / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return runs


def _seed_run_rows(
    conn,
    run_id: str,
    *,
    verdict: str = "red",
    outcome: str = "failed",
    total_ms: int = 100,
    signature: str | None = SIG,
) -> None:
    """One run fully represented across every merged table (named inserts)."""
    insert_run(
        conn,
        run_id=run_id,
        started_at="2026-01-01T10:00:00",
        finished_at="2026-01-01T10:05:00",
        stage="suite",
        exit_code=1 if verdict == "red" else 0,
        verdict=verdict,
        passed=1,
        failed=1,
        skipped=0,
        xfail=0,
        host="mac",
    )
    insert_result(
        conn,
        run_id=run_id,
        nodeid="tests/test_a.py::test_fail",
        file="tests/test_a.py",
        line=20,
        outcome=outcome,
        reason_code="assertion" if outcome == "failed" else "ok",
        signature=signature,
        setup_ms=1,
        call_ms=total_ms - 2,
        teardown_ms=1,
        total_ms=total_ms,
        attempt=1,
        skip_reason=None,
    )
    insert_result(
        conn,
        run_id=run_id,
        nodeid="tests/test_a.py::test_pass",
        file="tests/test_a.py",
        line=10,
        outcome="passed",
        reason_code="ok",
        signature=None,
        setup_ms=1,
        call_ms=8,
        teardown_ms=1,
        total_ms=10,
        attempt=1,
        skip_reason=None,
    )
    if signature:
        # Deliberately stale: refresh must correct seen_count/first/last.
        conn.execute(
            "INSERT INTO signatures (signature, normalized, sample,"
            " first_run, last_run, seen_count) VALUES (?, ?, ?, ?, ?, ?)",
            [signature, "normalized-x", "sample-x", "stale", "stale", 99],
        )
    conn.execute(
        "INSERT INTO env_snapshots (run_id, python_version, pillow_version,"
        " platform, corpus_present, model_files_present, parameters, extra)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [run_id, "3.13.0", "11.0.0", "mac", True, True, "{}", "{}"],
    )
    conn.execute(
        "INSERT INTO git_snapshots (run_id, sha, branch, dirty, subject,"
        " committed_at) VALUES (?, ?, ?, ?, ?, ?)",
        [run_id, "b" * 40, "feat/x", False, "feat: x", "2026-01-01T09:00:00"],
    )
    conn.execute(
        "INSERT INTO spans (job_id, stage, duration_ms, outcome, source_id,"
        " ended_unix_ms) VALUES (?, ?, ?, ?, ?, ?)",
        [run_id, "suite", 5000, "failed", "test", 1700000000000],
    )
    conn.execute(
        "INSERT INTO test_coverage (run_id, nodeid, source_file, line_ranges, sha)"
        " VALUES (?, ?, ?, ?, ?)",
        [run_id, "tests/test_a.py::test_fail", "tests/test_a.py", [20, 21], "c" * 64],
    )
    conn.execute(
        "INSERT INTO coverage_runs (run_id, ok, collected_at) VALUES (?, ?, ?)",
        [run_id, True, "2026-01-01T10:05:00"],
    )
    conn.execute(
        "INSERT INTO friction_filed (signature, filed_at, note) VALUES (?, ?, ?)",
        [SIG, "2026-01-02T00:00:00", "filed locally"],
    )
    conn.execute(
        "INSERT INTO selection_runs (run_id, pr, base_sha, head_sha,"
        " selected_nodeids, reasons, changed_files, mode, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            run_id,
            "local",
            "a" * 40,
            "b" * 40,
            ["tests/test_a.py::test_fail"],
            ["changed"],
            [],
            "coverage",
            "2026-01-01T09:00:00",
        ],
    )


def _build_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, run_id: str = "srcrun01", **kwargs
) -> Path:
    """Build a source lake under its own home; return the lake file path."""
    _home(tmp_path, monkeypatch, "source")
    conn = lake.connect()
    try:
        _seed_run_rows(conn, run_id, **kwargs)
    finally:
        conn.close()
    return lake.lake_path()


def _target_conn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _home(tmp_path, monkeypatch, "target")
    return lake.connect()


def _one(conn, sql: str, params=None):
    return conn.execute(sql, params or []).fetchone()[0]


def test_merge_file_counts_verdict_and_signature_refresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _build_source(tmp_path, monkeypatch)
    conn = _target_conn(tmp_path, monkeypatch)
    try:
        merged = lake.merge_lake_file(source, conn=conn)
        assert merged["runs"] == 1
        assert merged["test_results"] == 2
        assert merged["signatures"] == 1
        assert merged["env_snapshots"] == 1
        assert merged["git_snapshots"] == 1
        assert merged["spans"] == 1
        assert merged["test_coverage"] == 1
        assert merged["coverage_runs"] == 1
        assert merged["conflicts"] == {"runs": 0, "test_results": 0}
        # Verdict preserved verbatim (the run-dir path is known to lose it).
        assert _one(conn, "SELECT verdict FROM runs WHERE run_id='srcrun01'") == "red"
        assert (
            _one(conn, "SELECT outcome FROM test_results WHERE nodeid LIKE '%test_fail'")
            == "failed"
        )
        # Stale source seen_count=99 corrected by the post-merge refresh.
        row = conn.execute(
            "SELECT seen_count, first_run, last_run FROM signatures WHERE signature=?",
            [SIG],
        ).fetchone()
        assert row == (1, "srcrun01", "srcrun01")
    finally:
        conn.close()


def test_merge_conflict_first_writer_wins_never_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _build_source(tmp_path, monkeypatch, run_id="dup00001")
    conn = _target_conn(tmp_path, monkeypatch)
    try:
        _seed_run_rows(
            conn, "dup00001", verdict="green", outcome="passed", total_ms=10, signature=None
        )
        merged = lake.merge_lake_file(source, conn=conn)
        assert merged["runs"] == 0
        assert merged["test_results"] == 0
        assert merged["conflicts"]["runs"] == 1
        assert merged["conflicts"]["test_results"] == 1
        # First writer (target) kept every contested byte.
        assert _one(conn, "SELECT verdict FROM runs WHERE run_id='dup00001'") == "green"
        assert (
            _one(
                conn,
                "SELECT outcome || '/' || total_ms FROM test_results"
                " WHERE nodeid LIKE '%test_fail'",
            )
            == "passed/10"
        )
        # The source-only signature row was reconciled away by refresh:
        # its only test_results row never landed, so it is an orphan.
        assert _one(conn, "SELECT COUNT(*) FROM signatures WHERE signature=?", [SIG]) == 0
    finally:
        conn.close()


def test_merge_second_time_is_idempotent_zero_additions_zero_conflicts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _build_source(tmp_path, monkeypatch)
    conn = _target_conn(tmp_path, monkeypatch)
    try:
        first = lake.merge_lake_file(source, conn=conn)
        assert first["runs"] == 1 and first["test_results"] == 2
        second = lake.merge_lake_file(source, conn=conn)
        for table in (
            "runs",
            "test_results",
            "signatures",
            "env_snapshots",
            "git_snapshots",
            "spans",
            "test_coverage",
            "coverage_runs",
        ):
            assert second[table] == 0, table
        # Identical payloads collide without differing: not conflicts.
        assert second["conflicts"] == {"runs": 0, "test_results": 0}
        assert _one(conn, "SELECT COUNT(*) FROM runs") == 1
        assert _one(conn, "SELECT COUNT(*) FROM test_results") == 2
    finally:
        conn.close()


def test_merge_carries_selection_runs_for_escape_join_and_excludes_friction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _build_source(tmp_path, monkeypatch)
    conn = _target_conn(tmp_path, monkeypatch)
    try:
        merged = lake.merge_lake_file(source, conn=conn)
        assert "friction_filed" not in merged
        assert merged["selection_runs"] == 1
        assert _one(conn, "SELECT COUNT(*) FROM friction_filed") == 0
        assert _one(conn, "SELECT COUNT(*) FROM selection_runs") == 1
        insert_run(
            conn,
            run_id="truth01",
            started_at="2026-01-01T10:00:00",
            finished_at="2026-01-01T10:05:00",
            stage="land-suite",
            exit_code=0,
            verdict="green",
            passed=1,
            failed=0,
            skipped=0,
            xfail=0,
            host="mac",
        )
        conn.execute(
            "INSERT INTO git_snapshots VALUES (?, ?, ?, ?, ?, ?)",
            ["truth01", "b" * 40, "feat/x", False, "feat: x", "2026-01-01T09:00:00"],
        )
        insert_result(
            conn,
            run_id="truth01",
            nodeid="tests/test_a.py::test_fail",
            file="tests/test_a.py",
            line=20,
            outcome="failed",
            reason_code="ok",
            signature="sig-federation",
            setup_ms=1,
            call_ms=8,
            teardown_ms=1,
            total_ms=10,
            attempt=1,
            skip_reason=None,
        )
        report = impact_numbers.escape_report(conn)
        assert (report["selections"], report["judged"], report["escaped"]) == (1, 1, 0), report
    finally:
        conn.close()


def test_merge_schema_skew_source_missing_columns_and_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hand-DDL source: no skip_reason/name_fingerprint, no spans/coverage.

    Named-column intersection must merge what exists, NULL the rest, and
    never choke on tables the older lake simply does not have.
    """
    _home(tmp_path, monkeypatch, "source")
    source = tmp_path / "source" / "visibility.duckdb"
    source.parent.mkdir(parents=True, exist_ok=True)
    raw = duckdb.connect(str(source))
    try:
        # Intentional pre-migration schema (no skip_reason/name_fingerprint/
        # total_us, no spans/coverage tables): the skew is the point of this
        # test — do not modernize these hand DDLs to seedutil/ensure_schema.
        raw.execute(
            "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
            " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER,"
            " verdict VARCHAR, passed INTEGER, failed INTEGER, skipped INTEGER,"
            " xfail INTEGER, host VARCHAR)"
        )
        raw.execute(
            "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR,"
            " file VARCHAR, line INTEGER, outcome VARCHAR, reason_code VARCHAR,"
            " signature VARCHAR, setup_ms BIGINT, call_ms BIGINT,"
            " teardown_ms BIGINT, total_ms BIGINT, attempt INTEGER,"
            " PRIMARY KEY (run_id, nodeid))"
        )
        raw.execute(
            "CREATE TABLE signatures (signature VARCHAR PRIMARY KEY,"
            " normalized VARCHAR, sample VARCHAR, first_run VARCHAR,"
            " last_run VARCHAR, seen_count BIGINT)"
        )
        raw.execute(
            "INSERT INTO runs VALUES ('oldrun01', '2025-01-01T10:00:00',"
            " '2025-01-01T10:05:00', 'suite', 1, 'red', 0, 1, 0, 0, 'mac')"
        )
        raw.execute(
            "INSERT INTO test_results VALUES ('oldrun01',"
            " 'tests/test_a.py::test_fail', 'tests/test_a.py', 20, 'failed',"
            " 'assertion', 'sig-old', 1, 9, 1, 11, 1)"
        )
        raw.execute(
            "INSERT INTO signatures VALUES ('sig-old', 'n', 's', 'oldrun01', 'oldrun01', 1)"
        )
    finally:
        raw.close()

    conn = _target_conn(tmp_path, monkeypatch)
    try:
        merged = lake.merge_lake_file(source, conn=conn)
        assert merged["runs"] == 1
        assert merged["test_results"] == 1
        assert merged["spans"] == 0
        assert merged["test_coverage"] == 0
        row = conn.execute(
            "SELECT skip_reason, name_fingerprint FROM test_results WHERE run_id='oldrun01'"
        ).fetchone()
        assert row == (None, None)
        assert _one(conn, "SELECT verdict FROM runs WHERE run_id='oldrun01'") == "red"
    finally:
        conn.close()


def test_cli_ingest_from_file_prints_merged_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    source = _build_source(tmp_path, monkeypatch)
    _home(tmp_path, monkeypatch, "target")
    assert cli.main(["ingest", "--from", str(source)]) == 0
    out = capsys.readouterr().out.strip()
    assert out == f"merged={source} runs=+1 results=+2 conflicts=0"
    conn = lake.connect(read_only=True)
    try:
        assert _one(conn, "SELECT verdict FROM runs") == "red"
    finally:
        conn.close()


def test_cli_ingest_from_dir_prefers_lake_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    source = _build_source(tmp_path, monkeypatch)
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    lake_file = incoming / "visibility.duckdb"
    lake_file.write_bytes(source.read_bytes())
    _home(tmp_path, monkeypatch, "target")
    assert cli.main(["ingest", "--from", str(incoming)]) == 0
    out = capsys.readouterr().out.strip()
    assert out == f"merged={lake_file} runs=+1 results=+2 conflicts=0"


def test_cli_ingest_from_dir_copies_runs_then_ingests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    # Reuse the lake suite's seeded run (manifest+events+summary+snapshot).
    spec = importlib.util.spec_from_file_location(
        "test_visibility_lake_seed", HERE / "test_visibility_lake.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    incoming = tmp_path / "incoming"
    module.seed_run(incoming / "runs", "20260101T100000-fed00001")

    target_runs = _home(tmp_path, monkeypatch, "target")
    assert cli.main(["ingest", "--from", str(incoming)]) == 0
    out = capsys.readouterr().out.strip()
    assert out.startswith(f"merged={incoming} runs=+1 results=+3 conflicts=0")
    # Real copy landed under run_root(), then ingest folded it into the lake.
    assert (target_runs / "20260101T100000-fed00001" / "events.jsonl").is_file()
    conn = lake.connect(read_only=True)
    try:
        assert _one(conn, "SELECT verdict FROM runs") == "red"
        assert _one(conn, "SELECT COUNT(*) FROM test_results") == 3
    finally:
        conn.close()


def test_cli_ingest_unknown_args_are_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _home(tmp_path, monkeypatch, "target")
    assert cli.main(["ingest", "bogus"]) == 2
    assert cli.main(["ingest", "--from"]) == 2
    assert cli.main(["ingest", "--from", str(tmp_path / "nope")]) == 2
    assert cli.main(["ingest", "--nope", "x"]) == 2
    assert "merged=" not in capsys.readouterr().out


def test_merge_self_is_identity_noop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _build_source(tmp_path, monkeypatch)
    target_home = _home(tmp_path, monkeypatch, "target")
    conn = lake.connect()
    try:
        _seed_run_rows(conn, "ownrun01")
    finally:
        conn.close()
    merged = lake.merge_lake_file(lake.lake_path())
    assert merged["runs"] == 0
    assert merged["conflicts"] == {"runs": 0, "test_results": 0}
    # ...and via the CLI dir path (own home parent holds the target lake).
    assert cli.main(["ingest", "--from", str(target_home.parent)]) == 0
    out = capsys.readouterr().out.strip()
    assert out.endswith("runs=+0 results=+0 conflicts=0")
    conn = lake.connect(read_only=True)
    try:
        assert _one(conn, "SELECT COUNT(*) FROM runs") == 1
    finally:
        conn.close()


def test_cli_ingest_no_args_keeps_plain_output_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _home(tmp_path, monkeypatch, "target")
    assert cli.main(["ingest"]) == 0
    assert capsys.readouterr().out.splitlines()[:1] == ["ingested=0 receipts=0 spans=0 pruned=0"]
