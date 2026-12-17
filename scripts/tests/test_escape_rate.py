"""`make escape-rate` (`scripts/escape_rate.py`): the landing's escape rate over a temp lake.

The join the study asked for exists only when a landing records its shadow selection and runs the
full suite through `observe run land-suite` at the same clean sha. These tests fake that landing
in a temp lake: NOT MEASURED with no data, `judged — 0 not-selected failure pairs` for a green
truth run, `K of N not-selected failure pairs` with over-selection for a red one, and a partial
(non-`land-suite`) run at the same sha never judging a selection.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
TOOL_DIR = ROOT / "harness" / "bin"
for _path in (str(ROOT), str(SCRIPTS), str(TOOL_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import escape_rate  # noqa: E402  # pyrefly: ignore[missing-import]

HEAD = "a" * 40
BASE_SHA = "b" * 40
SELECTED = "scripts/tests/test_selected.py::test_selected"
ESCAPED = "scripts/tests/test_blind.py::test_escaped"


def _lake_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty writable lake under a temp home; returns the duckdb path."""
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home / "runs"))
    from tdt_test_visibility import lake

    lake.connect().close()
    return home / "visibility.duckdb"


def _connect(path: Path):
    import duckdb

    return duckdb.connect(str(path))


class _Seeded:
    """One recorded selection per call, inserted at a controllable time (newest last)."""

    def __init__(self, path: Path) -> None:
        self.conn = _connect(path)
        self.clock = datetime(2026, 12, 16, 12, 0, 0)
        self.count = 0

    def close(self) -> None:
        self.conn.close()

    def _next(self) -> datetime:
        self.count += 1
        return self.clock + timedelta(minutes=self.count - 1)

    def selection(
        self,
        *,
        run_id: str,
        pr: str = "42",
        head: str = HEAD,
        mode: str = "coverage",
        nodeids: list[str] | None = None,
    ) -> str:
        self.conn.execute(
            "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                run_id,
                pr,
                BASE_SHA,
                head,
                list(nodeids if nodeids is not None else [SELECTED]),
                ["direct"] * len(nodeids if nodeids is not None else [SELECTED]),
                ["scripts/tests/test_selected.py"],
                mode,
                None,
                None,
                self._next(),
            ],
        )
        return run_id

    def truth(
        self,
        *,
        run_id: str,
        head: str = HEAD,
        stage: str = "land-suite",
        verdict: str = "green",
        results: list[tuple[str, str, str | None]] | None = None,
        dirty: bool = False,
    ) -> None:
        when = self.clock + timedelta(hours=1)
        failed = sum(1 for _n, outcome, _s in (results or []) if outcome == "failed")
        self.conn.execute(
            "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                run_id,
                when,
                when,
                stage,
                0 if verdict == "green" else 1,
                verdict,
                sum(1 for _n, outcome, _s in (results or []) if outcome == "passed"),
                failed,
                0,
                0,
                "test-host",
            ],
        )
        self.conn.execute(
            "INSERT INTO git_snapshots VALUES (?, ?, ?, ?, ?, ?)",
            [run_id, head, "main", dirty, "landing", when],
        )
        for nodeid, outcome, signature in results or []:
            self.conn.execute(
                "INSERT INTO test_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    run_id,
                    nodeid,
                    nodeid.split("::")[0],
                    1,
                    outcome,
                    None,
                    signature,
                    1,
                    1,
                    1,
                    3,
                    3000,
                    1,
                    None,
                    None,
                ],
            )


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = escape_rate.main(list(argv))
    return code, capsys.readouterr().out


def test_escape_rate_prints_not_measured_and_exits_0_with_no_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "empty"
    monkeypatch.setenv("VISIBILITY_HOME", str(home / "runs"))
    code, out = _run(capsys)
    assert code == 0
    assert "NOT MEASURED" in out and "0 selections judged" in out
    assert "0 %" not in out, "absence must not read as a zero rate"

    code, out = _run(capsys, "--json")
    assert code == 0
    data = json.loads(out)
    assert data["last"] == 20 and data["landings"] == []
    assert (data["report"]["selections"], data["report"]["judged"]) == (0, 0)


