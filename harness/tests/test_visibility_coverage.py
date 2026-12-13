"""Nightly-only per-test coverage collection: plugin -> lake (step 1).

Coverage is opt-in via ``TDT_COVERAGE_NIGHTLY=1`` and a lazily imported
``coverage`` package: with the env unset the plugin must not import it,
and when it is missing/broken the run must carry on untouched (fail-soft,
one stderr warning). Deterministic tests inject a fake ``coverage``
module (PYTHONPATH shim / module object) implementing the small API
surface the collector and ingest use; one integration test uses the real
package when importable and proves executed lines land in the lake.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake  # noqa: E402
from tdt_test_visibility.coverage_collect import (  # noqa: E402
    CoverageCollector,
    compress_lines,
    expand_lines,
)
from tdt_test_visibility.pytest_plugin import VisibilityPlugin  # noqa: E402

_FAKE_COVERAGE = '''
import json
import os
from pathlib import Path

_marker = os.environ.get("FAKE_COV_MARKER")
if _marker:
    Path(_marker).write_text("imported", encoding="utf-8")

INSTANCES = []


def _lines_for(nodeid):
    if "test_alpha" in nodeid:
        return {"backend/app/alpha.py": [1, 2, 3]}
    if "test_beta" in nodeid:
        return {"backend/app/alpha.py": [3, 4], "backend/app/beta.py": [1]}
    return {}


class _Data:
    def __init__(self, mapping):
        self._mapping = mapping or {}

    def measured_files(self):
        return set(self._mapping)

    def lines(self, filename):
        rows = self._mapping.get(filename) or {}
        return sorted(int(line) for line in rows) or None

    def contexts_by_lineno(self, filename):
        rows = self._mapping.get(filename) or {}
        return {int(line): list(ctxs) for line, ctxs in rows.items()}


class Coverage:
    def __init__(self, data_file=None, context=None, **_kwargs):
        self.data_file = data_file
        self._current = context or ""
        self._records = {}
        self.save_calls = 0
        self.switches = []
        INSTANCES.append(self)

    def start(self):
        pass

    def stop(self):
        pass

    def switch_context(self, new_context):
        previous = self._current
        self._current = new_context
        self.switches.append(new_context)
        for filename, lines in _lines_for(new_context).items():
            per_file = self._records.setdefault(filename, {})
            for line in lines:
                per_file.setdefault(line, [])
                if new_context not in per_file[line]:
                    per_file[line].append(new_context)
        return previous

    def save(self):
        self.save_calls += 1
        mapping = {
            filename: {str(line): ctxs for line, ctxs in sorted(per_file.items())}
            for filename, per_file in sorted(self._records.items())
        }
        Path(self.data_file).parent.mkdir(parents=True, exist_ok=True)
        Path(self.data_file).write_text(json.dumps(mapping), encoding="utf-8")

    def load(self):
        path = Path(self.data_file)
        self._loaded = _Data(json.loads(path.read_text(encoding="utf-8")))

    def get_data(self):
        return self._loaded
'''


def _load_fake_coverage(tmp_path: Path):
    shim_dir = tmp_path / "fake_coverage"
    shim_dir.mkdir(parents=True, exist_ok=True)
    shim = shim_dir / "coverage.py"
    shim.write_text(_FAKE_COVERAGE, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        f"fake_coverage_shim_{len(list(tmp_path.iterdir()))}", shim
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, shim_dir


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


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(runs))
    return runs


def _worker_file(run_dir: Path, name: str, mapping: dict) -> Path:
    cov_dir = run_dir / "coverage"
    cov_dir.mkdir(parents=True, exist_ok=True)
    path = cov_dir / name
    path.write_text(json.dumps(mapping), encoding="utf-8")
    return path


def _seed_minimal_run(base: Path, run_id: str) -> Path:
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
    events = [
        {
            "ts_utc": started,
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
                ("stage.end", {"exit": 0}),
                ("run.exit", {"exit": 0}),
                ("run.end", {"exit": 0}),
            ],
            start=1,
        )
    ]
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return run_dir


def _synthetic_project(base: Path) -> Path:
    proj = base / "proj"
    proj.mkdir(parents=True)
    (proj / "test_syn.py").write_text(
        "def test_alpha():\n    assert True\n\n\ndef test_beta():\n    assert True\n",
        encoding="utf-8",
    )
    return proj


def _inner_pytest(
    proj: Path,
    run_dir: Path,
    *,
    pythonpaths: list[str],
    nightly: bool = True,
    capture_off: bool = False,
    extra_env: dict[str, str] | None = None,
    test_file: str = "test_syn.py",
) -> subprocess.CompletedProcess[str]:
    run_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("TDT_COVERAGE_NIGHTLY", None)
    env["TDTOBS_RUN_DIR"] = str(run_dir)
    env["TDTOBS_RUN_ID"] = run_dir.name
    env["TDTOBS_BINDING_ID"] = "binding-cov"
    env["TDTOBS_STAGE"] = "verify"
    if nightly:
        env["TDT_COVERAGE_NIGHTLY"] = "1"
    env["PYTHONPATH"] = os.pathsep.join([*pythonpaths, str(TOOL_DIR)])
    if extra_env:
        env.update(extra_env)
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        test_file,
        "-p",
        "tdt_test_visibility.pytest_plugin",
        "-p",
        "no:cacheprovider",
        "-q",
    ]
    if capture_off:
        cmd.append("-s")
    return subprocess.run(
        cmd, cwd=proj, env=env, capture_output=True, text=True, timeout=120, check=False
    )


def _coverage_rows(conn, run_id: str) -> dict[tuple[str, str], dict]:
    rows = conn.execute(
        "SELECT nodeid, source_file, line_ranges, sha FROM test_coverage WHERE run_id = ?",
        [run_id],
    ).fetchall()
    return {
        (nodeid, source): {"lines": expand_lines(list(ranges)), "ranges": list(ranges), "sha": sha}
        for nodeid, source, ranges, sha in rows
    }


# --- line-range codec -------------------------------------------------------


def test_line_range_roundtrip() -> None:
    assert compress_lines({9, 1, 2, 3, 5, 10}) == [1, 3, 5, 5, 9, 10]
    assert expand_lines([1, 3, 5, 5, 9, 10]) == {1, 2, 3, 5, 9, 10}
    assert compress_lines(set()) == []
    assert expand_lines([]) == set()


# --- collector + plugin (in-process, fake coverage module) -----------------

def test_collector_switches_per_test_and_saves_once(tmp_path: Path) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    run_dir = tmp_path / "run"
    collector = CoverageCollector(run_dir, "gw0", module=fake)
    plugin = VisibilityPlugin(
        config=None, writer=_FakeWriter(), coverage_collector=collector
    )
    plugin.pytest_runtest_logstart(
        "test_syn.py::test_alpha", ("test_syn.py", 1, "")
    )
    plugin.pytest_runtest_logstart("test_syn.py::test_beta", ("test_syn.py", 5, ""))
    plugin.pytest_sessionfinish(SimpleNamespace(), 0)

    assert len(fake.INSTANCES) == 1
    cov = fake.INSTANCES[0]
    assert cov.switches == ["test_syn.py::test_alpha", "test_syn.py::test_beta"]
    assert cov.save_calls == 1
    data_files = sorted((run_dir / "coverage").glob("data-*"))
    assert [path.name for path in data_files] == ["data-gw0"]
    saved = json.loads(data_files[0].read_text(encoding="utf-8"))
    assert saved["backend/app/alpha.py"]["1"] == ["test_syn.py::test_alpha"]
    assert saved["backend/app/alpha.py"]["3"] == [
        "test_syn.py::test_alpha",
        "test_syn.py::test_beta",
    ]


def test_plugin_without_collector_never_touches_coverage(tmp_path: Path) -> None:
    plugin = VisibilityPlugin(config=None, writer=_FakeWriter())
    plugin.pytest_runtest_logstart("test_syn.py::test_alpha", ("test_syn.py", 1, ""))
    plugin.pytest_sessionfinish(SimpleNamespace(), 0)
    assert not (tmp_path / "coverage").exists()


def test_broken_coverage_fails_soft_with_one_warning(tmp_path: Path, capsys) -> None:
    class Exploding:
        def __init__(self, **_kwargs):
            raise RuntimeError("coverage boom")

    collector = CoverageCollector(
        tmp_path / "run", "master", module=SimpleNamespace(Coverage=Exploding)
    )
    plugin = VisibilityPlugin(
        config=None, writer=_FakeWriter(), coverage_collector=collector
    )
    plugin.pytest_runtest_logstart("test_syn.py::test_alpha", ("test_syn.py", 1, ""))
    # A second test must not warn again or raise.
    plugin.pytest_runtest_logstart("test_syn.py::test_beta", ("test_syn.py", 5, ""))
    plugin.pytest_sessionfinish(SimpleNamespace(), 0)
    assert collector.failed
    err = capsys.readouterr().err
    assert err.count("coverage disabled") == 1
    assert "coverage boom" in err


# --- subprocess: fake shim through the real plugin registration -------------


def test_fake_shim_end_to_end_then_ingest(tmp_path: Path, home: Path) -> None:
    fake, shim_dir = _load_fake_coverage(tmp_path)
    proj = _synthetic_project(tmp_path)
    run_dir = tmp_path / "run-1"
    result = _inner_pytest(proj, run_dir, pythonpaths=[str(shim_dir)])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
    data_files = sorted((run_dir / "coverage").glob("data-*"))
    assert len(data_files) == 1

    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=ROOT
        )
        assert summary["ok"] is True
        assert summary["parsed"] == 1 and summary["failed"] == 0
        rows = _coverage_rows(conn, "run-1")
        assert rows[("test_syn.py::test_alpha", "backend/app/alpha.py")]["lines"] == {1, 2, 3}
        beta_alpha = rows[("test_syn.py::test_beta", "backend/app/alpha.py")]
        assert beta_alpha["lines"] == {3, 4}
        assert beta_alpha["ranges"] == [3, 4]
        assert rows[("test_syn.py::test_beta", "backend/app/beta.py")]["lines"] == {1}
        assert conn.execute(
            "SELECT ok FROM coverage_runs WHERE run_id = 'run-1'"
        ).fetchone()[0] is True
    finally:
        conn.close()


def test_env_off_does_not_import_coverage(tmp_path: Path) -> None:
    _fake, shim_dir = _load_fake_coverage(tmp_path)
    proj = _synthetic_project(tmp_path)
    run_dir = tmp_path / "run-off"
    marker = tmp_path / "imported.marker"
    result = _inner_pytest(
        proj,
        run_dir,
        pythonpaths=[str(shim_dir)],
        nightly=False,
        extra_env={"FAKE_COV_MARKER": str(marker)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
    assert not marker.exists()
    assert not (run_dir / "coverage").exists()


def test_missing_coverage_never_breaks_run(tmp_path: Path) -> None:
    shim_dir = tmp_path / "broken_coverage"
    shim_dir.mkdir(parents=True)
    (shim_dir / "coverage.py").write_text(
        "raise ImportError('coverage deliberately unavailable')\n", encoding="utf-8"
    )
    proj = _synthetic_project(tmp_path)
    run_dir = tmp_path / "run-broken"
    result = _inner_pytest(
        proj, run_dir, pythonpaths=[str(shim_dir)], capture_off=True
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
    assert "coverage disabled" in result.stderr
    assert sorted((run_dir / "coverage").glob("data-*")) == []


# --- ingest (direct worker files) -------------------------------------------


def test_ingest_merges_workers_restricts_sources_and_hashes(
    tmp_path: Path, home: Path
) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    repo_root = tmp_path / "repo"
    source = repo_root / "backend" / "app" / "a.py"
    source.parent.mkdir(parents=True)
    source.write_text("one\ntwo\nthree\n", encoding="utf-8")
    run_dir = _seed_minimal_run(tmp_path / "runs", "run-merge")
    n1 = "tests/test_a.py::test_one"
    n2 = "tests/test_a.py::test_two"
    _worker_file(
        run_dir,
        "data-gw0",
        {
            "backend/app/a.py": {"1": [n1], "2": [n1], "3": [n2], "7": [f"static|{n1}"]},
            "backend/tests/test_a.py": {"1": [n1]},
            "frontend/src/widget.ts": {"5": [n1]},
        },
    )
    _worker_file(
        run_dir,
        "data-gw1",
        {
            # Line 4 has only the empty context: ingest must ignore it.
            "backend/app/a.py": {"2": [n1], "9": [n1], "4": [""]},
            str(tmp_path / "outside.py"): {"1": [n1]},
        },
    )

    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=repo_root
        )
        assert summary["ok"] is True
        assert summary["parsed"] == 2 and summary["failed"] == 0
        assert summary["rows"] == 3 and summary["nodeids"] == 2
        rows = _coverage_rows(conn, "run-merge")
        merged = rows[(n1, "backend/app/a.py")]
        assert merged["lines"] == {1, 2, 7, 9}
        assert merged["ranges"] == [1, 2, 7, 7, 9, 9]
        assert merged["sha"] == hashlib.sha256(source.read_bytes()).hexdigest()
        assert rows[(n2, "backend/app/a.py")]["lines"] == {3}
        assert rows[(n1, "frontend/src/widget.ts")]["lines"] == {5}
        assert rows[(n1, "frontend/src/widget.ts")]["sha"] is None
        assert not any(src == "tests/test_a.py" for _n, src in rows)
        assert not any("outside" in src for _n, src in rows)
    finally:
        conn.close()


def test_ingest_partial_corrupt_is_not_ok(tmp_path: Path, home: Path) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    run_dir = _seed_minimal_run(tmp_path / "runs", "run-partial")
    _worker_file(run_dir, "data-gw0", {"backend/app/a.py": {"1": ["t.py::test_one"]}})
    (run_dir / "coverage" / "data-gw1").write_bytes(b"not json at all")

    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=tmp_path
        )
        assert summary["ok"] is False
        assert summary["parsed"] == 1 and summary["failed"] == 1
        assert summary["rows"] == 1
        assert conn.execute(
            "SELECT ok FROM coverage_runs WHERE run_id = 'run-partial'"
        ).fetchone()[0] is False
    finally:
        conn.close()


def test_ingest_all_corrupt_and_no_files(tmp_path: Path, home: Path) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    run_dir = _seed_minimal_run(tmp_path / "runs", "run-corrupt")
    (run_dir / "coverage").mkdir(parents=True)
    (run_dir / "coverage" / "data-gw0").write_bytes(b"garbage")
    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=tmp_path
        )
        assert summary["ok"] is False and summary["parsed"] == 0 and summary["failed"] == 1
        assert conn.execute(
            "SELECT ok FROM coverage_runs WHERE run_id = 'run-corrupt'"
        ).fetchone()[0] is False
        assert _coverage_rows(conn, "run-corrupt") == {}

        empty_dir = _seed_minimal_run(tmp_path / "runs", "run-empty")
        summary = lake.ingest_coverage(
            empty_dir, conn=conn, coverage_module=fake, repo_root=tmp_path
        )
        assert summary["ok"] is False and summary["parsed"] == 0 and summary["failed"] == 0
        # No files discovered: no attempt row (absence means no coverage run).
        assert conn.execute(
            "SELECT COUNT(*) FROM coverage_runs WHERE run_id = 'run-empty'"
        ).fetchone()[0] == 0
    finally:
        conn.close()


def test_ingest_is_idempotent(tmp_path: Path, home: Path) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    run_dir = _seed_minimal_run(tmp_path / "runs", "run-idem")
    _worker_file(run_dir, "data-master", {"backend/app/a.py": {"1": ["t.py::test_one"]}})
    conn = lake.connect()
    try:
        first = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=tmp_path
        )
        second = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=tmp_path
        )
        assert first["rows"] == second["rows"] == 1
        assert conn.execute("SELECT COUNT(*) FROM test_coverage").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM coverage_runs").fetchone()[0] == 1
    finally:
        conn.close()


# --- DDL migration + completeness + prune -----------------------------------

def test_ensure_schema_migrates_old_lake_in_place(tmp_path: Path, home: Path) -> None:
    import duckdb

    path = lake.lake_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = duckdb.connect(str(path))
    try:
        # Intentional ancient schema (a runs table predating every later
        # column): in-place migration preserving the old row is the point.
        raw.execute(
            "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP)"
        )
        raw.execute(
            "INSERT INTO runs VALUES ('old-run', TIMESTAMP '2026-01-01 10:00:00')"
        )
    finally:
        raw.close()

    conn = lake.connect()
    try:
        # Old rows survive; new tables and indexes appear alongside them.
        assert conn.execute("SELECT run_id FROM runs").fetchall() == [("old-run",)]
        assert conn.execute("SELECT COUNT(*) FROM test_coverage").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM coverage_runs").fetchone()[0] == 0
        indexes = {
            row[0]
            for row in conn.execute(
                "SELECT index_name FROM duckdb_indexes()"
            ).fetchall()
        }
        assert "test_coverage_source_idx" in indexes
        assert "test_coverage_run_idx" in indexes
        # ensure_schema is idempotent: a second connect changes nothing.
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at)"
            " VALUES ('old-run', TRUE, now())"
        )
    finally:
        conn.close()
    conn = lake.connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM coverage_runs").fetchone()[0] == 1
    finally:
        conn.close()


def test_coverage_completeness_for_latest_run(tmp_path: Path, home: Path) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    ok_dir = _seed_minimal_run(tmp_path / "runs", "run-ok")
    _worker_file(
        ok_dir,
        "data-master",
        {
            "backend/app/a.py": {"1": ["t.py::test_one", "t.py::test_two"]},
        },
    )
    conn = lake.connect()
    try:
        lake.ingest_coverage(ok_dir, conn=conn, coverage_module=fake, repo_root=tmp_path)
        # A later failed attempt (all-corrupt) becomes the latest run.
        bad_dir = _seed_minimal_run(tmp_path / "runs", "run-bad")
        (bad_dir / "coverage").mkdir(parents=True)
        (bad_dir / "coverage" / "data-gw0").write_bytes(b"garbage")
        lake.ingest_coverage(bad_dir, conn=conn, coverage_module=fake, repo_root=tmp_path)
        for nodeid in ("t.py::test_one", "t.py::test_two", "t.py::test_three"):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid) VALUES (?, ?)",
                ["run-ok", nodeid],
            )
        result = lake.coverage_completeness(conn)
        assert result["attempted_runs"] == 2
        assert result["ok_runs"] == 1 and result["failed_runs"] == 1
        assert result["total_rows"] == 2
        assert result["total_nodeids_with_coverage"] == 2
        assert result["latest_run_id"] == "run-bad"
        assert result["latest_ok"] is False
        assert result["latest_rows"] == 0
        assert result["latest_nodeids_with_coverage"] == 0
        assert result["latest_nodeids_total"] == 0  # no test_results for run-bad
    finally:
        conn.close()


def test_prune_removes_coverage_rows_with_their_run(tmp_path: Path, home: Path) -> None:
    conn = lake.connect()
    try:
        for run_id, stamp in (
            ("run-old", "2026-01-01 10:00:00"),
            ("run-new", "2026-01-02 10:00:00"),
        ):
            conn.execute(
                "INSERT INTO runs (run_id, started_at) VALUES (?, CAST(? AS TIMESTAMP))",
                [run_id, stamp],
            )
            conn.execute(
                "INSERT INTO coverage_runs (run_id, ok, collected_at)"
                " VALUES (?, TRUE, CAST(? AS TIMESTAMP))",
                [run_id, stamp],
            )
            conn.execute(
                "INSERT INTO test_coverage"
                " (run_id, nodeid, source_file, line_ranges, sha)"
                " VALUES (?, ?, ?, ?, ?)",
                [run_id, "t.py::test_one", "backend/app/a.py", [1, 1], None],
            )
        pruned = lake.prune_lake(conn, keep_runs=1, max_age_days=3650)
        assert pruned == 1
        coverage = conn.execute("SELECT run_id FROM test_coverage").fetchall()
        runs = conn.execute("SELECT run_id FROM coverage_runs").fetchall()
        assert [r[0] for r in coverage] == ["run-new"]
        assert [r[0] for r in runs] == ["run-new"]
    finally:
        conn.close()


# --- ingest_all_pending wiring ----------------------------------------------


def test_ingest_all_pending_ingests_coverage(tmp_path: Path, home: Path, monkeypatch) -> None:
    fake, _shim_dir = _load_fake_coverage(tmp_path)
    run_dir = _seed_minimal_run(home, "run-pending")
    _worker_file(
        run_dir, "data-master", {"backend/app/a.py": {"2": ["t.py::test_one"]}}
    )

    def ingest_with_fake(conn, target: Path, run_id: str):
        return lake.ingest_coverage(
            target, conn=conn, coverage_module=fake, repo_root=ROOT
        )

    monkeypatch.setattr(lake, "_coverage_ingest", ingest_with_fake)
    assert lake.ingest_all_pending() == ["run-pending"]
    conn = lake.connect(read_only=True)
    try:
        rows = _coverage_rows(conn, "run-pending")
        assert rows[("t.py::test_one", "backend/app/a.py")]["lines"] == {2}
        assert conn.execute(
            "SELECT ok FROM coverage_runs WHERE run_id = 'run-pending'"
        ).fetchone()[0] is True
    finally:
        conn.close()


def test_ingest_all_pending_coverage_failure_is_best_effort(
    tmp_path: Path, home: Path, monkeypatch, capsys
) -> None:
    run_dir = _seed_minimal_run(home, "run-pending-fail")
    _worker_file(run_dir, "data-master", {"backend/app/a.py": {"2": ["t.py::test_one"]}})

    def exploding(conn, target: Path, run_id: str):
        raise RuntimeError("cov-boom")

    monkeypatch.setattr(lake, "_coverage_ingest", exploding)
    assert lake.ingest_all_pending() == ["run-pending-fail"]
    err = capsys.readouterr().err
    assert "run-pending-fail" in err
    assert "cov-boom" in err


def test_xdist_workers_write_per_worker_data_files(tmp_path: Path, home: Path) -> None:
    pytest.importorskip("xdist")
    fake, shim_dir = _load_fake_coverage(tmp_path)
    proj = _synthetic_project(tmp_path)
    run_dir = tmp_path / "run-xdist"
    run_dir.mkdir(parents=True)
    env = dict(os.environ)
    env.update(
        {
            "TDTOBS_RUN_DIR": str(run_dir),
            "TDTOBS_RUN_ID": run_dir.name,
            "TDTOBS_BINDING_ID": "binding-cov",
            "TDTOBS_STAGE": "verify",
            "TDT_COVERAGE_NIGHTLY": "1",
            "PYTHONPATH": os.pathsep.join([str(shim_dir), str(TOOL_DIR)]),
        }
    )
    result = subprocess.run(
        [
            sys.executable, "-m", "pytest", "test_syn.py", "-n", "2",
            "-p", "tdt_test_visibility.pytest_plugin",
            "-p", "no:cacheprovider", "-q",
        ],
        cwd=proj, env=env, capture_output=True, text=True, timeout=120, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 passed" in result.stdout
    names = [path.name for path in sorted((run_dir / "coverage").glob("data-*"))]
    assert 1 <= len(names) <= 2
    assert all(name.startswith("data-gw") for name in names)  # master writes nothing
    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(
            run_dir, conn=conn, coverage_module=fake, repo_root=ROOT
        )
        assert summary["ok"] is True
        rows = _coverage_rows(conn, run_dir.name)
        assert rows[("test_syn.py::test_alpha", "backend/app/alpha.py")]["lines"] == {1, 2, 3}
        assert rows[("test_syn.py::test_beta", "backend/app/beta.py")]["lines"] == {1}
    finally:
        conn.close()


# --- real coverage.py (only when importable in this environment) ------------


def test_real_coverage_records_executed_lines(tmp_path: Path, home: Path) -> None:
    pytest.importorskip("coverage")
    repo_root = tmp_path / "synthetic-repo"
    mod = repo_root / "backend" / "app" / "mod.py"
    mod.parent.mkdir(parents=True)
    (repo_root / "backend" / "app" / "__init__.py").write_text("", encoding="utf-8")
    mod.write_text(
        "def add(a, b):\n    return a + b\n\n\ndef unused():\n    return 99\n",
        encoding="utf-8",
    )
    (repo_root / "test_mod.py").write_text(
        "from backend.app.mod import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        encoding="utf-8",
    )
    run_dir = tmp_path / "run-real"
    result = _inner_pytest(
        repo_root, run_dir, pythonpaths=[str(repo_root)], test_file="test_mod.py"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout
    assert sorted((run_dir / "coverage").glob("data-*"))

    conn = lake.connect()
    try:
        summary = lake.ingest_coverage(run_dir, conn=conn, repo_root=repo_root)
        assert summary["ok"] is True and summary["parsed"] >= 1
        rows = _coverage_rows(conn, run_dir.name)
        hit = rows[("test_mod.py::test_add", "backend/app/mod.py")]
        assert 2 in hit["lines"]  # return a + b executed during the test
        assert 5 not in hit["lines"]  # unused() body never ran
        assert hit["sha"] == hashlib.sha256(mod.read_bytes()).hexdigest()
    finally:
        conn.close()
