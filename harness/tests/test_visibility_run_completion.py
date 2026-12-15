"""Did this run reach its own end? One predicate, three recorded shapes, two consumers.

The payloads below are copied verbatim from the receipt that published a SIGTERM'd
run as a complete coverage run: `20261215T064757-1bd0584a41` (exit 143, 2794/6286) and
its neighbour `20261215T064009-e65e91bb9f` (a hard kill: no ``run.exit``, last event a
heartbeat, 2748/6286). The third shape is a green run, which writes no ``progress.txt``.

Why three shapes and not one: the fix must not be "did the run write ``stage.end``".
The killed 064757 run *did* write ``stage.end`` on its way out; the killed 064009 run
wrote neither ``stage.end`` nor ``run.exit``; and a green 2-second run writes no
``progress.txt``. ``stage.end`` is neither necessary nor sufficient, so each shape gets
its own red case.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility import lake, run_completion  # noqa: E402
from tdt_test_visibility.coverage_collect import ingest_coverage_data  # noqa: E402

SOURCE = "backend/app/main.py"

KILLED = "20261215T064757-1bd0584a41"
HARD_KILL = "20261215T064009-e65e91bb9f"

# ``run.exit`` payloads, verbatim from the two real run dirs and one green run.
KILLED_EXIT = {
    "exit": 143,
    "killer": {"elapsed_s": 432.9, "exit": 143, "peak_mb": 243, "termination": "exit"},
    "termination": "SIGTERM",
    "wall_ms": 432904,
}
GREEN_EXIT = {
    "exit": 0,
    "killer": {"elapsed_s": 2.0, "exit": 0, "peak_mb": 246, "termination": "exit"},
    "termination": None,
    "wall_ms": 2031,
}
# ``progress.txt`` last lines, verbatim (the kill marker is written by the killer).
KILLED_PROGRESS = (
    "[progress 421s] w12 call backend/tests/test_curated_dev_review_corpus.py::"
    "test_a_real_day_is_a_bundle_of_its_own_kind[room-wire-2026-12-02] 2794/6286 done 18 workers"
    " <- killed: SIGTERM\n"
)
HARD_KILL_PROGRESS = (
    "[progress 392s] w14 call backend/tests/test_curated_boxes_corpus.py::"
    "test_a_real_day_draws_nothing_past_the_paper[live-2026-11-28-a4] 2748/6286 done 18 workers\n"
)


class _FakeData:
    def __init__(self, per_file: dict) -> None:
        self._per_file = per_file

    def measured_files(self):
        return list(self._per_file)

    def contexts_by_lineno(self, filename: str):
        return {line: {"t::one"} for line in self._per_file[filename]}


class _FakeCoverage:
    def __init__(self, data_file: str) -> None:
        self._data = json.loads(Path(data_file).read_text(encoding="utf-8"))

    def load(self) -> None:
        return None

    def get_data(self) -> _FakeData:
        return _FakeData(self._data)


class _FakeModule:
    Coverage = _FakeCoverage


def _event(kind: str, payload: dict, seq: int) -> dict:
    return {"kind": kind, "payload": payload, "local_sequence": seq, "run": "x", "stage": "t"}


def _run_dir(
    base: Path,
    run_id: str,
    *,
    tail: list[dict],
    progress: str | None = None,
    collected: int = 3,
    observed: bool = True,
) -> Path:
    """One run dir with the manifest, worker file and event tail a real one carries."""
    run_dir = base / run_id
    (run_dir / "coverage").mkdir(parents=True)
    manifest = {
        "schema": 1,
        "run": run_id,
        "stage": "test-visible",
        "is_pytest": True,
        "runner": "pytest",
        "selection_ids": [f"t::n{index}" for index in range(collected)],
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    events = [_event("run.begin", {}, 1), _event("stage.begin", {}, 2), *tail] if observed else tail
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    if progress is not None:
        (run_dir / "progress.txt").write_text(progress, encoding="utf-8")
    (run_dir / "coverage" / "data-gw0").write_text(json.dumps({SOURCE: [1, 2]}), encoding="utf-8")
    return run_dir


def killed_run(base: Path, run_id: str = KILLED) -> Path:
    """064757: the kill on the way out writes ``stage.end`` AND a signalled ``run.exit``."""
    return _run_dir(
        base,
        run_id,
        tail=[
            _event("stage.end", {"exit": 143, "wall_ms": 432904}, 3),
            _event("run.exit", KILLED_EXIT, 4),
            _event("run.end", {"exit": 143}, 5),
        ],
        progress=KILLED_PROGRESS,
    )


def hard_kill_run(base: Path, run_id: str = HARD_KILL) -> Path:
    """064009: no ``stage.end``, no ``run.exit``; the last thing written is a heartbeat."""
    return _run_dir(base, run_id, tail=[_event("heartbeat", {}, 3)], progress=HARD_KILL_PROGRESS)


def green_run(base: Path, run_id: str = "20261215T065519-ebc174c268") -> Path:
    """A finished run: ``termination`` null, no ``progress.txt`` at all."""
    return _run_dir(base, run_id, tail=[_event("run.exit", GREEN_EXIT, 3)])


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runs = tmp_path / "runs"
    runs.mkdir()
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return runs


# --------------------------------------------------------------------------
# The predicate: one answer per recorded shape
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shape", "state", "executed", "collected", "stop"),
    [
        (killed_run, "killed", 2794, 6286, "SIGTERM"),
        (hard_kill_run, "unknown", 2748, 6286, None),
        (green_run, "complete", None, 3, None),
    ],
    ids=["sigterm-after-stage-end", "hard-kill-no-run-exit", "green-no-progress"],
)
def test_run_end_answers_each_recorded_shape(
    tmp_path: Path, shape, state: str, executed, collected, stop
) -> None:
    end = run_completion.run_end(shape(tmp_path))
    assert (end.state, end.executed, end.collected, end.stop) == (state, executed, collected, stop)


def test_run_end_tail_read_is_bounded(tmp_path: Path, monkeypatch) -> None:
    """The nightly path never parses a 92 MB ``events.jsonl``: the bound is in the code."""
    run_dir = killed_run(tmp_path)
    (run_dir / "events.jsonl").write_text(
        json.dumps(_event("run.begin", {}, 0))
        + "\n"
        + (json.dumps(_event("heartbeat", {}, 1)) + "\n") * 4000
        + json.dumps(_event("run.exit", KILLED_EXIT, 9000))
        + "\n",
        encoding="utf-8",
    )
    seen: list[int] = []
    original = run_completion._read_tail

    def spy(path: Path, size: int = run_completion.TAIL_BYTES) -> str:
        seen.append(size)
        return original(path, size)

    monkeypatch.setattr(run_completion, "_read_tail", spy)
    end = run_completion.run_end(run_dir)
    assert end.state == "killed"
    assert (run_dir / "events.jsonl").stat().st_size > run_completion.TAIL_BYTES
    assert seen and max(seen) <= run_completion.TAIL_BYTES


def test_unobserved_dir_is_not_refused(tmp_path: Path) -> None:
    """A plugin-only pytest run writes events but never ``run.begin``: nothing to contradict.

    The three collection tests in ``test_visibility_coverage`` run pytest directly with the
    plugin and have no observer; their dirs must keep ingesting, or this lane would refuse
    every coverage unit fixture in the repo.
    """
    run_dir = _run_dir(
        tmp_path, "plugin-only", tail=[_event("stage.exit", {"pytest_exit": 0}, 3)], observed=False
    )
    end = run_completion.run_end(run_dir)
    assert (end.state, end.measured) == ("unobserved", True)
    assert end.describe("plugin-only") == ""


def test_real_receipt_is_killed_and_prints_its_numbers(tmp_path: Path) -> None:
    """The receipt itself, read-only: the run that was published ok was SIGTERM'd."""
    receipt = Path("/Users/dkat/Documents/cs/tea-pgstack/.cache/tdt-visibility/runs") / KILLED
    if not (receipt / "events.jsonl").is_file():
        pytest.skip("the signal-bearing receipt is not on this machine")
    end = run_completion.run_end(receipt)
    assert end == run_completion.RunEnd("killed", 2794, 6286, "SIGTERM")
    assert end.describe(KILLED) == (
        f"NOT MEASURED: coverage for {KILLED} — 2794/6286 executed before SIGTERM"
    )


