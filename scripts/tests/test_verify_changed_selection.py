"""`make verify-changed` records what it selected, joined to the test-bearing run it performed.

`selection_runs` was 0 while every lane ran `verify-changed`: only `observe affected --record`
wrote the table, and the gate that picks a selection never wrote one. The row is only useful if
it joins: `selection_runs.run_id` is the `runs.run_id` of the **observed pytest run** the gate
performed (`observe run verify-changed -- uv run python scripts/pytest_counts.py …`, enabled by
`TDTOBS_TESTS_OBSERVE`), which folds per-test rows into the lake. A guard receipt row carries no
`test_results` on purpose and is never the join target.

A selection whose observed run never started (a fake runner, or the frontend floor, which has no
observer) is recorded under a `sel-…` selection id: no `runs` row carries it, so
`report selection-cost` shows it as *not measured* rather than inventing a join.

These tests drive the real chain: a real pytest through `scripts/tests_cmd.py` (the gate's
selected path) and a real `observe run verify-fast` (the fallback path), each writing per-test
rows into a temp `VISIBILITY_HOME` lake.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import types
import uuid
from pathlib import Path
from typing import Any

import pytest
from harness.core.proc import run as proc_run  # pyrefly: ignore[missing-import]

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "harness" / "bin"
for entry in (str(TOOL_DIR), str(REPO / "scripts"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402
from tdt_test_visibility import (  # noqa: E402
    impact_numbers,
    lake,
    reports,
    selector,
    verify_selection,
)


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def _selection(
    *,
    tests: tuple[str, ...] = ("scripts/tests/test_mod.py",),
    fallback: str = "",
) -> Selection:
    return Selection(
        base="HEAD",
        changed=("scripts/mod.py",),
        tests=tests,
        universe=700,
        importers=1,
        rule="imports",
        fallback=fallback,
    )


def _repo_probe() -> tuple[str, Path]:
    """A tiny test file at a repo-relative path: the shape `impact` selects."""
    folder = REPO / ".cache" / f"selc-probe-{uuid.uuid4().hex}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "test_probe.py"
    path.write_text("def test_ok():\n    assert True\n")
    return path.relative_to(REPO).as_posix(), folder


def _rows(sql: str, params: list[Any] | None = None) -> list[tuple[Any, ...]]:
    conn = lake.connect(read_only=True)
    try:
        return conn.execute(sql, params or []).fetchall()
    finally:
        conn.close()


def _report_md(tmp_path: Path) -> str:
    conn = lake.connect(read_only=True)
    try:
        return reports.run_report("selection-cost", conn=conn)
    finally:
        conn.close()


def _report_row(md: str, run_id: str) -> dict[str, str]:
    head = next(ln for ln in md.splitlines() if ln.startswith("| run_id |"))
    header = [c.strip() for c in head.strip("|").split("|")]
    lines = [ln for ln in md.splitlines() if ln.startswith(f"| {run_id} |")]
    assert len(lines) == 1, f"expected one row for {run_id}, got {lines}\n{md}"
    cells = [c.strip() for c in lines[0].strip("|").split("|")]
    return dict(zip(header, cells, strict=True))


class RealSelectedRun:
    """Emulates `make tests FILES=...` with the real `tests_cmd` chain under the given env."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "tests", argv
        import tests_cmd  # pyrefly: ignore[missing-import] - scripts/ on sys.path above

        files = " ".join(argv[2:]).removeprefix("FILES=").split()
        old = dict(os.environ)
        try:
            os.environ.clear()
            os.environ.update(kwargs.get("env") or old)
            code = tests_cmd.main(["--files", *files, "--mem", "1500", "--timeout", "120"])
        finally:
            os.environ.clear()
            os.environ.update(old)
        return subprocess.CompletedProcess(list(argv), code, stdout="", stderr="")


class RealFallbackRun:
    """Emulates `make verify-fast`: the suite stage is `observe run verify-fast -- pytest …`."""

    def __init__(self, probe: Path) -> None:
        self.probe = probe
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "verify-fast", argv
        done = proc_run(
            [
                "uv",
                "run",
                "python",
                "harness/bin/observe",
                "run",
                "verify-fast",
                "--",
                "uv",
                "run",
                "python",
                "scripts/pytest_counts.py",
                str(self.probe),
                "-q",
            ],
            cwd=REPO,
            env=kwargs.get("env") or dict(os.environ),
            timeout=120,
        )
        return subprocess.CompletedProcess(list(argv), done.code, stdout="", stderr="")


