"""The selected path (`make tests FILES=…`) is parallel at the profile clamp.

`make tests` ran pytest serially while `make land-suite` was already parallel: a 28-file
selection cost 249.5 s and a 254-file selection hit the guard's 600 s timebox. More than one
selected file now carries the shared `land_check.worker_flags` at `land_check.clamped_workers()`
(`-n 3` laptop-shared, `-n 4` laptop-solo, `-n auto` on `ci`); one file stays serial and pays no
xdist startup. Counts come from the same `scripts/pytest_counts.py` runner and must not move;
`observe run` must still record one test-bearing run with per-test rows.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import land_suite_config  # noqa: E402  # pyrefly: ignore[missing-import]
import tests_cmd  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]


@pytest.fixture(autouse=True)
def _clean_worker_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)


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
    assert argv[argv.index("-n") + 1] == "3"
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
    monkeypatch.setattr(land_suite_config, "nproc", lambda: 4)
    argv = tests_cmd.child(["a.py", "b.py"], [])
    assert argv[argv.index("-n") + 1] == "4", "ci auto resolves logical cores, not xdist physical"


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
    assert flags == ["-n", "3", "--dist", "loadfile", "-p", "no:randomly"], argv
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
    assert "xdist -n 3 on" in lines[0], lines

    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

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