# --------------------------------------------------------------------------
# The ingest: a run that never reached its end is not ok, and says why
# --------------------------------------------------------------------------


def test_ingest_publishes_a_killed_run_as_not_measured(tmp_path: Path) -> None:
    """RED at HEAD: ``ok`` was "some worker files parsed", so a SIGTERM'd run was true."""
    conn = lake.connect()
    try:
        summary = ingest_coverage_data(
            conn, killed_run(tmp_path), KILLED, repo_root=ROOT, module=_FakeModule()
        )
        assert summary["ok"] is False
        assert summary["finished"] is False
        assert (summary["executed"], summary["collected"]) == (2794, 6286)
        assert summary["reason"] == (
            f"NOT MEASURED: coverage for {KILLED} — 2794/6286 executed before SIGTERM"
        )
        stored = conn.execute("SELECT ok FROM coverage_runs WHERE run_id = ?", [KILLED]).fetchone()
        assert stored[0] is False
    finally:
        conn.close()


def test_ingest_publishes_a_hard_kill_as_not_measured(tmp_path: Path) -> None:
    conn = lake.connect()
    try:
        summary = ingest_coverage_data(
            conn, hard_kill_run(tmp_path), HARD_KILL, repo_root=ROOT, module=_FakeModule()
        )
        assert summary["ok"] is False
        assert summary["reason"] == (
            f"NOT MEASURED: coverage for {HARD_KILL} — 2748/6286 executed, no run.exit recorded"
        )
    finally:
        conn.close()


