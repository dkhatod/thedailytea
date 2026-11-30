"""The per-test guard: a stuck test fails by name; a slow test is allowed to run.

The guard lives in the root `conftest.py`, so this probe runs real pytest in a scratch
directory below the repository root: that is how the conftest and the ini options the
suite uses are the ones under test. The short timeout is an internal probe value, not a
reader setting.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / ".cache" / "pytest-timeout-probe"


def _run(source: str) -> subprocess.CompletedProcess[str]:
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "test_probe.py").write_text(source)
    env = {**os.environ, "TDT_TEST_TIMEOUT_SECONDS": "1"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "test_probe.py"],
        cwd=PROBE,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_a_stuck_test_fails_and_names_itself() -> None:
    """A test that never returns is a failure with its node id, not a hung suite."""
    result = _run("import time\n\ndef test_stuck():\n    time.sleep(3)\n")
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "test_stuck" in output, output
    assert "timed out" in output.lower(), output


def test_a_slow_marked_test_is_allowed_to_run() -> None:
    """The slow marker is the explicit allowance: live-network work is not a fast gate."""
    result = _run(
        "import time\nimport pytest\n\n"
        "@pytest.mark.slow\n"
        "def test_slow():\n    time.sleep(1.2)\n"
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_fast_test_still_passes() -> None:
    """The guard does not change a normal test's result."""
    result = _run("def test_ok():\n    assert True\n")
    assert result.returncode == 0, result.stdout + result.stderr
