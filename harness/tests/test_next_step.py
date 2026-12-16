"""A red test ends with the command that answers "what now?".

The tools exist and nobody learns them: a lane spent six greps on a surface `make find` answers in
0.2 s. So the moment of failure — the one moment a lane is already reading this screen — carries one
line naming the next command, and only that moment: **not** on green and **not** on skip, because a
pointer that appears everywhere is a banner nobody reads.

The probe runs real pytest below the repository root (the pattern `test_hang_guard.py` set), so the
root conftest is the one under test and its hooks run as a lane's run would.
`TDTOBS_NEXT_STEP_LEDGER` points the previous-run record at a scratch file: this test must never
read or write the real one.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / ".cache" / "pytest-next-step-probe"

RED = "def test_red():\n    assert 1 + 1 == 3\n"
GREEN = "def test_green():\n    assert 1 + 1 == 2\n"
SKIP = "import pytest\n\ndef test_skipped():\n    pytest.skip('nothing to read')\n"


def _run(source: str, ledger: Path) -> subprocess.CompletedProcess[str]:
    """One probe run: the shipped ini, the root conftest, and a scratch failure ledger."""
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "test_probe.py").write_text(source)
    env = {
        **os.environ,
        "TDTOBS_TEST_TIMEOUT_SECONDS": "0",  # the alarm is another test's subject
        "TDTOBS_NEXT_STEP_LEDGER": str(ledger),
    }
    return subprocess.run(  # argv is ours, never a reader's
        [sys.executable, "-m", "pytest", "-q", "-p", "no:randomly", "test_probe.py"],
        cwd=PROBE,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _next_lines(output: str) -> list[str]:
    return [line for line in output.splitlines() if line.startswith("next:")]


def test_a_red_run_ends_with_exactly_one_next_line_naming_the_brief(tmp_path: Path) -> None:
    """The finding: the command answering "what is known about this file?" was three greps away."""
    result = _run(RED, tmp_path / "failed.txt")
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    lines = _next_lines(output)
    assert len(lines) == 1, f"one line, not {len(lines)}: {lines}\n{output}"
    assert "observe brief" in lines[0] and "test_probe.py" in lines[0], lines[0]


def test_a_green_run_prints_no_next_line(tmp_path: Path) -> None:
    """Nothing to do is nothing to say: the hint must cost a passing run zero lines."""
    result = _run(GREEN, tmp_path / "failed.txt")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _next_lines(result.stdout + result.stderr) == []


def test_a_skip_prints_no_next_line(tmp_path: Path) -> None:
    """A skip is a decision, not a failure: the brief would send a lane after nothing."""
    result = _run(SKIP, tmp_path / "failed.txt")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _next_lines(result.stdout + result.stderr) == []


def test_a_node_that_failed_a_previous_run_names_the_flake_hunt(tmp_path: Path) -> None:
    """Twice is a different answer: a node that failed before is hunted, not read about."""
    ledger = tmp_path / "failed.txt"
    first = _run(RED, ledger)
    assert len(_next_lines(first.stdout + first.stderr)) == 1, first.stdout + first.stderr
    second = _run(RED, ledger)
    lines = _next_lines(second.stdout + second.stderr)
    assert len(lines) == 1, lines
    assert "make flake-test" in lines[0] and "--files " in lines[0], lines[0]
    assert "test_probe.py::test_red" in lines[0], lines[0]