class FakeRunner:
    """A runner that performs nothing: the observed run never starts, so no run id exists."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")


def test_a_selected_run_joins_its_test_bearing_run_and_the_report_measures_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    rel, folder = _repo_probe()
    try:
        run = RealSelectedRun()
        selection = _selection(tests=(rel,))
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base: selection,
        )
        assert code == 0, run.calls
        out = capsys.readouterr().out
        joined = _rows(
            "SELECT s.run_id, s.mode, s.selected_nodeids, s.reasons, s.changed_files,"
            " r.stage, (SELECT count(*) FROM test_results tr WHERE tr.run_id = s.run_id)"
            " FROM selection_runs s JOIN runs r USING (run_id)"
        )
        assert len(joined) == 1, joined
        run_id, mode, nodeids, reasons, changed_files, stage, results = joined[0]
        assert not run_id.startswith("receipt-"), run_id
        assert stage == "verify-changed"
        assert results >= 1
        assert mode == "verify-changed:selected"
        assert nodeids == [rel]
        assert reasons == ["imports"] and len(reasons) == len(nodeids)
        assert changed_files == ["scripts/mod.py"]
        assert f"selection recorded · run {run_id}" in out, out

        md = _report_md(tmp_path)
        assert "0 rows matched" not in md, md
        row = _report_row(md, run_id)
        assert row["pr"] == "local"
        assert row["mode"] == "verify-changed:selected"
        assert row["selected_files"] == "1"
        assert row["selected_tests"] == "1"
        assert row["results"] == "1"
        assert row["status"] == "measured"
        assert row["share_pct"] == "100"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_fallback_run_joins_the_inner_verify_fast_test_bearing_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    probe = tmp_path / "test_probe.py"
    probe.write_text("def test_ok():\n    assert True\n")
    run = RealFallbackRun(probe)
    selection = _selection(tests=(), fallback="no importer: scripts/mod.py")
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    assert code == 0, run.calls
    joined = _rows(
        "SELECT s.run_id, s.mode, s.selected_nodeids, s.changed_files, r.stage,"
        " (SELECT count(*) FROM test_results tr WHERE tr.run_id = s.run_id)"
        " FROM selection_runs s JOIN runs r USING (run_id)"
    )
    assert len(joined) == 1, joined
    run_id, mode, nodeids, changed_files, stage, results = joined[0]
    assert not run_id.startswith("receipt-"), run_id
    assert stage == "verify-fast"
    assert results >= 1, "fallback joins the inner test-bearing verify-fast run"
    assert mode == "verify-changed:fallback"
    assert nodeids == []
    assert changed_files == ["scripts/mod.py"]
    row = _report_row(_report_md(tmp_path), run_id)
    assert row["status"] == "measured"
    assert row["suite_ms"] != ""


def test_a_selection_without_an_observed_run_records_a_selection_id_not_a_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    run = FakeRunner()
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: _selection(),
    )
    assert code == 0, run.calls
    recorded = _rows("SELECT run_id, mode FROM selection_runs WHERE mode LIKE 'verify-changed:%'")
    assert len(recorded) == 1, recorded
    run_id, mode = recorded[0]
    assert run_id.startswith("sel-"), run_id
    assert mode == "verify-changed:selected"
    assert _rows("SELECT 1 FROM runs WHERE run_id = ?", [run_id]) == [], "no fabricated run"
    # The shadow row is recorded too, under its own selection id: no observed run, no fake join.
    shadow = _shadow_rows()
    assert len(shadow) == 1 and shadow[0][0].startswith("sel-"), shadow
    md = _report_md(tmp_path)
    row = _report_row(md, run_id)
    assert row["status"] == "not measured"
    assert row["selected_ms"] == "" and row["suite_ms"] == ""


def _head_sha() -> str:
    """The commit `git rev-parse HEAD` names here: what a shadow row's `head_sha` must be."""
    done = proc_run(("git", "rev-parse", "HEAD"), cwd=REPO, timeout=10)
    return (done.stdout.decode() if isinstance(done.stdout, bytes) else done.stdout).strip()


