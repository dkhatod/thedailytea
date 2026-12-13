"""Skip-reason capture end-to-end: plugin -> events -> lake -> skip census.

Skip/xfail reasons used to land in the lake only as the coarse codes
``skip``/``xfail``, so the skip-census report could not tell "private corpus
absent" from any other skip. These tests pin the verbatim reason text
(scrubbed and bounded like failure excerpts) flowing through every seam:

- the pytest plugin puts ``skip_reason`` on phase.end/outcome payloads;
- summary building tolerates the new key and never echoes the reason text;
- lake ingest stores it in ``test_results.skip_reason`` (NULL for old runs);
- a pre-column lake DB upgrades in place via ``ensure_schema``;
- the skip-census groups by ``coalesce(skip_reason, reason_code)``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports  # noqa: E402
from tdt_test_visibility.pytest_plugin import VisibilityPlugin  # noqa: E402
from tdt_test_visibility.summary import build_summary  # noqa: E402

# `+` concatenation keeps fixture strings from tripping harness scrub
# patterns (same idiom as test_visibility_secrecy.py).
TOKEN = "ghp_" + "Zx9Qw8Er7Ty6Ui5Op4As3Df2Gh1Jk0Lz9Xq"
ABS_PATH = "/Users/" + "unitprobe" + "/secret/corpus.bin"
HOME_USER = "unit" + "probe"
LONG_PROSE = " ".join(["lantern"] * 60)  # 479 chars of reason prose
KNOWN_XFAIL = "known flake in parser"


# --- plugin capture (unit level, synthetic reports) --------------------------


class _FakeWriter:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def emit(self, kind, *, phase=None, payload=None, phase_id=None, source=None):
        event = {
            "kind": kind,
            "phase": phase,
            "phase_id": phase_id or f"phase-{len(self.events) + 1}",
            "payload": payload or {},
        }
        self.events.append(event)
        return event


def _report(**overrides) -> SimpleNamespace:
    base = {
        "nodeid": "tests/test_a.py::test_x",
        "location": ("tests/test_a.py", 7, ""),
        "when": "call",
        "outcome": "skipped",
        "duration": 0.001,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _plugin_with_open_phase() -> tuple[VisibilityPlugin, _FakeWriter]:
    writer = _FakeWriter()
    plugin = VisibilityPlugin(config=None, writer=writer)  # type: ignore[arg-type]
    plugin.open_phases[("tests/test_a.py::test_x", "call")] = "phase-1"
    return plugin, writer


def test_plugin_skip_reason_from_longrepr_tuple_on_phase_end_and_outcome() -> None:
    plugin, writer = _plugin_with_open_phase()
    plugin.pytest_runtest_logreport(
        _report(longrepr=("/abs/tests/test_a.py", 7, "Skipped: private corpus absent"))
    )
    phase_end = next(e for e in writer.events if e["kind"] == "phase.end")
    outcome = next(e for e in writer.events if e["kind"] == "outcome")
    assert phase_end["payload"]["skip_reason"] == "private corpus absent"
    assert outcome["payload"]["skip_reason"] == "private corpus absent"
    assert phase_end["payload"]["reason_code"] == "skip"


def test_plugin_xfail_reason_from_wasxfail_not_traceback() -> None:
    plugin, writer = _plugin_with_open_phase()
    plugin.pytest_runtest_logreport(
        _report(
            wasxfail=KNOWN_XFAIL,
            longreprtext="E       assert 999999 == 1\nE       AssertionError: boom",
        )
    )
    phase_end = next(e for e in writer.events if e["kind"] == "phase.end")
    assert phase_end["payload"]["skip_reason"] == KNOWN_XFAIL
    assert phase_end["payload"]["reason_code"] == "xfail"
    assert "999999" not in phase_end["payload"]["skip_reason"]

    # Empty wasxfail text falls back to the longrepr skip message.
    plugin2, writer2 = _plugin_with_open_phase()
    plugin2.pytest_runtest_logreport(
        _report(wasxfail="", longrepr=("/abs/t.py", 3, "Skipped: inside xfail"))
    )
    end2 = next(e for e in writer2.events if e["kind"] == "phase.end")
    assert end2["payload"]["skip_reason"] == "inside xfail"


def test_plugin_skip_reason_scrubbed_and_bounded() -> None:
    plugin, writer = _plugin_with_open_phase()
    plugin.pytest_runtest_logreport(
        _report(
            longrepr=(
                ABS_PATH,
                1,
                f"Skipped: absent at {ABS_PATH} token={TOKEN} {LONG_PROSE}",
            )
        )
    )
    reason = next(e for e in writer.events if e["kind"] == "phase.end")["payload"]["skip_reason"]
    assert "/Users/" not in reason
    assert HOME_USER not in reason
    assert TOKEN not in reason
    assert "corpus.bin" in reason  # path basename is the intended residue
    assert len(reason) <= 120


def test_plugin_no_skip_reason_on_pass_fail_or_empty() -> None:
    for overrides in (
        {"outcome": "passed"},
        {"outcome": "failed"},
        {"wasxfail": ""},  # skipped but no usable reason text anywhere
    ):
        plugin, writer = _plugin_with_open_phase()
        plugin.pytest_runtest_logreport(_report(**overrides))
        for event in writer.events:
            assert "skip_reason" not in event["payload"], overrides


# --- seeded run helpers (ingest fold + summary tolerance) --------------------

DIRTY_SKIP_REASON = f"absent at {ABS_PATH} token={TOKEN} {LONG_PROSE}"


def seed_run(base: Path, run_id: str) -> Path:
    run_dir = base / run_id
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir(parents=True)
    started = "2026-01-01T10:00:00.000000Z"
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

    def emit(kind, payload=None, *, phase=None, phase_id=None):
        nonlocal sequence
        sequence += 1
        events.append(
            {
                "ts_utc": started,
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

    def phase(nodeid, name, outcome, reason, skip_reason=None):
        begin = emit(
            "phase.begin",
            {"nodeid": nodeid, "file": "tests/test_a.py", "line": 10},
            phase=name,
        )
        payload: dict = {
            "nodeid": nodeid,
            "outcome": outcome,
            "reason_code": reason,
            "duration_ms": 1,
        }
        if skip_reason:
            payload["skip_reason"] = skip_reason
        emit("phase.end", payload, phase=name, phase_id=begin["phase_id"])
        outcome_payload = {"nodeid": nodeid, "outcome": outcome, "reason_code": reason}
        if skip_reason:
            outcome_payload["skip_reason"] = skip_reason
        emit("outcome", outcome_payload, phase=name)

    emit("run.begin", {"command_shape": "pytest"})
    for nodeid in (
        "tests/test_a.py::test_pass",
        "tests/test_a.py::test_skip",
        "tests/test_a.py::test_xfail",
        "tests/test_a.py::test_pass_stray",
    ):
        emit("collection.finish", {"nodeid": nodeid, "file": "tests/test_a.py", "line": 10})

    def test_io(kind, nodeid):
        emit(kind, {"nodeid": nodeid, "file": "tests/test_a.py", "line": 10})

    test_io("test.begin", "tests/test_a.py::test_pass")
    phase("tests/test_a.py::test_pass", "setup", "passed", "ok")
    phase("tests/test_a.py::test_pass", "call", "passed", "ok")
    phase("tests/test_a.py::test_pass", "teardown", "passed", "ok")
    test_io("test.end", "tests/test_a.py::test_pass")

    test_io("test.begin", "tests/test_a.py::test_skip")
    phase("tests/test_a.py::test_skip", "setup", "skipped", "skip", DIRTY_SKIP_REASON)
    phase("tests/test_a.py::test_skip", "teardown", "passed", "ok")
    test_io("test.end", "tests/test_a.py::test_skip")

    test_io("test.begin", "tests/test_a.py::test_xfail")
    phase("tests/test_a.py::test_xfail", "setup", "passed", "ok")
    phase("tests/test_a.py::test_xfail", "call", "skipped", "xfail", KNOWN_XFAIL)
    phase("tests/test_a.py::test_xfail", "teardown", "passed", "ok")
    test_io("test.end", "tests/test_a.py::test_xfail")

    # A stray skip_reason on a passed test must never be stored.
    test_io("test.begin", "tests/test_a.py::test_pass_stray")
    phase("tests/test_a.py::test_pass_stray", "setup", "passed", "ok", "should not store")
    phase("tests/test_a.py::test_pass_stray", "call", "passed", "ok")
    phase("tests/test_a.py::test_pass_stray", "teardown", "passed", "ok")
    test_io("test.end", "tests/test_a.py::test_pass_stray")

    emit("stage.end", {"exit": 0, "wall_ms": 100})
    emit("run.exit", {"exit": 0, "termination": None, "wall_ms": 100})
    emit("run.end", {"exit": 0})
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify",
                "verdict": "green",
                "exit": 0,
                "counts": {
                    "passed": 2,
                    "failed": 0,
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
                    "corpus_present": False,
                    "model_files_present": True,
                    "knobs": "{}",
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


def test_summary_tolerates_skip_reason_key_and_never_echoes_it(
    tmp_path: Path, home: Path
) -> None:
    run_dir = seed_run(tmp_path / "elsewhere", "20260101T100000-bbbb0002")
    built = build_summary(run_dir, cwd=tmp_path, require_published=False)
    dumped = json.dumps(built)
    assert ABS_PATH not in dumped
    assert TOKEN not in dumped
    assert "lantern" not in dumped
    assert "should not store" not in dumped


def test_ingest_stores_scrubbed_bounded_skip_reason(tmp_path: Path, home: Path) -> None:
    run_dir = seed_run(tmp_path / "elsewhere", "20260101T100000-bbbb0003")
    assert lake.ingest_run(run_dir) is not None
    conn = lake.connect(read_only=True)
    try:
        rows = {
            nodeid: (code, reason)
            for nodeid, code, reason in conn.execute(
                "SELECT nodeid, reason_code, skip_reason FROM test_results"
            ).fetchall()
        }
    finally:
        conn.close()
    _code, skip_reason = rows["tests/test_a.py::test_skip"]
    assert _code == "skip"
    assert skip_reason is not None
    assert "/Users/" not in skip_reason
    assert HOME_USER not in skip_reason
    assert TOKEN not in skip_reason
    assert "corpus.bin" in skip_reason
    assert len(skip_reason) <= 120
    assert rows["tests/test_a.py::test_xfail"] == ("xfail", KNOWN_XFAIL)
    assert rows["tests/test_a.py::test_pass_stray"] == ("ok", None)
    assert rows["tests/test_a.py::test_pass"] == ("ok", None)


# Intentional pre-skip_reason schema: the in-place migration test below
# is the point — do not modernize to seedutil/ensure_schema.
OLD_TEST_RESULTS_DDL = (
    "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
    " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
    " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
    " attempt INTEGER, PRIMARY KEY (run_id, nodeid))"
)


def test_migration_upgrades_pre_column_db_in_place(tmp_path: Path, home: Path) -> None:
    db_path = tmp_path / "visibility.duckdb"  # lake_path() == <home>.parent / name
    conn = duckdb.connect(str(db_path))
    try:
        conn.execute(OLD_TEST_RESULTS_DDL)
        conn.execute(
            "INSERT INTO test_results VALUES ('old-run', 'tests/test_a.py::test_old',"
            " 'tests/test_a.py', 1, 'skipped', 'skip', NULL, 1, NULL, 1, 2, 1)"
        )
    finally:
        conn.close()

    conn = lake.connect()  # writable connect runs ensure_schema
    try:
        columns = {row[0] for row in conn.execute("DESCRIBE test_results").fetchall()}
        assert "skip_reason" in columns
        old = conn.execute(
            "SELECT outcome, reason_code, skip_reason FROM test_results"
            " WHERE nodeid = 'tests/test_a.py::test_old'"
        ).fetchone()
        assert old == ("skipped", "skip", None)  # old row intact, reason NULL
    finally:
        conn.close()

    lake.ensure_schema(lake.connect())  # idempotent on the upgraded DB

    run_dir = seed_run(tmp_path / "elsewhere", "20260101T100000-bbbb0004")
    assert lake.ingest_run(run_dir) == "20260101T100000-bbbb0004"
    conn = lake.connect(read_only=True)
    try:
        got = conn.execute(
            "SELECT skip_reason FROM test_results WHERE nodeid LIKE '%test_xfail'"
        ).fetchone()
        assert got == (KNOWN_XFAIL,)
    finally:
        conn.close()


# --- skip census grouping ----------------------------------------------------


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_skip_census_groups_by_skip_reason_with_reason_code_fallback() -> None:
    conn = duckdb.connect(":memory:")
    try:
        lake.ensure_schema(conn)
        conn.execute(
            "INSERT INTO runs VALUES ('r1', TIMESTAMP '2026-01-01 09:00:00',"
            " TIMESTAMP '2026-01-01 09:05:00', 'suite', 0, 'green', 1, 0, 5, 2, 'mac')"
        )

        def add(nodeid, outcome, reason_code, skip_reason):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, file, line, outcome,"
                " reason_code, skip_reason) VALUES ('r1', ?, 't.py', 1, ?, ?, ?)",
                [nodeid, outcome, reason_code, skip_reason],
            )

        add("t.py::s1", "skipped", "skip", "private corpus absent")
        add("t.py::s2", "skipped", "skip", "private corpus absent")
        add("t.py::s3", "skipped", "corpus_absent", None)  # legacy row
        add("t.py::s4", "skipped", "skip", "")  # empty text also falls back
        add("t.py::x1", "skipped", "xfail", KNOWN_XFAIL)
        add("t.py::x2", "skipped", "xfail", None)  # legacy xfail row
        add("t.py::p1", "passed", "ok", None)

        md = reports.run_report("skip-census", conn=conn)
    finally:
        conn.close()
    rows = {
        cells[2]: cells
        for cells in (_cells(ln) for ln in md.splitlines())
        if len(cells) == 6 and cells[0] == "suite"
    }
    # columns: stage, host, reason_code, skips, xfails, total
    assert rows["private corpus absent"][3:] == ["2", "0", "2"]
    assert rows["corpus_absent"][3:] == ["1", "0", "1"]
    assert rows["skip"][3:] == ["1", "0", "1"]
    # xfail classification comes from reason_code even when the group
    # label is the verbatim reason text.
    assert rows[KNOWN_XFAIL][3:] == ["0", "1", "1"]
    assert rows["xfail"][3:] == ["0", "1", "1"]


# --- end-to-end through `observe run` ----------------------------------------

SUITE = {
    "test_sample.py": f"""
