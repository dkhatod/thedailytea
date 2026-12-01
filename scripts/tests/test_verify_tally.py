"""The tally's own instrument: a hanging file costs its line, and a run keeps its artefacts apart.

Measured 1 Dec 2026: one cold real-day file ran twenty minutes past the point where the tally's
parent was killed, left no JUnit, and made the TOTAL wrong by omission. These are the two rules
that came out of it: a timeout that says `KILLED` and kills the whole process group, and a
directory per run so a total can be read back without guessing which files are this run's.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]


def test_a_child_that_overruns_is_killed_with_its_whole_group() -> None:
    """`uv run` is a wrapper: killing it alone leaves pytest working on."""
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5
    )
    assert killed is True
    assert code != 0


def test_a_child_that_finishes_is_not_called_killed() -> None:
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "raise SystemExit(0)"], timeout=30
    )
    assert (code, killed) == (0, False)


def test_a_failed_child_is_reported_as_failed_not_killed() -> None:
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "raise SystemExit(3)"], timeout=30
    )
    assert (code, killed) == (3, False)


def test_the_grandchild_does_not_survive_the_timeout(tmp_path: Path) -> None:
    """The trap itself: a wrapped child that outlives its parent."""
    marker = str(tmp_path / "grandchild.pid")
    Path(marker).unlink(missing_ok=True)
    program = (
        "import subprocess, sys, time;"
        f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']);"
        f"open({marker!r}, 'w').write(str(child.pid));"
        "time.sleep(30)"
    )
    _, killed = verify_tally.run_command([sys.executable, "-c", program], timeout=1.5)
    assert killed is True
    pid = int(Path(marker).read_text())
    alive = True
    for _ in range(40):
        try:
            alive = (
                Path(f"/proc/{pid}").exists() if sys.platform.startswith("linux") else _alive(pid)
            )
        except OSError:
            alive = False
        if not alive:
            break
        import time as _time

        _time.sleep(0.1)
    Path(marker).unlink(missing_ok=True)
    assert not alive, "the grandchild outlived the kill; the group was not signalled"


def _alive(pid: int) -> bool:
    import os

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True