def _shadow(
    *,
    mode: str = "coverage",
    nodeids: tuple[str, ...] = ("scripts/tests/test_mod.py::test_ok",),
) -> selector.Selection:
    """One shadow-selector answer: its nodeids and post-fallback mode, as `select_tests` gives."""
    found = selector.Selection(
        mode=mode, base="HEAD", head=_head_sha(), changed_files=["scripts/mod.py"]
    )
    for nodeid in nodeids:
        found.add(nodeid, "direct:scripts/mod.py:1-2")
    return found


def _shadow_rows() -> list[tuple[Any, ...]]:
    return _rows(
        "SELECT run_id, pr, mode, selected_nodeids, reasons, changed_files, head_sha"
        " FROM selection_runs WHERE mode IN ('coverage', 'fallback', 'all')"
    )


def test_a_selected_run_records_the_nodeid_level_shadow_selection_at_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Default on: every `verify-changed` selection run logs the shadow selector's nodeids at HEAD.

    The escape loop's denominator is a nodeid-level row at `head_sha` (a file-level
    `verify-changed:*` row must not score). `observe affected --record` writes one at the landing;
    this proves the gate writes one on every run with no flag.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    rel, folder = _repo_probe()
    try:
        run = RealSelectedRun()
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base: _selection(tests=(rel,)),
        )
        assert code == 0, run.calls
        rows = _shadow_rows()
        assert len(rows) == 1, rows
        run_id, pr, mode, nodeids, reasons, changed_files, head_sha = rows[0]
        assert run_id.startswith("sel-"), run_id
        assert pr == "local"
        assert mode == "coverage"
        assert nodeids == ["scripts/tests/test_mod.py::test_ok"]
        assert reasons == ["direct:scripts/mod.py:1-2"]
        assert changed_files == ["scripts/mod.py"]
        assert head_sha == _head_sha()
        out = capsys.readouterr().out
        assert "shadow selection recorded" in out, out
        assert "1 nodeid(s)" in out or "1 nodeids" in out, out
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_fallback_run_records_shadow_mode_fallback_and_the_post_fallback_nodeids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a fallback the shadow row carries the selector's own post-fallback mode and nodeids."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector,
        "select_tests",
        lambda *_a, **_k: _shadow(mode="fallback", nodeids=("scripts/tests/test_mod.py::test_fb",)),
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(tests=(), fallback="no importer: scripts/mod.py"),
    )
    assert code == 0
    rows = _shadow_rows()
    assert len(rows) == 1, rows
    _run_id, _pr, mode, nodeids, _reasons, _changed, _head = rows[0]
    assert mode == "fallback"
    assert nodeids == ["scripts/tests/test_mod.py::test_fb"]


def test_a_fallback_row_never_stores_the_pre_fallback_candidate_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 4: a fallback runs the whole suite; `selected_nodeids` must not name a subset."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(
            tests=("scripts/tests/test_mod.py",), fallback="no importer: scripts/mod.py"
        ),
    )
    assert code == 0
    rows = _rows(
        "SELECT mode, selected_nodeids FROM selection_runs WHERE mode LIKE 'verify-changed:%'"
    )
    assert rows == [("verify-changed:fallback", [])], rows


def test_a_published_run_id_must_exist_in_the_lake_to_be_joined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 2: a run id published but never ingested is not a join — record a sel-… id."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    pointer = tmp_path / "run.json"
    pointer.write_text(json.dumps({"schema": 1, "run": "ghost-run"}), encoding="utf-8")
    conn = lake.connect()  # schema only: no `runs` row carries ghost-run
    conn.close()
    run_id = verify_selection.record(
        _selection(tests=()), pointer, mode="verify-changed:selected", root=REPO
    )
    assert run_id.startswith("sel-"), run_id
    assert _rows("SELECT 1 FROM runs WHERE run_id = ?", [run_id]) == []


def test_a_lake_failure_is_printed_and_never_changes_the_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Telemetry: a lake problem prints why and leaves the gate's own exit code alone."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))

    def refuse(*_a: Any, **_k: Any) -> Any:
        raise RuntimeError("lake is unavailable")

    monkeypatch.setattr(lake, "connect", refuse)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "NOT recorded" in out and "lake is unavailable" in out, out