def test_ingest_of_an_unobserved_dir_keeps_its_ok(tmp_path: Path) -> None:
    run_dir = _run_dir(
        tmp_path, "plugin-only", tail=[_event("stage.exit", {"pytest_exit": 0}, 3)], observed=False
    )
    conn = lake.connect()
    try:
        summary = ingest_coverage_data(
            conn, run_dir, "plugin-only", repo_root=ROOT, module=_FakeModule()
        )
        assert summary["ok"] is True
        assert (summary["state"], summary["finished"]) == ("unobserved", False)
        assert summary["reason"] == ""
    finally:
        conn.close()


def test_ingest_keeps_a_finished_red_run_ok(tmp_path: Path) -> None:
    """A run that ended itself with a failing test is COMPLETE: exit != 0 is not a kill."""
    run_dir = _run_dir(
        tmp_path, "red-run", tail=[_event("run.exit", {"exit": 1, "termination": None}, 3)]
    )
    conn = lake.connect()
    try:
        summary = ingest_coverage_data(
            conn, run_dir, "red-run", repo_root=ROOT, module=_FakeModule()
        )
        assert summary["ok"] is True
        assert summary["reason"] == ""
    finally:
        conn.close()


# --------------------------------------------------------------------------
# The consumer: pick the newest complete run and name both
# --------------------------------------------------------------------------


def _ingest(home: Path, run_dir: Path, run_id: str) -> None:
    conn = lake.connect()
    try:
        ingest_coverage_data(conn, run_dir, run_id, repo_root=ROOT, module=_FakeModule())
    finally:
        conn.close()


def test_consumer_skips_a_partial_run_and_names_both(tmp_path: Path, home: Path) -> None:
    older, newer = "20261215T064009-e65e91bb9f", "20261215T064757-1bd0584a41"
    _ingest(home, green_run(home, older), older)
    _ingest(home, killed_run(home, newer), newer)
    conn = lake.connect()
    try:
        pick = run_completion.latest_complete_coverage_run(conn)
    finally:
        conn.close()
    assert pick.run_id == older, "the newest coverage row is a killed run and must be skipped"
    assert pick.note == (f"run {older} (complete) · skipped {newer} (killed: SIGTERM, 2794/6286)")


def test_consumer_with_only_partial_runs_falls_back_and_says_so(tmp_path: Path, home: Path) -> None:
    _ingest(home, killed_run(home), KILLED)
    conn = lake.connect()
    try:
        pick = run_completion.latest_complete_coverage_run(conn)
    finally:
        conn.close()
    assert pick.run_id is None
    assert pick.note == (
        f"no complete coverage run · skipped {KILLED} (killed: SIGTERM, 2794/6286)"
    )


def test_consumer_ignores_a_run_dir_it_cannot_read(tmp_path: Path, home: Path) -> None:
    """No run dir means no disagreement, never a refusal: old lakes keep working."""
    conn = lake.connect()
    try:
        ingest_coverage_data(
            conn, green_run(tmp_path), "green", repo_root=ROOT, module=_FakeModule()
        )
        conn.execute("DELETE FROM test_coverage WHERE run_id = 'green'")
        pick = run_completion.latest_complete_coverage_run(conn)
    finally:
        conn.close()
    assert pick.run_id == "green"
    assert pick.note == "run green (complete)"


def test_source_line_names_the_run_and_why(home: Path) -> None:
    selection = SimpleNamespace(
        mode="coverage",
        stats={
            "stale_coverage": False,
            "coverage_usable": True,
            "coverage_note": f"run {KILLED} (complete)",
        },
    )
    line = run_completion.source_line(Path("/lake/visibility.duckdb"), selection)
    assert line == (
        f"_Source: /lake/visibility.duckdb — mode=coverage stale=false coverage_usable=true"
        f" · run {KILLED} (complete)."
    )
    assert "\n" not in line


# --------------------------------------------------------------------------
# The lake's history: counted, never rewritten
# --------------------------------------------------------------------------


def test_stale_ok_runs_counts_stored_ok_rows_that_disagree(tmp_path: Path, home: Path) -> None:
    _ingest(home, killed_run(home), KILLED)
    _ingest(home, green_run(home), "green")
    conn = lake.connect()
    try:
        # The historical lie as it sits in every lake ingested before this fix.
        conn.execute("UPDATE coverage_runs SET ok = true")
        stale = run_completion.stale_ok_runs(conn)
        line = run_completion.stale_ok_line(conn)
    finally:
        conn.close()
    assert [run_id for run_id, _end in stale] == [KILLED]
    assert stale[0][1].state == "killed"
    assert "1 stale ok run(s) of 2" in line
    assert "SELECT run_id FROM coverage_runs WHERE ok" in line


def test_stale_ok_line_says_zero_when_the_lake_is_honest(tmp_path: Path, home: Path) -> None:
    _ingest(home, green_run(home), "green")
    conn = lake.connect()
    try:
        assert "0 stale ok run(s) of 1" in run_completion.stale_ok_line(conn)
    finally:
        conn.close()
