"""`make tests`: the exit code, the counts, the reason, the cap and the lake row.

Each test here is one of the five defects the lane command had (measured 14 Dec, three lanes):

    memguard.sh 8000 2400 uv run pytest <files> -q --deselect <one test> > /tmp/x.log 2>&1; \\
        grep -E "passed|failed" | tail -5

so each one fails if its half is reverted: the refusal names `--deselect` (drop it and a test is
skipped for an unrecorded reason), the counts come from pytest's own buckets (drop the runner and
a collection error prints nothing), and the exit code is the child's (wrap it in a pipe and a red
suite reads green). The three integration tests run a real pytest on a file in `tmp_path`: the
point of this tool is the *end* of a real command, and a fake runner would prove the summary line
and nothing about the command it summarises.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import tests_cmd  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The five counts, in the order the summary line prints them, as pytest reported them.
COUNTS = {
    "collected": 64,
    "passed": 62,
    "failed": 0,
    "error": 0,
    "deselected": 2,
    "skipped": 0,
    "xfail": 0,
    "exit": 0,
}


def test_a_deselect_with_no_why_is_refused_and_the_refusal_names_the_flag() -> None:
    """A test skipped for an unrecorded reason is a suite that lies about what it checked."""
    said = tests_cmd.refusal(["a.py"], ["a.py::test_x"], "")

    assert said is not None
    assert "--deselect" in said and "WHY" in said
    assert "make tests FILES=" in said, "a refusal has to say the command that would work"


def test_a_deselect_with_a_reason_is_allowed() -> None:
    """The rule is the *reason*, not the flag: a lane with a ticket is not blocked."""
    assert tests_cmd.refusal(["a.py"], ["a.py::test_x"], "flaky under load, #138") is None


def test_no_files_is_a_usage_error_naming_the_target() -> None:
    said = tests_cmd.refusal([], [], "anything")
    assert said is not None and "make tests FILES=" in said


def test_the_summary_line_is_one_line_with_five_counts_seconds_peak_and_exit() -> None:
    line = tests_cmd.summary_line(COUNTS, seconds=41, peak_mb=604, code=0)

    assert line == (
        "tests: 62 passed, 0 failed, 0 error, 2 deselected, 0 skipped · 41 s · peak 604 MB · exit 0"
    )


def test_counts_the_runner_never_wrote_read_as_not_recorded_never_as_zero() -> None:
    """A zero that means "nothing was measured" is read as "nothing failed" -- the whole defect."""
    line = tests_cmd.summary_line(None, seconds=None, peak_mb=None, code=137)

    assert "counts not recorded" in line
    assert "0 passed" not in line
    assert "peak not measured" in line and "s not measured" in line
    assert line.endswith("exit 137")


def test_a_deselect_line_carries_the_reason_it_ran_with() -> None:
    lines = tests_cmd.deselect_lines(["b.py::test_x"], "flaky under load, #138")
    assert lines == ['   deselect b.py::test_x — WHY="flaky under load, #138"']


def test_a_cap_with_no_recorded_peak_says_it_was_guessed(tmp_path: Path) -> None:
    """The brief's fourth defect: the cap was guessed and nobody said so."""
    memory = tmp_path / "memory.jsonl"
    line = tests_cmd.cap_line(["a.py", "b.py"], 4000, memory=memory)

    assert "guessed" in line
    assert "no recorded peak for 2 of 2 file(s)" in line
    assert "make cost CMD=" in line, "a guess names the command that would price it"


def a_memory_lake(path: Path, rows: dict[str, int]) -> Path:
    """The profiler's own row shape (`mem_profile.Row`), so `cost` reads it without a second one."""
    path.write_text(
        "".join(
            json.dumps(
                {
                    "file": name,
                    "peak_mb": peak,
                    "seconds": 1.0,
                    "exit": 0,
                    "commit": "deadbeef",
                    "ts": "2026-12-14T00:00:00Z",
                }
            )
            + "\n"
            for name, peak in rows.items()
        )
    )
    return path


def test_a_priced_cap_names_the_heaviest_recorded_peak(tmp_path: Path) -> None:
    memory = a_memory_lake(tmp_path / "memory.jsonl", {"a.py": 604, "b.py": 120})

    line = tests_cmd.cap_line(["a.py", "b.py"], 4000, memory=memory)

    assert "guessed" not in line
    assert "heaviest recorded 604 MB" in line


def test_a_cap_below_a_recorded_peak_says_it_would_kill_the_run(tmp_path: Path) -> None:
    """Raising the limit to hide a kill is the move this line exists to make visible."""
    memory = a_memory_lake(tmp_path / "memory.jsonl", {"a.py": 3000})

    line = tests_cmd.cap_line(["a.py"], 2000, memory=memory)

    assert "would kill this run" in line and "3000 MB" in line