def test_a_locked_lake_is_retried_so_the_selection_row_lands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 3's root cause: another lane holds the DuckDB write lock; the row still lands."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    real = lake.connect
    calls = {"n": 0}

    def contended(read_only: bool = False) -> Any:
        calls["n"] += 1
        if calls["n"] <= 2:
            raise RuntimeError(
                'IO Error: Could not set lock on file "visibility.duckdb":'
                " Conflicting lock is held in python3.13 (PID 1) by user x"
            )
        return real(read_only=read_only)

    monkeypatch.setattr(lake, "connect", contended)
    run_id = verify_selection.record(
        _selection(tests=()), tmp_path / "missing.json", mode="verify-changed:selected", root=REPO
    )
    assert run_id.startswith("sel-")
    assert _rows("SELECT mode FROM selection_runs WHERE run_id = ?", [run_id]) == [
        ("verify-changed:selected",)
    ]


_CONCURRENT_CHILD = """
import sys, time
from pathlib import Path
sys.path.insert(0, {tool!r})
sys.path.insert(0, {repo!r})
from tdt_test_visibility import verify_selection
from scripts.impact import Selection
ready, go, pointer, pr = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
Path(ready).write_text("1")
while not Path(go).exists():
    time.sleep(0.002)
sel = Selection(base="HEAD", changed=("scripts/mod.py",), tests=(), universe=0, importers=0)
run_id = verify_selection.record(
    sel, Path(pointer), mode="verify-changed:selected", root=Path({repo!r}), pr=pr
)
print(run_id, flush=True)
"""


def test_two_concurrent_selection_writers_both_land_a_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 3: two lanes sharing VISIBILITY_HOME write at once — neither row is lost."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    conn = lake.connect()  # the lake exists; both children then collide on its write lock
    conn.close()
    code = _CONCURRENT_CHILD.format(tool=str(TOOL_DIR), repo=str(REPO))
    go = tmp_path / "go"
    ready = {pr: tmp_path / f"ready-{pr}" for pr in ("one", "two")}
    done: dict[str, Any] = {}

    def launch(pr: str) -> None:
        done[pr] = proc_run(
            (
                sys.executable,
                "-c",
                code,
                str(ready[pr]),
                str(go),
                str(tmp_path / f"missing-{pr}.json"),
                pr,
            ),
            cwd=REPO,
            timeout=180,
        )

    threads = [threading.Thread(target=launch, args=(pr,)) for pr in ready]
    for thread in threads:
        thread.start()
    deadline = time.time() + 90
    while time.time() < deadline and not all(path.exists() for path in ready.values()):
        time.sleep(0.02)
    go.write_text("1")
    for thread in threads:
        thread.join(timeout=200)
    assert [done[pr].code for pr in ready] == [0, 0], done
    rows = _rows("SELECT run_id, pr FROM selection_runs ORDER BY pr")
    assert sorted(pr for _id, pr in rows) == ["one", "two"], rows


def _fe_selection() -> Selection:
    """A frontend selection with one attributable test file: the second stage of a both-stage run."""
    return Selection(
        base="HEAD",
        changed=("frontend/src/lib/thing.ts",),
        tests=("frontend/tests/thing.test.ts",),
        universe=20,
        importers=1,
        rule="imports",
        runner="frontend",
    )


def test_a_both_stage_run_records_exactly_one_shadow_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The shadow selection is per tree/diff, not per stage: two active stages, one row.

    A branch changing python and frontend runs both stages; before the fix each stage called
    `_record_shadow`, writing two twin rows (different `sel-` ids, same `head_sha`/nodeids) that
    `escape_report` double-counted as two selections for one run.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select=lambda _r, _b: _selection(tests=("scripts/tests/test_mod.py",)),
        select_fe=lambda _r, _b: _fe_selection(),
    )
    assert code == 0
    out = capsys.readouterr().out
    shadow = _shadow_rows()
    assert len(shadow) == 1, shadow
    assert out.count("shadow selection recorded") == 1, out
    # One cost row per stage is still right: each stage performed its own run.
    cost = _rows("SELECT mode FROM selection_runs WHERE mode LIKE 'verify-changed:%'")
    assert sorted(mode for (mode,) in cost) == [
        "verify-changed:selected",
        "verify-changed:selected",
    ], cost