def test_escape_rate_prints_not_measured_for_a_selection_with_no_truth_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(run_id="sel-1")
        # A partial stage at the same clean sha is NOT the landing's truth run.
        seeded.truth(
            run_id="partial-1",
            stage="verify",
            results=[(SELECTED, "passed", None)],
        )
    finally:
        seeded.close()
    code, out = _run(capsys)
    assert code == 0
    assert "NOT MEASURED" in out and "0 selections judged of 1 recorded" in out
    assert "landing pr=42 run=sel-1 NOT MEASURED" in out

    code, out = _run(capsys, "--json")
    assert code == 0
    data = json.loads(out)
    assert data["report"]["judged"] == 0 and data["report"]["selections"] == 1
    assert [row["run_id"] for row in data["landings"]] == ["sel-1"]
    assert data["landings"][0]["judged"] is False


def test_escape_rate_judges_a_green_truth_run_as_zero_escapes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(run_id="sel-green", pr="77")
        seeded.truth(run_id="landing-green", results=[(SELECTED, "passed", None)])
    finally:
        seeded.close()
    code, out = _run(capsys)
    assert code == 0
    assert (
        "escapes: judged — 0 not-selected failure pairs · 1 selection(s) judged"
        " · over-selection 1/1" in out
    ), out
    assert "landing pr=77 run=sel-green pairs=0 escaped=0" in out
    assert "over-selection 1/1" in out and "(1 truth run(s)" in out
    assert "NOT MEASURED" not in out


def test_escape_rate_names_an_escaped_failure_with_its_denominator_and_over_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(run_id="sel-red", pr="88")
        seeded.truth(
            run_id="landing-red",
            verdict="red",
            results=[
                (SELECTED, "passed", None),
                (ESCAPED, "failed", "sig-blind"),
            ],
        )
    finally:
        seeded.close()
    code, out = _run(capsys)
    assert code == 0
    assert out.count("escapes: 1/1 not-selected failure pairs (100.0 %)") == 1, out
    assert "excused 0 · pre-existing 0 · 1 selection(s) judged · over-selection 1/1" in out
    assert "landing pr=88 run=sel-red pairs=1 escaped=1 excused=0 pre-existing=0" in out


def test_escape_rate_last_window_and_json_and_from_lake_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(run_id="sel-old", pr="1")
        seeded.truth(run_id="landing-old", results=[(SELECTED, "passed", None)])
        seeded.selection(run_id="sel-new", pr="2")
        seeded.truth(run_id="landing-new", results=[(SELECTED, "passed", None)])
    finally:
        seeded.close()
    code, out = _run(capsys, "--last", "1")
    assert code == 0
    assert "last 1 selection(s)" in out
    assert "sel-new" in out and "sel-old" not in out

    code, out = _run(capsys, "--json")
    data = json.loads(out)
    assert data["last"] == 20
    assert data["report"]["selections"] == 2 and data["report"]["judged"] == 2
    assert [row["run_id"] for row in data["landings"]] == ["sel-new", "sel-old"]

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "elsewhere" / "runs"))
    code, out = _run(capsys, "--from", str(path))
    assert code == 0
    assert str(path) in out and "2 selection(s) judged" in out

    code, out = _run(capsys, "--from", str(tmp_path / "missing.duckdb"))
    assert code == 0 and "NOT MEASURED" in out

    code, out = _run(capsys, "--json", "--from", str(tmp_path / "missing.duckdb"))
    assert code == 0
    missing = json.loads(out)
    assert missing["landings"] == [] and missing["report"] is None
    assert "missing.duckdb" in missing["lake"]


def test_escape_rate_refuses_an_argument_it_cannot_honour(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert escape_rate.main(["--last", "0"]) == 2
    assert "positive whole number" in capsys.readouterr().out
    assert escape_rate.main(["--last", "many"]) == 2
    assert "positive whole number" in capsys.readouterr().out
    assert escape_rate.main(["--nope"]) == 2
    assert "unknown argument" in capsys.readouterr().out


def test_escape_rate_does_not_score_a_verify_changed_file_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A `verify-changed:*` row holds test files, not nodeids: it never joins the rate."""
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(
            run_id="sel-files",
            mode="verify-changed:selected",
            nodeids=["scripts/tests/test_selected.py"],
        )
        seeded.truth(
            run_id="landing-red",
            verdict="red",
            results=[(ESCAPED, "failed", "sig-blind")],
        )
    finally:
        seeded.close()
    code, out = _run(capsys)
    assert code == 0
    assert "0 selections judged" in out and "sel-files" not in out
    assert "escapes: NOT MEASURED" in out