def a_test_file(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "test_probe.py"
    path.write_text(body)
    return path


def test_a_green_selection_prints_one_line_and_folds_a_receipt_into_the_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The whole chain: real pytest, the guard's row, the lake. Reverting the fold loses the row."""
    runs = tmp_path / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    probe = a_test_file(tmp_path, "def test_ok():\n    assert True\n")

    code = tests_cmd.main(["--files", str(probe), "--mem", "1500", "--timeout", "120"])

    out = capsys.readouterr().out.splitlines()
    assert code == 0
    assert out[0].startswith("tests: 1 passed, 0 failed, 0 error, 0 deselected, 0 skipped"), out
    assert out[0].endswith("· exit 0"), out
    assert any("cap 1500 MB guessed" in line for line in out), out
    assert any("receipt(s) folded in" in line for line in out), out
    assert (runs / "receipts.jsonl").is_file()  # the guard writes the row at the runs root
    assert "1 receipt(s) folded in" in out[-1], out


def test_a_failing_selection_exits_one_and_the_line_counts_the_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The first defect: the old shape's status was `tail`'s, so this run read green."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = a_test_file(tmp_path, "def test_bad():\n    assert False\n")

    code = tests_cmd.main(["--files", str(probe), "--mem", "1500", "--timeout", "120"])

    captured = capsys.readouterr()
    out = captured.out.splitlines()
    assert code == 1, out
    assert out[0].startswith("tests: 0 passed, 1 failed"), out
    assert out[0].endswith("· exit 1"), out
    # `make` collapses every failed recipe to 2, so the child's own code is printed on stderr.
    assert "tests: exit 1 (the child's own" in captured.err


def test_a_collection_error_is_a_number_not_silence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The second defect: `grep -E "passed|failed"` printed nothing for `1 error`."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = a_test_file(tmp_path, "def test_broken(:\n    pass\n")

    code = tests_cmd.main(["--files", str(probe), "--mem", "1500", "--timeout", "120"])

    out = capsys.readouterr().out.splitlines()
    # pytest exits 2 for an interrupted collection, and that code is the child's, not ours.
    assert code == 2, out
    assert " 1 error," in out[0], out
    assert out[0].endswith("· exit 2"), out


def test_the_deselect_line_appears_only_with_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = a_test_file(tmp_path, "def test_ok():\n    assert True\ndef test_skip():\n    pass\n")

    code = tests_cmd.main(
        [
            "--files",
            str(probe),
            "--deselect",
            "test_probe.py::test_skip",
            "--why",
            "flaky under load, #138",
            f"--args=--rootdir={tmp_path}",
            "--mem",
            "1500",
            "--timeout",
            "120",
        ]
    )

    out = capsys.readouterr().out.splitlines()
    assert code == 0, out
    assert " 1 passed," in out[0] and " 1 deselected," in out[0], out
    assert out[1] == '   deselect test_probe.py::test_skip — WHY="flaky under load, #138"', out


def test_an_unexplained_deselect_refuses_before_anything_runs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = tests_cmd.main(
        ["--files", "harness/tests/test_gate.py", "--deselect", "harness/tests/test_gate.py::x"]
    )

    assert code == 2
    assert "--deselect" in capsys.readouterr().err


# --- a `--deselect` that matched nothing is not a deselect -------------------------------------
#
# Measured on pytest 8.4 (14 Dec): `--deselect /tmp/x/test_pair.py::test_skip` from a rootdir
# elsewhere matches no nodeid, pytest ignores it **silently**, both tests run, and a counter that
# reads its own flags prints `1 deselected`. That is the fifth defect rebuilt inside the fix: the
# summary line has to carry pytest's own number, and a flag that did nothing has to say so.


def counts_from_runner(path: Path, tmp_path: Path, *flags: str) -> dict[str, int]:
    """Run the counts runner on one file and return what it wrote, through the real pytest."""
    written = tmp_path / "counts.json"
    # A fixed argv of this interpreter and one of our own files: the flags are the test's own.
    done = proc_run(
        [sys.executable, "scripts/pytest_counts.py", str(path), "-q", *flags],
        cwd=REPO,
        env={**os.environ, "TDTOBS_PYTEST_COUNTS": str(written)},
        timeout=120,
    )
    assert done.code == 0, done.output
    return json.loads(written.read_text())


def test_the_runner_counts_what_pytest_deselected_not_what_the_flag_asked(
    tmp_path: Path,
) -> None:
    """A nodeid pytest matches deselects one test; one it cannot match deselects none.

    `--rootdir` is what makes the nodeid match without a repo file: pytest computes node ids
    against its rootdir, so `test_pair.py::test_skip` matches there and nothing matches when the
    rootdir is the repository and the file lives in a temp dir.
    """
    probe = tmp_path / "test_pair.py"
    probe.write_text("def test_ok():\n    assert True\ndef test_skip():\n    pass\n")

    matched = counts_from_runner(
        probe, tmp_path, "--rootdir", str(tmp_path), "--deselect", "test_pair.py::test_skip"
    )
    ignored = counts_from_runner(probe, tmp_path, "--deselect", f"{probe}::test_skip")

    assert (matched["passed"], matched["deselected"]) == (1, 1), matched
    assert (ignored["passed"], ignored["deselected"]) == (2, 0), ignored
    assert ignored["deselect_flags"] == 1, "one flag was given, and it matched nothing"


def test_a_deselect_that_matched_nothing_says_so_on_the_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence here is a lane believing it skipped a test that actually ran."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    probe = tmp_path / "test_pair.py"
    probe.write_text("def test_ok():\n    assert True\ndef test_skip():\n    pass\n")

    code = tests_cmd.main(
        [
            "--files",
            str(probe),
            "--deselect",
            f"{probe}::test_skip",
            "--why",
            "flaky under load, #138",
            "--mem",
            "1500",
            "--timeout",
            "120",
        ]
    )

    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert code == 0, lines
    assert " 2 passed," in lines[0] and " 0 deselected," in lines[0], lines
    assert any("matched nothing" in line and "--deselect" in line for line in lines), lines


# --- the selected path is parallel at the profile clamp -------------------------------------------
#
# `make tests FILES=…` (the selected path of `make verify-changed`) ran pytest serially while
# `make land-suite` was already parallel: a 28-file selection cost 249.5 s and a 254-file selection
# hit the guard's 600 s timebox. More than one selected file now carries the shared worker flags
# (`land_check.worker_flags` at `land_check.clamped_workers()`): 2 workers on `laptop-shared`, 4 on
# `laptop-solo`, `-n auto` on `ci`. One file is one process already and pays no xdist startup.


def _three_probe_files(tmp_path: Path) -> list[Path]:
    files = []
    for name in ("a", "b", "c"):
        path = tmp_path / f"test_{name}.py"
        path.write_text(
            f"def test_{name}_1():\n    assert True\n\ndef test_{name}_2():\n    assert True\n"
        )
        files.append(path)
    return files


def test_a_multi_file_selection_carries_the_shared_worker_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    argv = tests_cmd.child(["a.py", "b.py"], [])
    assert argv[argv.index("-n") + 1] == "2"
    assert argv[argv.index("--dist") + 1] == "loadfile"
    assert argv[argv.index("-p") + 1] == "no:randomly"


def test_a_single_file_selection_stays_serial(monkeypatch: pytest.MonkeyPatch) -> None:
    """A one-file run is one process; xdist's worker spawn would only add startup."""
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    argv = tests_cmd.child(["a.py"], [])
    assert "-n" not in argv and "--dist" not in argv and "no:randomly" not in argv


def test_the_parallel_width_follows_the_profile_rung(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    argv = tests_cmd.child(["a.py", "b.py"], [])
    assert argv[argv.index("-n") + 1] == "4"
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    argv = tests_cmd.child(["a.py", "b.py"], [])
    assert argv[argv.index("-n") + 1] == "auto", "ci names no width: no clamp"


def test_a_malformed_worker_knob_refuses_before_anything_runs(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LAND_SUITE_WORKERS", "two")
    code = tests_cmd.main(["--files", "a.py b.py"])
    assert code == 2
    assert "LAND_SUITE_WORKERS" in capsys.readouterr().err


def _counts_for(files: list[Path], tmp_path: Path, flags: list[str], name: str) -> dict[str, int]:
    written = tmp_path / f"{name}.json"
    done = proc_run(
        [sys.executable, "scripts/pytest_counts.py", *[str(one) for one in files], "-q", *flags],
        cwd=REPO,
        env={**os.environ, "TDTOBS_PYTEST_COUNTS": str(written)},
        timeout=120,
    )
    assert done.code == 0, done.output
    return json.loads(written.read_text(encoding="utf-8"))


def test_xdist_counts_match_serial_counts_on_a_three_file_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The counts runner reads pytest's own buckets; xdist must not change any of them."""
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    files = _three_probe_files(tmp_path)
    serial = _counts_for(files, tmp_path, [], "counts-serial")
    argv = tests_cmd.child([str(one) for one in files], [])
    flags = argv[argv.index("-n") :]
    assert flags == ["-n", "2", "--dist", "loadfile", "-p", "no:randomly"], argv
    parallel = _counts_for(files, tmp_path, flags, "counts-parallel")

    assert parallel == serial
    assert (parallel["collected"], parallel["passed"], parallel["failed"]) == (6, 6, 0)


def test_an_observed_parallel_selection_still_records_one_test_bearing_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`observe run` wraps the whole xdist child: one run, six per-test rows."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    monkeypatch.setenv("TDTOBS_TESTS_OBSERVE", "verify-changed")
    files = _three_probe_files(tmp_path)

    code = tests_cmd.main(
        ["--files", " ".join(str(one) for one in files), "--mem", "1500", "--timeout", "180"]
    )

    lines = capsys.readouterr().out.splitlines()
    assert code == 0, lines
    assert lines[0].startswith("tests: 6 passed, 0 failed"), lines

    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # noqa: PLC0415  # pyrefly: ignore[missing-import]

    conn = lake.connect(read_only=True)
    try:
        rows = conn.execute(
            "SELECT r.run_id,"
            " (SELECT count(*) FROM test_results tr WHERE tr.run_id = r.run_id)"
            " FROM runs r WHERE r.stage = 'verify-changed'"
        ).fetchall()
    finally:
        conn.close()
    assert len(rows) == 1, rows
    assert rows[0][1] == 6, rows
