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

import os
import shutil
import subprocess
import sys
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
from tdt_test_visibility import impact_numbers, lake, reports  # noqa: E402


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def _selection(**overrides: object) -> Selection:
    base: dict[str, object] = {
        "base": "HEAD",
        "changed": ("scripts/mod.py",),
        "tests": ("scripts/tests/test_mod.py",),
        "universe": 700,
        "importers": 1,
        "rule": "imports",
    }
    base.update(overrides)
    return Selection(**base)  # type: ignore[arg-type]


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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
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
    run = FakeRunner()
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: _selection(),
    )
    assert code == 0, run.calls
    recorded = _rows("SELECT run_id, mode FROM selection_runs")
    assert len(recorded) == 1, recorded
    run_id, mode = recorded[0]
    assert run_id.startswith("sel-"), run_id
    assert mode == "verify-changed:selected"
    assert _rows("SELECT 1 FROM runs WHERE run_id = ?", [run_id]) == [], "no fabricated run"
    md = _report_md(tmp_path)
    row = _report_row(md, run_id)
    assert row["status"] == "not measured"
    assert row["selected_ms"] == "" and row["suite_ms"] == ""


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
