"""The lake write path behind a recorded selection: retries, telemetry, and escape scoring.

`verify_selection._with_lake_write` bounds the retry on DuckDB's single-writer lock and lets a
real lake failure surface on the first attempt; `selector.compute_escapes` scores the shadow
selector's nodeid-level rows against later runs, joined on `created_at` only.
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
import types
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
for entry in (str(REPO / "scripts"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402
from tools.test_visibility import (  # noqa: E402
    impact_numbers,
    lake,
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


def _rows(sql: str, params: list[Any] | None = None) -> list[tuple[Any, ...]]:
    conn = lake.connect(read_only=True)
    try:
        return conn.execute(sql, params or []).fetchall()
    finally:
        conn.close()


class FakeRunner:
    """A runner that performs nothing: the observed run never starts, so no run id exists."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")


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
from tools.test_visibility import verify_selection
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
    code = _CONCURRENT_CHILD.format(tool=str(REPO), repo=str(REPO))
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


def test_obligation_witness_reasons_and_matched_paths_land_in_selection_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools.test_visibility import obligations

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    entry = obligations.Entry(
        id="docs-static",
        lane="docs-static",
        claim="Docs keep their guard witnesses.",
        applies_to=("docs/**",),
        tests=("scripts/tests/test_mod.py",),
        checks=(),
        owner="scripts/check_doc_citations.py",
        why="Docs need their citation guards.",
    )
    evaluation = obligations.evaluate(obligations.Manifest((entry,)), ["docs/a.md"])
    selection = obligations.apply(_selection(), evaluation, "pytest")
    run_id = verify_selection.record(
        selection, tmp_path / "missing.json", mode="verify-changed:selected", root=REPO
    )
    rows = _rows(
        "SELECT selected_nodeids, reasons, changed_files FROM selection_runs WHERE run_id = ?",
        [run_id],
    )
    assert rows == [
        (
            ["scripts/tests/test_mod.py"],
            ["imports; obligation:docs-static"],
            ["docs/a.md", "scripts/mod.py"],
        )
    ]


def test_escape_scoring_joins_the_truth_run_at_the_selections_sha_not_a_later_commit(
    tmp_path: Path,
) -> None:
    """The join is the clean `land-suite` truth run at `head_sha` (escape-at-landing-pass3).

    A later run on a *different* commit is not a truth run for this selection: the selection is
    recorded but unjudged, so its failure is never counted as an escape (the created_at-only join
    this test once stated was superseded by the same-sha truth run and its clean snapshot rule).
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
    assert (report["judged"], report["pairs"]) == (0, 0), report


def test_escape_scoring_scores_file_level_verify_rows(tmp_path: Path) -> None:
    """`escapes` scores both the nodeid shadow row and the file-level gate row."""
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
    assert report["selections"] == 2 and report["by_policy"]["file"]["selections"] == 1, report
