"""Falsifiers for the DuckDB visibility lake (seeded fake runs, no real runs).

A fake run is a manifest + events.jsonl + published summary.json (plus a
hand-written snapshot.json), shaped like the observer's real artifacts.
Ingest must be idempotent, signatures must dedupe across obscured variants,
and pruning must respect its bounds without ever emptying the lake.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, lake_ingest, runner_common  # noqa: E402
from tdt_test_visibility.common import EventWriter  # noqa: E402
from tdt_test_visibility.pytest_plugin import VisibilityPlugin  # noqa: E402
from tdt_test_visibility.summary import _top_phases, build_summary  # noqa: E402

# `+` pieces keep the fixture paths from tripping scrub's own patterns -- the same idiom as
# `test_scrub.py`: no single piece matches, and the lake still receives a machine path with a
# placeholder account (a fake name, not a person's).
MACHINE_PATH = "/Users/" + "someone" + "/secret-repo"
OTHER_CHECKOUT = "/home/" + "other" + "/checkout"

FAILURE = (
    "AssertionError: assert 987654 == 12345 at "
    f"{MACHINE_PATH}/tests/test_a.py:20 in 12.345s id 0xdeadbeefcafe1234"
)
FAILURE_VARIANT = (
    "AssertionError: assert 555555 == 999999 at "
    f"{OTHER_CHECKOUT}/tests/test_a.py:20 in 0.25s id 0x0123456789abcdef"
)


def seed_run(
    base: Path,
    run_id: str,
    *,
    started: str = "2026-01-01T10:00:00.000000Z",
    failure: str = FAILURE,
    verdict: str = "red",
    exit_code: int = 1,
) -> Path:
    run_dir = base / run_id
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify",
                "attempt": 1,
                "binding_id": "binding-1",
                "git_sha": "a" * 40,
                "runner": "pytest",
                "is_pytest": True,
                "started_utc": started,
                "runner_versions": {},
            }
        ),
        encoding="utf-8",
    )

    pid = 4242
    sequence = 0
    events: list[dict] = []

    def emit(kind, payload=None, *, phase=None, phase_id=None, ts=None):
        nonlocal sequence
        sequence += 1
        events.append(
            {
                "ts_utc": ts or started,
                "mono_ms": sequence,
                "kind": kind,
                "run": run_id,
                "stage": "verify",
                "attempt": 1,
                "pid": pid,
                "ppid": 1,
                "phase": phase,
                "phase_id": phase_id or (f"{run_id}:verify:1:{pid}:{sequence}" if phase else None),
                "binding_id": "binding-1",
                "source": "test-seed",
                "local_sequence": sequence,
                "payload": payload or {},
            }
        )
        return events[-1]

    def phase(nodeid, name, outcome, duration, reason, failure_text=None):
        begin = emit(
            "phase.begin",
            {"nodeid": nodeid, "file": "tests/test_a.py", "line": 10},
            phase=name,
        )
        payload = {
            "nodeid": nodeid,
            "outcome": outcome,
            "reason_code": reason,
            "duration_ms": duration,
        }
        if failure_text:
            payload["failure"] = failure_text
        emit("phase.end", payload, phase=name, phase_id=begin["phase_id"])
        emit("outcome", {"nodeid": nodeid, "outcome": outcome, "reason_code": reason}, phase=name)

    emit("run.begin", {"command_shape": "pytest"})
    emit("stage.begin")
    for nodeid, line in (
        ("tests/test_a.py::test_pass", 10),
        ("tests/test_a.py::test_fail", 20),
        ("tests/test_a.py::test_skip", 30),
    ):
        emit("collection.finish", {"nodeid": nodeid, "file": "tests/test_a.py", "line": line})

    def test_io(kind, nodeid, line):
        emit(kind, {"nodeid": nodeid, "file": "tests/test_a.py", "line": line})

    test_io("test.begin", "tests/test_a.py::test_pass", 10)
    phase("tests/test_a.py::test_pass", "setup", "passed", 5, "ok")
    phase("tests/test_a.py::test_pass", "call", "passed", 12, "ok")
    phase("tests/test_a.py::test_pass", "teardown", "passed", 3, "ok")
    test_io("test.end", "tests/test_a.py::test_pass", 10)

    test_io("test.begin", "tests/test_a.py::test_fail", 20)
    phase("tests/test_a.py::test_fail", "setup", "passed", 4, "ok")
    phase("tests/test_a.py::test_fail", "call", "failed", 9, "assertion", failure)
    phase("tests/test_a.py::test_fail", "teardown", "passed", 2, "ok")
    test_io("test.end", "tests/test_a.py::test_fail", 20)

    test_io("test.begin", "tests/test_a.py::test_skip", 30)
    phase("tests/test_a.py::test_skip", "setup", "skipped", 1, "xfail")
    phase("tests/test_a.py::test_skip", "teardown", "passed", 1, "ok")
    test_io("test.end", "tests/test_a.py::test_skip", 30)

    emit("stage.end", {"exit": exit_code, "wall_ms": 100})
    emit("run.exit", {"exit": exit_code, "termination": None, "wall_ms": 100})
    emit("run.end", {"exit": exit_code})
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify",
                "verdict": verdict,
                "exit": exit_code,
                "counts": {
                    "passed": 1,
                    "failed": 1,
                    "skipped": 1,
                    "xfail": 1,
                    "not_run": 0,
                    "still_running": 0,
                    "killed": 0,
                    "unknown": 0,
                },
            }
        ),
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
                    "knobs": {"TDT_FOO": "bar"},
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


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(runs))
    return runs


def query_one(conn, sql: str, params=None):
    return conn.execute(sql, params or []).fetchone()


def test_lake_path_and_read_only_missing(tmp_path: Path, home: Path) -> None:
    assert lake.lake_path() == tmp_path / "visibility.duckdb"
    assert not lake.lake_path().exists()
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT COUNT(*) FROM runs")[0] == 0
    finally:
        conn.close()
    assert not lake.lake_path().exists()


def test_ingest_is_idempotent_and_populates_lake(tmp_path: Path, home: Path) -> None:
    run_dir = seed_run(tmp_path / "elsewhere", "20260101T100000-aaaa0001")
    # The summary builder tolerates the plugin's failure payload (unknown
    # keys are ignored) and never echoes the excerpt into the summary.
    built = build_summary(run_dir, cwd=tmp_path, require_published=False)
    assert "987654" not in json.dumps(built)

    assert lake.ingest_run(run_dir) == "20260101T100000-aaaa0001"
    assert lake.ingest_run(run_dir) == "20260101T100000-aaaa0001"

    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT COUNT(*) FROM runs")[0] == 1
        assert query_one(conn, "SELECT COUNT(*) FROM test_results")[0] == 3
        run = query_one(
            conn,
            "SELECT stage, exit_code, verdict, passed, failed, skipped, xfail, host FROM runs",
        )
        assert run == ("verify", 1, "red", 1, 1, 1, 1, "testhost")
        failing = query_one(
            conn,
            "SELECT outcome, reason_code, setup_ms, call_ms, teardown_ms, total_ms, "
            "length(signature) FROM test_results WHERE nodeid LIKE '%test_fail'",
        )
        assert failing == ("failed", "assertion", 4, 9, 2, 15, 16)
        skipped = query_one(
            conn,
            "SELECT outcome, reason_code FROM test_results WHERE nodeid LIKE '%test_skip'",
        )
        assert skipped == ("skipped", "xfail")
        signature = query_one(conn, "SELECT normalized, sample, seen_count FROM signatures")
        assert signature[2] == 1
        assert "test_a.py" in signature[0] and MACHINE_PATH not in signature[0]
        assert MACHINE_PATH not in signature[1]
        env = query_one(
            conn,
            "SELECT python_version, pillow_version, corpus_present, "
            "model_files_present, knobs FROM env_snapshots",
        )
        assert env == ("3.13.0", "11.0.0", True, True, '{"TDT_FOO":"bar"}')
        git = query_one(conn, "SELECT sha, branch, dirty, subject FROM git_snapshots")
        assert git == ("b" * 40, "feat/x", False, "feat: x")
    finally:
        conn.close()


def test_ingest_empty_dir_returns_none(tmp_path: Path, home: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    assert lake.ingest_run(empty) is None
    assert lake.ingest_all_pending() == []


def test_normalize_failure_dedupes_obscured_variants() -> None:
    sig_a, norm_a = lake.normalize_failure(FAILURE)
    sig_b, norm_b = lake.normalize_failure(FAILURE_VARIANT)
    assert sig_a == sig_b
    assert len(sig_a) == 16
    assert norm_a == norm_b
    assert "/Users" not in norm_a and "987654" not in norm_a
    assert "<num>" in norm_a and "<time>" in norm_a and "<hex>" in norm_a
    other, _ = lake.normalize_failure("ValueError: different cause entirely in test_a.py")
    assert other != sig_a
    _sig, truncated = lake.normalize_failure("x " * 1000)
    assert len(truncated) == 120  # secrecy body bound (see test_visibility_secrecy)


def test_signatures_dedupe_across_runs(tmp_path: Path, home: Path) -> None:
    first = seed_run(tmp_path / "a", "20260101T100000-aaaa0001", failure=FAILURE)
    second = seed_run(
        tmp_path / "b",
        "20260102T100000-bbbb0002",
        started="2026-01-02T10:00:00.000000Z",
        failure=FAILURE_VARIANT,
    )
    assert lake.ingest_run(first)
    assert lake.ingest_run(second)
    conn = lake.connect(read_only=True)
    try:
        row = query_one(
            conn,
            "SELECT seen_count, first_run, last_run FROM signatures",
        )
        assert row == (2, "20260101T100000-aaaa0001", "20260102T100000-bbbb0002")
    finally:
        conn.close()


def test_ingest_all_pending_skips_unchanged_and_picks_up_changes(
    tmp_path: Path, home: Path
) -> None:
    first = seed_run(home, "20260101T100000-aaaa0001")
    assert lake.ingest_all_pending() == ["20260101T100000-aaaa0001"]
    assert lake.ingest_all_pending() == []
    with (first / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "ts_utc": "2026-01-01T10:01:00.000000Z",
                    "mono_ms": 9999,
                    "kind": "heartbeat",
                    "run": "20260101T100000-aaaa0001",
                    "stage": "verify",
                    "attempt": 1,
                    "pid": 4242,
                    "ppid": 1,
                    "phase": None,
                    "phase_id": None,
                    "binding_id": "binding-1",
                    "source": "test-seed",
                    "local_sequence": 9999,
                    "payload": {},
                }
            )
            + "\n"
        )
    assert lake.ingest_all_pending() == ["20260101T100000-aaaa0001"]
    seed_run(home, "20260102T100000-bbbb0002", started="2026-01-02T10:00:00.000000Z")
    assert lake.ingest_all_pending() == ["20260102T100000-bbbb0002"]
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT COUNT(*) FROM runs")[0] == 2
    finally:
        conn.close()


def _age_stamp(days_ago: int) -> str:
    moment = datetime.now(UTC) - timedelta(days=days_ago)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def test_prune_respects_keep_age_and_never_zero(tmp_path: Path, home: Path) -> None:
    for index, days in enumerate((0, 1, 100)):
        seed_run(
            home,
            f"run-{index:04d}",
            started=_age_stamp(days),
        )
    assert sorted(lake.ingest_all_pending()) == ["run-0000", "run-0001", "run-0002"]

    conn = lake.connect()
    try:
        now_ms = int(datetime.now(UTC).timestamp() * 1000)
        conn.executemany(
            "INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("1", "compose", 10, "ok", None, now_ms),
                ("2", "compose", 10, "ok", None, now_ms - 200 * 86400_000),
            ],
        )
        pruned = lake.prune_lake(conn, keep_runs=2, max_age_days=90)
        assert pruned == 1
        remaining = {row[0] for row in conn.execute("SELECT run_id FROM runs").fetchall()}
        assert remaining == {"run-0000", "run-0001"}
        assert (
            query_one(
                conn,
                "SELECT COUNT(*) FROM test_results WHERE run_id = 'run-0002'",
            )[0]
            == 0
        )
        assert query_one(conn, "SELECT seen_count FROM signatures")[0] == 2
        assert query_one(conn, "SELECT COUNT(*) FROM spans")[0] == 1

        # An age rule that would delete everything still keeps the newest run.
        assert lake.prune_lake(conn, keep_runs=200, max_age_days=0) == 1
        remaining = {row[0] for row in conn.execute("SELECT run_id FROM runs").fetchall()}
        assert remaining == {"run-0000"}
    finally:
        conn.close()


def test_sync_spans_copies_dedupes_and_skips_garbage(tmp_path: Path, home: Path) -> None:
    import duckdb

    perf = tmp_path / "perf"
    perf.mkdir()
    for name, rows in (
        (
            "a000000000000001.duckdb",
            [
                ("1", "compose", 10, "ok", None, 1000),
                ("1", "fetch", 20, "ok", "src-1", 2000),
                ("2", "compose", 30, "failed", None, 3000),
            ],
        ),
        (
            "a000000000000002.duckdb",
            [
                ("1", "compose", 10, "ok", None, 1000),
                ("3", "persist", 40, "ok", None, 4000),
            ],
        ),
    ):
        source = duckdb.connect(str(perf / name))
        # External perf span file (runner-written), not lake seeding: keep
        # this spans-only schema minimal — sync_spans copies it by name.
        source.execute(
            "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, "
            "duration_ms BIGINT, outcome VARCHAR, source_id VARCHAR, "
            "ended_unix_ms BIGINT)"
        )
        source.executemany(
            "INSERT INTO spans (job_id, stage, duration_ms, outcome, source_id,"
            " ended_unix_ms) VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        source.close()
    (perf / "garbage.duckdb").write_bytes(b"not a duckdb file")

    conn = lake.connect()
    try:
        assert lake.sync_spans(conn, perf) == 4
        assert lake.sync_spans(conn, perf) == 0
        assert query_one(conn, "SELECT COUNT(*) FROM spans")[0] == 4
        assert lake.sync_spans(conn, tmp_path / "does-not-exist") == 0
    finally:
        conn.close()


def test_write_snapshot_probes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    for args in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "base subject",
        ],
    ):
        subprocess.run(args, cwd=repo, check=True, capture_output=True)

    fake_root = tmp_path / "fake-root"
    (fake_root / "harness-local" / "corpus").mkdir(parents=True)
    models = fake_root / "backend" / "app" / "core" / "models"
    models.mkdir(parents=True)
    (models / "model.onnx").write_bytes(b"onnx")
    monkeypatch.setattr(runner_common, "REPO_ROOT", fake_root)
    monkeypatch.setenv("EDITION_KNOB", "on")
    monkeypatch.setenv("MAX_JOBS", "2")
    monkeypatch.setenv("TDT_OK", "yes")
    monkeypatch.setenv("TDT_SECRET_TOKEN", "hide-me")
    monkeypatch.setenv("TDT_DATABASE_URL", "hide-me-too")
    monkeypatch.setenv("UNRELATED", "nope")
    monkeypatch.delenv("TDT_MODEL_DIR", raising=False)

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    snapshot = lake.write_snapshot(run_dir, cwd=repo)
    assert json.loads((run_dir / "snapshot.json").read_text(encoding="utf-8")) == snapshot
    env = snapshot["env"]
    assert env["python_version"] and env["platform"]
    assert env["corpus_present"] is True
    assert env["model_files_present"] is True
    assert env["knobs"] == {"EDITION_KNOB": "on", "MAX_JOBS": "2", "TDT_OK": "yes"}
    git = snapshot["git"]
    assert len(git["sha"]) == 40
    assert git["subject"] == "base subject"
    assert git["dirty"] is False
    assert git["committed_at"]

    model_dir = tmp_path / "models-elsewhere"
    model_dir.mkdir()
    monkeypatch.setenv("TDT_MODEL_DIR", str(model_dir))
    assert lake.build_snapshot(cwd=repo)["env"]["model_files_present"] is False
    (model_dir / "x.onnx").write_bytes(b"onnx")
    assert lake.build_snapshot(cwd=repo)["env"]["model_files_present"] is True

    (repo / "file.txt").write_text("changed\n", encoding="utf-8")
    assert lake.build_snapshot(cwd=repo)["git"]["dirty"] is True
    assert lake.build_snapshot(cwd=tmp_path / "not-a-repo")["git"]["sha"] is None


class _FakeWriter:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def emit(self, kind, *, phase=None, payload=None, phase_id=None, source=None):
        event = {
            "kind": kind,
            "phase": phase,
            "phase_id": phase_id or f"run:stage:1:1:{len(self.events) + 1}",
            "payload": payload or {},
        }
        self.events.append(event)
        return event


def _report(**overrides) -> SimpleNamespace:
    base = {
        "nodeid": "tests/test_a.py::test_fail",
        "location": ("tests/test_a.py", 20, ""),
        "when": "call",
        "outcome": "failed",
        "duration": 0.009,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def test_plugin_failure_excerpt_and_missing_reprcrash_guard() -> None:
    writer = _FakeWriter()
    plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, writer))
    plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-1"
    crash = _report(
        reprcrash=SimpleNamespace(
            message="AssertionError: assert 1 == 2",
            path=f"{MACHINE_PATH}/repo/tests/test_a.py",
            lineno=20,
        )
    )
    plugin.pytest_runtest_logreport(crash)
    phase_end = next(event for event in writer.events if event["kind"] == "phase.end")
    excerpt = phase_end["payload"]["failure"]
    assert excerpt.startswith("test_a.py:20:")
    assert MACHINE_PATH not in excerpt
    assert len(excerpt) <= 500

    # A bare crash message (rewritten assert) gains the longrepr tail detail.
    detail_writer = _FakeWriter()
    detail_plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, detail_writer))
    detail_plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-detail"
    bare_crash = _report(
        reprcrash=SimpleNamespace(
            message="AssertionError",
            path=f"{MACHINE_PATH}/repo/tests/test_a.py",
            lineno=20,
        ),
        longreprtext="E       assert 987654 == 12345\nE       AssertionError: boom 987654",
    )
    detail_plugin.pytest_runtest_logreport(bare_crash)
    detail_end = next(event for event in detail_writer.events if event["kind"] == "phase.end")
    assert detail_end["payload"]["failure"] == "test_a.py:20: AssertionError: boom 987654"

    # No reprcrash at all: the excerpt falls back to longreprtext, never raises.
    bare_writer = _FakeWriter()
    bare_plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, bare_writer))
    bare_plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-2"
    bare = _report(
        longreprtext=(
            "E       assert 987654 == 12345\n"
            "E       AssertionError: boom 987654\n\n"
            "tests/test_a.py:20: AssertionError"
        )
    )
    bare_plugin.pytest_runtest_logreport(bare)
    bare_end = next(e for e in bare_writer.events if e["kind"] == "phase.end")
    assert bare_end["payload"]["failure"] == "test_a.py:20: AssertionError: boom 987654"

    empty_writer = _FakeWriter()
    empty_plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, empty_writer))
    empty_plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-3"
    empty_plugin.pytest_runtest_logreport(_report())  # no reprcrash, no longreprtext
    empty_end = next(e for e in empty_writer.events if e["kind"] == "phase.end")
    assert "failure" not in empty_end["payload"]

    ok_writer = _FakeWriter()
    ok_plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, ok_writer))
    ok_plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-4"
    ok_plugin.pytest_runtest_logreport(_report(outcome="passed"))
    ok_end = next(e for e in ok_writer.events if e["kind"] == "phase.end")
    assert "failure" not in ok_end["payload"]


def test_schema_has_started_at_index(home: Path) -> None:
    assert any("CREATE INDEX" in statement for statement in lake.SCHEMA)
    conn = lake.connect()
    try:
        indexes = {
            row[0] for row in conn.execute("SELECT index_name FROM duckdb_indexes()").fetchall()
        }
        assert "runs_started_at_idx" in indexes
        # Windowed report shape: subset runs by started_at first, then join.
        count = conn.execute(
            "SELECT COUNT(*) FROM (SELECT run_id FROM runs "
            "WHERE started_at >= TIMESTAMP '2026-01-01') r "
            "JOIN test_results t ON t.run_id = r.run_id"
        ).fetchone()[0]
        assert count == 0
    finally:
        conn.close()


def test_ingestor_registry_dispatch_and_default(tmp_path: Path, home: Path, monkeypatch) -> None:
    assert lake_ingest.INGESTORS["generic"] is lake_ingest.ingest_events_run
    assert lake_ingest._runner_key({}) == "generic"
    assert lake_ingest._runner_key({"runner": "vitest"}) == "vitest"

    seen: list[tuple[str, dict]] = []

    def fake_ingestor(run_dir, manifest, conn):
        seen.append((run_dir.name, manifest))
        conn.execute(
            "INSERT INTO runs VALUES (?, NULL, NULL, 'custom', 7, 'custom-ok', 0, 0, 0, 0, NULL)",
            [manifest["run"]],
        )
        return manifest["run"]

    monkeypatch.setitem(lake_ingest.INGESTORS, "custom", fake_ingestor)
    run_dir = tmp_path / "custom-run"
    run_dir.mkdir()
    (run_dir / "manifest.json").write_text(
        json.dumps({"run": "custom-1", "runner": "custom"}), encoding="utf-8"
    )
    assert lake.ingest_run(run_dir) == "custom-1"
    assert [name for name, _manifest in seen] == ["custom-run"]
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT stage, verdict, exit_code FROM runs") == (
            "custom",
            "custom-ok",
            7,
        )
    finally:
        conn.close()


def test_probes_registry_extensible(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        runner_common,
        "PROBES",
        [
            *runner_common.PROBES,
            ("env.custom_probe", lambda cwd: "yes"),
            ("git.custom_field", lambda cwd: 42),
            ("env.boom", lambda cwd: 1 / 0),
        ],
    )
    snapshot = runner_common.build_snapshot(cwd=tmp_path)
    assert snapshot["env"]["custom_probe"] == "yes"
    assert snapshot["git"]["custom_field"] == 42
    assert snapshot["env"]["boom"] is None  # a raising probe is fail-soft
    assert snapshot["git"]["sha"] is None  # tmp_path is not a git repo


def test_sync_spans_watermark_incremental(tmp_path: Path, home: Path) -> None:
    import duckdb

    perf = tmp_path / "perf"
    perf.mkdir()
    source_path = perf / "a000000000000001.duckdb"
    source = duckdb.connect(str(source_path))
    # External perf span file, spans-only by design (see sync_spans test above).
    source.execute(
        "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT, "
        "outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT)"
    )
    source.executemany(
        "INSERT INTO spans (job_id, stage, duration_ms, outcome, source_id,"
        " ended_unix_ms) VALUES (?, ?, ?, ?, ?, ?)",
        [("1", "compose", 10, "ok", None, 1000), ("1", "fetch", 20, "ok", None, 2000)],
    )
    source.close()

    conn = lake.connect()
    try:
        assert lake.sync_spans(conn, perf) == 2
        source = duckdb.connect(str(source_path))
        source.executemany(
            "INSERT INTO spans (job_id, stage, duration_ms, outcome, source_id,"
            " ended_unix_ms) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("2", "compose", 10, "ok", None, 2000),  # boundary ms: still copied
                ("2", "fetch", 20, "ok", None, 3000),
                ("9", "compose", 10, "ok", None, 500),  # late + older: skipped
            ],
        )
        source.close()
        assert lake.sync_spans(conn, perf) == 2
        assert lake.sync_spans(conn, perf) == 0
        assert query_one(conn, "SELECT COUNT(*) FROM spans")[0] == 4
        index = lake._load_ingest_index()
        assert index["_spans_max_ended_unix_ms"] == 3000
    finally:
        conn.close()


def test_sync_spans_bulk_copy_is_fast(tmp_path: Path, home: Path) -> None:
    import time

    import duckdb

    perf = tmp_path / "perf"
    perf.mkdir()
    source = duckdb.connect(str(perf / "a000000000000001.duckdb"))
    # External perf span file, spans-only by design (see sync_spans test above).
    source.execute(
        "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT, "
        "outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT)"
    )
    source.execute(
        "INSERT INTO spans (job_id, stage, duration_ms, outcome, source_id,"
        " ended_unix_ms) SELECT (i % 500)::VARCHAR, 'compose', 10, 'ok', NULL, "
        "1700000000000 + i FROM range(20000) AS t(i)"
    )
    source.close()
    conn = lake.connect()
    try:
        started = time.perf_counter()
        copied = lake.sync_spans(conn, perf)
        elapsed = time.perf_counter() - started
        assert copied == 20000
        assert elapsed < 5, f"bulk span copy took {elapsed:.1f}s for 20k rows"
    finally:
        conn.close()


def test_refresh_signatures_batch(tmp_path: Path, home: Path) -> None:
    from tdt_test_visibility.lake_ingest import _refresh_signatures

    lake.ingest_run(seed_run(tmp_path / "a", "20260101T100000-aaaa0001", failure=FAILURE))
    lake.ingest_run(
        seed_run(
            tmp_path / "b",
            "20260102T100000-bbbb0002",
            started="2026-01-02T10:00:00.000000Z",
            failure=FAILURE_VARIANT,
        )
    )
    conn = lake.connect()
    try:
        signature = query_one(conn, "SELECT signature FROM signatures")[0]
        conn.execute("UPDATE signatures SET seen_count = 999 WHERE signature = ?", [signature])
        _refresh_signatures(conn, [signature, "missing-signature"])
        assert query_one(conn, "SELECT seen_count FROM signatures")[0] == 2
        _refresh_signatures(conn, [])  # empty batch is a no-op, not an error
    finally:
        conn.close()


def _zero_row_run(base: Path, run_id: str) -> Path:
    """A run with events/manifest but zero discovered tests (judge run F2)."""
    run_dir = base / run_id
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify",
                "attempt": 1,
                "binding_id": "binding-1",
                "git_sha": "a" * 40,
                "runner": "pytest",
                "is_pytest": False,
            }
        ),
        encoding="utf-8",
    )
    events = [
        {
            "ts_utc": "2026-01-01T10:00:00.000000Z",
            "mono_ms": seq,
            "kind": kind,
            "run": run_id,
            "stage": "verify",
            "attempt": 1,
            "pid": 4242,
            "ppid": 1,
            "phase": None,
            "phase_id": None,
            "binding_id": "binding-1",
            "source": "test-seed",
            "local_sequence": seq,
            "payload": payload,
        }
        for seq, (kind, payload) in enumerate(
            [
                ("run.begin", {}),
                ("stage.begin", {}),
                ("stage.end", {"exit": 2}),
                ("run.exit", {"exit": 2}),
                ("run.end", {"exit": 2}),
            ],
            start=1,
        )
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return run_dir


def test_zero_row_run_records_run_row(tmp_path: Path, home: Path) -> None:
    zero = _zero_row_run(tmp_path / "zero", "20260101T100000-00000001")
    good = seed_run(tmp_path / "good", "20260102T100000-00000002")
    assert lake.ingest_run(zero) == "20260101T100000-00000001"
    assert lake.ingest_run(good) == "20260102T100000-00000002"
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT COUNT(*) FROM runs")[0] == 2
        assert (
            query_one(
                conn,
                "SELECT COUNT(*) FROM test_results WHERE run_id = '20260101T100000-00000001'",
            )[0]
            == 0
        )
    finally:
        conn.close()


def test_ingest_all_pending_logs_swallowed_errors(
    tmp_path: Path, home: Path, monkeypatch, capsys
) -> None:
    seed_run(home, "20260101T100000-aaaa0001")
    bad = _zero_row_run(home, "20260102T100000-bad00003")
    real = lake_ingest.INGESTORS["pytest"]

    def exploding(run_dir, manifest, conn):
        if run_dir == bad:
            raise RuntimeError("boom-ingest")
        return real(run_dir, manifest, conn)

    monkeypatch.setitem(lake_ingest.INGESTORS, "pytest", exploding)
    monkeypatch.setitem(lake_ingest.INGESTORS, "generic", exploding)
    ingested = lake.ingest_all_pending()
    assert ingested == ["20260101T100000-aaaa0001"]  # other runs unaffected
    err = capsys.readouterr().err
    assert "20260102T100000-bad00003" in err
    assert "boom-ingest" in err


def test_duplicate_phase_reporters_count_once(tmp_path: Path, home: Path) -> None:
    run_dir = seed_run(tmp_path / "dup", "20260101T100000-aaaa0001")
    events_path = run_dir / "events.jsonl"
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines()]
    duplicates = []
    for event in events:
        if (
            event["kind"] == "phase.end"
            and event.get("phase") == "call"
            and event["payload"].get("outcome") == "failed"
        ):
            event["payload"]["duration_ms"] = 538705
            duplicate = json.loads(json.dumps(event))
            duplicate["pid"] = 9999
            duplicate["local_sequence"] = 8888
            duplicates.append(duplicate)
            # Real judge shape (Nov28): the second reporter's duplicate carries
            # its OWN phase_id (different pid:seq begin) but identical
            # nodeid/phase/attempt/duration/outcome - still one execution.
            second = json.loads(json.dumps(event))
            second["pid"] = 8888
            second["local_sequence"] = 7777
            second["phase_id"] = "run:verify:1:8888:7776"
            duplicates.append(second)
    events.extend(duplicates)
    events_path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    assert lake.ingest_run(run_dir) == "20260101T100000-aaaa0001"
    conn = lake.connect(read_only=True)
    try:
        row = query_one(
            conn,
            "SELECT setup_ms, call_ms, teardown_ms, total_ms FROM test_results "
            "WHERE nodeid LIKE '%test_fail'",
        )
        assert row == (4, 538705, 2, 538711)
    finally:
        conn.close()


def _stamp_duration_us(run_dir: Path, values: dict[tuple[str, str], int]) -> None:
    events_path = run_dir / "events.jsonl"
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines()]
    for event in events:
        if event["kind"] != "phase.end":
            continue
        key = (event["payload"].get("nodeid"), event.get("phase"))
        if key in values:
            event["payload"]["duration_us"] = values[key]
    events_path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")


def test_plugin_reports_microsecond_duration_for_sub_ms_phase() -> None:
    writer = _FakeWriter()
    plugin = VisibilityPlugin(config=None, writer=cast(EventWriter, writer))
    plugin.open_phases[("tests/test_a.py::test_fail", "call")] = "phase-us"
    # 0.4 ms: duration_ms truncates to 0, duration_us must keep the 400 µs.
    plugin.pytest_runtest_logreport(_report(outcome="passed", duration=0.0004))
    phase_end = next(event for event in writer.events if event["kind"] == "phase.end")
    assert phase_end["payload"]["duration_ms"] == 0
    assert phase_end["payload"]["duration_us"] == 400
    outcome = next(event for event in writer.events if event["kind"] == "outcome")
    assert outcome["payload"]["duration_us"] == 400


def test_summary_phase_microsecond_totals_and_legacy_none(tmp_path: Path) -> None:
    run_dir = seed_run(tmp_path / "us", "20260101T100000-aaaa0001")
    legacy = build_summary(run_dir, cwd=tmp_path, require_published=False)
    assert legacy["timing"]["setup_us"] is None
    assert legacy["timing"]["call_us"] is None
    assert legacy["timing"]["teardown_us"] is None
    _stamp_duration_us(
        run_dir,
        {
            ("tests/test_a.py::test_pass", "setup"): 400,
            ("tests/test_a.py::test_pass", "call"): 900,
            ("tests/test_a.py::test_pass", "teardown"): 100,
        },
    )
    built = build_summary(run_dir, cwd=tmp_path, require_published=False)
    assert built["timing"]["setup_us"] == 400
    assert built["timing"]["call_us"] == 900
    assert built["timing"]["teardown_us"] == 100


def _phase_end(nodeid, phase, line, *, ms=None, us=None):
    payload = {"nodeid": nodeid, "outcome": "passed", "file": "tests/test_a.py", "line": line}
    if ms is not None:
        payload["duration_ms"] = ms
    if us is not None:
        payload["duration_us"] = us
    return {"kind": "phase.end", "phase": phase, "payload": payload}


def test_top_phases_legacy_ms_output_unchanged(tmp_path: Path) -> None:
    events = [
        _phase_end("tests/test_a.py::test_a", "call", 11, ms=5),
        _phase_end("tests/test_a.py::test_b", "setup", 22, ms=12),
        _phase_end("tests/test_a.py::test_c", "teardown", 33, ms=3),
    ]
    top = _top_phases(events, {}, tmp_path)
    assert [(row["phase"], row["duration_ms"], row["line"]) for row in top] == [
        ("setup", 12, 22),
        ("call", 5, 11),
        ("teardown", 3, 33),
    ]


def test_top_phases_ranks_by_us_when_ms_tied_at_zero(tmp_path: Path) -> None:
    # All three phases truncate to 0 ms; µs alone separates them (900 > 400 > 100).
    # Display stays integer ms derived from µs (// 1000), so all three read 0.
    events = [
        _phase_end("tests/test_a.py::test_a", "call", 11, ms=0, us=400),
        _phase_end("tests/test_a.py::test_b", "setup", 22, ms=0, us=900),
        _phase_end("tests/test_a.py::test_c", "teardown", 33, ms=0, us=100),
    ]
    top = _top_phases(events, {}, tmp_path)
    assert [(row["phase"], row["duration_ms"], row["line"]) for row in top] == [
        ("setup", 0, 22),
        ("call", 0, 11),
        ("teardown", 0, 33),
    ]


def test_top_phases_mixed_us_and_legacy_ms_fallback(tmp_path: Path) -> None:
    """Mixed events rank on one µs axis.

    Fallback (documented): a legacy event without µs ranks at duration_ms x 1000;
    a µs-only event (no duration_ms) still ranks, displaying µs // 1000; when
    µs is present the displayed ms is derived from it, never the payload ms;
    exact ties keep input order (stable sort), as the old ms sort did.
    """
    events = [
        _phase_end("tests/test_a.py::test_a", "call", 11, ms=2),  # legacy -> 2000
        _phase_end("tests/test_a.py::test_b", "setup", 22, ms=9, us=1999),  # -> 1999, shows 1
        _phase_end("tests/test_a.py::test_c", "teardown", 33, us=2500),  # µs-only -> 2500, shows 2
        _phase_end("tests/test_a.py::test_d", "call", 44, ms=3),  # legacy -> 3000
        _phase_end("tests/test_a.py::test_e", "setup", 55, ms=2, us=2000),  # ties test_a at 2000
    ]
    top = _top_phases(events, {}, tmp_path)
    assert [(row["duration_ms"], row["line"]) for row in top] == [
        (3, 44),
        (2, 33),
        (2, 11),
        (2, 55),
        (1, 22),
    ]


def test_summary_top_phases_rank_by_us_and_derive_display_ms(tmp_path: Path) -> None:
    run_dir = seed_run(tmp_path / "topus", "20260101T100000-aaaa0001")
    # test_skip setup reported 1 ms legacy; stamped 500_000 µs must top the list
    # (over test_pass call at 12 ms) and display as 500 derived ms.
    _stamp_duration_us(run_dir, {("tests/test_a.py::test_skip", "setup"): 500_000})
    built = build_summary(run_dir, cwd=tmp_path, require_published=False)
    top = built["timing"]["top_phases"]
    assert (top[0]["phase"], top[0]["duration_ms"], top[0]["line"]) == ("setup", 500, 30)
    assert top[1]["duration_ms"] == 12


def test_ingest_total_us_fold_and_legacy_null(tmp_path: Path, home: Path) -> None:
    run_dir = seed_run(tmp_path / "fold", "20260101T100000-aaaa0001")
    _stamp_duration_us(
        run_dir,
        {
            ("tests/test_a.py::test_pass", "setup"): 400,
            ("tests/test_a.py::test_pass", "call"): 900,
            ("tests/test_a.py::test_pass", "teardown"): 100,
        },
    )
    assert lake.ingest_run(run_dir) == "20260101T100000-aaaa0001"
    conn = lake.connect(read_only=True)
    try:
        stamped = query_one(
            conn,
            "SELECT total_ms, total_us FROM test_results WHERE nodeid LIKE '%test_pass'",
        )
        assert stamped == (20, 1400)
        legacy = query_one(
            conn,
            "SELECT total_ms, total_us FROM test_results WHERE nodeid LIKE '%test_fail'",
        )
        assert legacy == (15, None)
    finally:
        conn.close()


def test_schema_migration_adds_total_us_to_pre_column_lake() -> None:
    import duckdb

    conn = duckdb.connect(":memory:")
    try:
        # Intentional pre-total_us schema: ensure_schema adding the column
        # in place is the point — do not modernize to seedutil/seed_conn.
        conn.execute(
            "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
            " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
            " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
            " attempt INTEGER, skip_reason VARCHAR, name_fingerprint VARCHAR,"
            " PRIMARY KEY (run_id, nodeid))"
        )
        conn.execute("INSERT INTO test_results (run_id, nodeid, total_ms) VALUES ('r1', 't::x', 7)")
        lake.ensure_schema(conn)
        row = query_one(
            conn,
            "SELECT total_ms, total_us, coalesce(total_us / 1000.0, total_ms)"
            " FROM test_results WHERE nodeid = 't::x'",
        )
        assert row == (7, None, 7.0)
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, total_ms, total_us)"
            " VALUES ('r2', 't::y', 0, 900)"
        )
        row = query_one(
            conn,
            "SELECT coalesce(total_us / 1000.0, total_ms) FROM test_results WHERE nodeid = 't::y'",
        )
        assert row == (0.9,)
    finally:
        conn.close()


def test_ingest_all_pending_warns_on_parent_home(tmp_path: Path, monkeypatch, capsys) -> None:
    parent = tmp_path / "vis-home"
    runs = parent / "runs"
    seed_run(runs, "20260101T100000-aaaa0001")
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(parent))  # one level too high
    assert lake.ingest_all_pending() == []
    err = capsys.readouterr().err
    assert "TDT_VISIBILITY_HOME" in err
    assert str(runs) in err
