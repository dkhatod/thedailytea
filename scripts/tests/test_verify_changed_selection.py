"""`make verify-changed` records what it selected, joined to the run it performed.

`selection_runs` was 0 while every lane ran `verify-changed`: only `observe affected --record`
wrote the table, and the gate that picks a selection never wrote one. The row is only useful
if it joins: `selection_runs.run_id` is the run row the gate's child just recorded in the
lake (`runs.run_id`), found through the guard's private copy of its own row
(`MEMGUARD_ROW_COPY`) and `lake_receipts.receipt_run_id`.

These tests drive the real chain: a real pytest through `scripts/tests_cmd.py` (which folds
the guard's receipt into the lake) for a selected run, and a real `scripts/memguard.sh` row for
a fallback run (nothing else folds it — the recorder must, or the join is impossible).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from harness.core.proc import run as proc_run  # pyrefly: ignore[missing-import]

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "harness" / "bin"
for entry in (str(TOOL_DIR), str(REPO / "scripts"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import tests_cmd  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402
from tdt_test_visibility import impact_numbers, lake  # noqa: E402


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


def _probe(tmp_path: Path) -> Path:
    path = tmp_path / "test_probe.py"
    path.write_text("def test_ok():\n    assert True\n")
    return path


class RealSelectedRun:
    """Emulates `make tests FILES=...` with the real `tests_cmd` chain under the given env."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "tests", argv
        files = " ".join(argv[2:]).removeprefix("FILES=").split()
        old = os.environ.copy()
        try:
            os.environ.clear()
            os.environ.update(kwargs.get("env") or old)
            code = tests_cmd.main(["--files", *files, "--mem", "1500", "--timeout", "120"])
        finally:
            os.environ.clear()
            os.environ.update(old)
        return subprocess.CompletedProcess(list(argv), code, stdout="", stderr="")


class RealFallbackRun:
    """Emulates `make verify-fast` as one guarded command: a real memguard receipt row."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "verify-fast", argv
        env = kwargs.get("env") or dict(os.environ)
        done = proc_run(
            ["sh", str(REPO / "scripts" / "memguard.sh"), "512", "30", "true"],
            cwd=REPO,
            env=env,
            timeout=60,
        )
        return subprocess.CompletedProcess(list(argv), done.code, stdout="", stderr="")


def _rows(sql: str, params: list[Any] | None = None) -> list[tuple[Any, ...]]:
    conn = lake.connect(read_only=True)
    try:
        return conn.execute(sql, params or []).fetchall()
    finally:
        conn.close()


def test_a_selected_run_records_a_joinable_selection_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = _probe(tmp_path)
    run = RealSelectedRun()
    selection = _selection(tests=(str(probe),))
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    assert code == 0, run.calls
    joined = _rows(
        "SELECT s.run_id, s.mode, s.selected_nodeids, s.reasons, s.changed_files,"
        " r.stage, r.run_id IS NOT NULL"
        " FROM selection_runs s JOIN runs r USING (run_id)"
    )
    assert len(joined) == 1, joined
    run_id, mode, nodeids, reasons, changed_files, stage, _present = joined[0]
    assert run_id.startswith("receipt-"), run_id
    assert stage == "receipt"
    assert mode == "verify-changed:selected"
    assert nodeids == [str(probe)]
    assert reasons == ["imports"] and len(reasons) == len(nodeids)
    assert changed_files == ["scripts/mod.py"]


def test_a_fallback_run_folds_its_receipt_and_records_the_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    run = RealFallbackRun()
    selection = _selection(tests=(), fallback="no importer: scripts/mod.py")
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    assert code == 0, run.calls
    joined = _rows(
        "SELECT s.mode, s.selected_nodeids, s.changed_files, r.stage"
        " FROM selection_runs s JOIN runs r USING (run_id)"
    )
    assert len(joined) == 1, joined
    mode, nodeids, changed_files, stage = joined[0]
    assert mode == "verify-changed:fallback"
    assert nodeids == []
    assert changed_files == ["scripts/mod.py"]
    assert stage == "receipt"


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