def test_a_non_lock_lake_error_attempts_once_and_never_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the DuckDB lock contest is retried: a real lake failure surfaces on attempt one."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    calls = {"n": 0}
    sleeps: list[float] = []

    def broken(*_a: Any, **_k: Any) -> Any:
        calls["n"] += 1
        raise RuntimeError("IO Error: disk full")

    monkeypatch.setattr(lake, "connect", broken)
    monkeypatch.setattr(verify_selection, "time", types.SimpleNamespace(sleep=sleeps.append))
    with pytest.raises(RuntimeError, match="disk full"):
        verify_selection.record(
            _selection(tests=()),
            tmp_path / "missing.json",
            mode="verify-changed:selected",
            root=REPO,
        )
    assert calls["n"] == 1, calls
    assert sleeps == [], sleeps


def test_lock_retries_stop_sleeping_after_the_final_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lock that never clears wastes no delay after the last attempt: 7 sleeps, 4.2 s."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    calls = {"n": 0}
    sleeps: list[float] = []

    def contended(*_a: Any, **_k: Any) -> Any:
        calls["n"] += 1
        raise RuntimeError(
            'IO Error: Could not set lock on file "visibility.duckdb":'
            " Conflicting lock is held in python3.13 (PID 1) by user x"
        )

    monkeypatch.setattr(lake, "connect", contended)
    monkeypatch.setattr(verify_selection, "time", types.SimpleNamespace(sleep=sleeps.append))
    with pytest.raises(RuntimeError, match="Could not set lock"):
        verify_selection.record(
            _selection(tests=()),
            tmp_path / "missing.json",
            mode="verify-changed:selected",
            root=REPO,
        )
    assert calls["n"] == verify_selection.LOCK_ATTEMPTS, calls
    assert sleeps == pytest.approx(
        [
            verify_selection.LOCK_DELAY_S * (attempt + 1)
            for attempt in range(verify_selection.LOCK_ATTEMPTS - 1)
        ]
    )
    assert sum(sleeps) == pytest.approx(4.2), sum(sleeps)


def test_escape_scoring_joins_a_later_run_on_created_at_not_head_sha(tmp_path: Path) -> None:
    """The join is `created_at` only: `head_sha` is recorded on the row, never compared.

    A failure after the selection on a *different* commit still counts as an escape, which is
    the truth the docstrings now state (they read `created_at`/`head_sha` before).
    """
    from datetime import datetime

    import duckdb

    conn = duckdb.connect(str(tmp_path / "esc.duckdb"))
    lake.ensure_schema(conn)
    try:
        conn.execute(
            "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                "shadow-run",
                "local",
                "base-aaa",
                "head-aaa",
                [],
                [],
                [],
                "coverage",
                None,
                None,
                datetime(2026, 1, 2),
            ],
        )
        conn.execute(
            "INSERT INTO runs (run_id, started_at, finished_at, stage) VALUES (?, ?, ?, ?)",
            ["later-run", datetime(2026, 1, 3), datetime(2026, 1, 3), "suite"],
        )
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?, ?, ?, ?)",
            ["later-run", "another-commit", "main", False],
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, signature)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                "later-run",
                "backend/tests/test_x.py::test_y",
                "backend/tests/test_x.py",
                "failed",
                "sig-1",
            ],
        )
        report = impact_numbers.escape_report(conn, persist=False)
    finally:
        conn.close()
    assert report["selections"] == 1, report
    assert (report["escaped"], report["pairs"]) == (1, 1), report


def test_escape_scoring_ignores_file_level_verify_rows(tmp_path: Path) -> None:
    """`escapes` scores the shadow selector's nodeid rows; a file-level gate row is not one."""
    from datetime import datetime

    import duckdb

    conn = duckdb.connect(str(tmp_path / "esc.duckdb"))
    lake.ensure_schema(conn)
    try:
        for run_id, mode, created in (
            ("verify-run", "verify-changed:selected", datetime(2026, 1, 1)),
            ("shadow-run", "coverage", datetime(2026, 1, 2)),
        ):
            conn.execute(
                "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    run_id,
                    "local",
                    "abc",
                    "def",
                    ["backend/tests/test_x.py"],
                    ["rule"],
                    [],
                    mode,
                    None,
                    None,
                    created,
                ],
            )
        report = impact_numbers.escape_report(conn, persist=False)
    finally:
        conn.close()
    assert report["selections"] == 1, report