import pytest

def test_pass():
    assert True

def test_skip_private():
    pytest.skip("private corpus absent at {ABS_PATH} token={TOKEN} {LONG_PROSE}")

@pytest.mark.xfail(reason="{KNOWN_XFAIL}")
def test_xfail():
    assert False
"""
}


def _run(cmd: Sequence[str | Path], *, cwd: Path, env: dict[str, str]):
    return subprocess.run(
        [str(part) for part in cmd],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_observe_run_end_to_end_skip_reason_reaches_lake_and_census(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    for name, body in SUITE.items():
        (repo / name).write_text(body, encoding="utf-8")
    _run(["git", "init", "-q"], cwd=repo, env=dict(os.environ))
    _run(["git", "add", "-A"], cwd=repo, env=dict(os.environ))
    _run(
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "base",
        ],
        cwd=repo,
        env=dict(os.environ),
    )
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(tmp_path / "runs")
    env.pop("TDT_RUN_DIR", None)
    result = _run(
        [OBSERVE, "run", "clean", "--", PY, "-m", "pytest", "-q"],
        cwd=repo,
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    # Events carry the scrubbed reason on phase.end and outcome payloads.
    run_id = (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()
    events = [
        json.loads(line)
        for line in (tmp_path / "runs" / run_id / "events.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    skipped_payloads = [
        e["payload"]
        for e in events
        if e["kind"] in {"phase.end", "outcome"}
        and e["payload"].get("outcome") == "skipped"
        and e["payload"].get("skip_reason")
    ]
    reasons = {p["skip_reason"] for p in skipped_payloads}
    assert any(r.startswith("private corpus absent") for r in reasons)
    assert KNOWN_XFAIL in reasons
    for reason in reasons:
        assert TOKEN not in reason
        assert "/Users/" not in reason
        assert len(reason) <= 120

    # Summary tolerates the new payload key and never echoes reason prose.
    shown = _run([OBSERVE, "show", "current", "--json"], cwd=repo, env=env)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    summary = json.loads(shown.stdout)
    assert summary["verdict"] == "green"
    assert summary["counts"]["passed"] == 1
    assert summary["counts"]["skipped"] == 1
    assert summary["counts"]["xfail"] == 1
    assert summary["raw_digest"]
    assert "private corpus absent" not in shown.stdout
    assert "lantern" not in shown.stdout

    # The lake stores the reason per test; the census groups by it.
    conn = duckdb.connect(str(tmp_path / "visibility.duckdb"), read_only=True)
    try:
        rows = {
            nodeid: (code, reason)
            for nodeid, code, reason in conn.execute(
                "SELECT nodeid, reason_code, skip_reason FROM test_results"
            ).fetchall()
        }
        assert rows["test_sample.py::test_xfail"] == ("xfail", KNOWN_XFAIL)
        code, reason = rows["test_sample.py::test_skip_private"]
        assert code == "skip"
        assert reason is not None and reason.startswith("private corpus absent")
        assert rows["test_sample.py::test_pass"] == ("ok", None)
        md = reports.run_report("skip-census", conn=conn)
    finally:
        conn.close()
    assert "private corpus absent" in md
    assert KNOWN_XFAIL in md
