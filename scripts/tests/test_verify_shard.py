"""A shard that dies at its cap must print the resume, not leave a row of dots.

Measured 13 Dec 2026: five groups of the backend suite died at their 900s cap and the only
evidence was `KILLED FOR TIMEOUT after 900s` plus dots, so the whole set was run again.
`observe resume` can name the files a killed run never ran; this target is what makes that
line appear without anyone remembering to ask for it — on the kill path, automatically.

The shard runs *through* `observe run`, so the cap kills an observed process and the
events survive it. The wrapper does the killing and always prints the resume, so the
harness, a manager's `timeout` or Ctrl-C all leave the same next step.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import verify_shard  # noqa: E402  # pyrefly: ignore[missing-import]

PY = Path(sys.executable)
OBSERVE = ROOT / "harness" / "bin" / "observe"

SLOW = {
    "test_a.py": "import time\n\n\ndef test_a():\n    time.sleep(0.8)\n",
    "test_b.py": "import time\n\n\ndef test_b():\n    time.sleep(0.8)\n",
    "test_c.py": "import time\n\n\ndef test_c():\n    time.sleep(0.8)\n",
}
GREEN = {"test_g.py": "def test_g():\n    assert True\n"}


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    for name, body in files.items():
        (suite / name).write_text(body, encoding="utf-8")
    return suite


def _argv(files: list[str]) -> list[str]:
    return [str(PY), str(OBSERVE), "run", "shard", "--", *verify_shard.shard_command(files)]


def _home(tmp_path: Path) -> Path:
    return tmp_path / "vis"


def test_the_shard_command_is_the_verify_fast_pytest_plus_the_files() -> None:
    command = verify_shard.shard_command(["harness/tests/test_a.py", "harness/tests/test_b.py"])
    assert command[0] == str(PY)
    assert command[1:4] == ["-m", "pytest", "-q"]
    assert "-p" in command and "no:randomly" in command
    assert command[-2:] == ["harness/tests/test_a.py", "harness/tests/test_b.py"]


def test_an_overrun_is_killed_and_the_resume_names_the_unfinished_files(tmp_path: Path) -> None:
    suite = _suite(tmp_path, SLOW)
    home = _home(tmp_path)

    outcome = verify_shard.supervise(_argv(sorted(SLOW)), cap=2, home=home, cwd=suite, grace=10)

    assert outcome.killed is True
    assert outcome.rc == verify_shard.KILLED
    assert outcome.run, "the killed run must still be addressable"
    block = verify_shard.resume_block(home, outcome.run, cwd=suite)
    assert f"run: {outcome.run}" in block
    # Two files cannot finish in 2s of 0.8s each once the cap lands: the block names
    # what is left and carries a ready-to-paste command for exactly those files.
    assert "resume command:" in block
    command = block.split("resume command:", 1)[1].strip().splitlines()[0]
    assert command.endswith(".py") or command.endswith(".py" + " ")
    assert not all(name in command for name in SLOW), block


def test_a_green_shard_says_nothing_is_left_and_exits_zero(tmp_path: Path) -> None:
    suite = _suite(tmp_path, GREEN)
    home = _home(tmp_path)

    outcome = verify_shard.supervise(_argv(sorted(GREEN)), cap=60, home=home, cwd=suite, grace=10)

    assert (outcome.killed, outcome.rc) == (False, 0)
    block = verify_shard.resume_block(home, outcome.run, cwd=suite)
    assert "nothing to resume" in block


def test_the_child_does_not_survive_the_cap(tmp_path: Path) -> None:
    """A cap that leaves pytest running is how one file ran 20 minutes past its parent."""
    marker = tmp_path / "child.pid"
    program = (
        "import os, subprocess, sys, time;"
        f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']);"
        f"open({str(marker)!r}, 'w').write(str(child.pid));"
        "time.sleep(120)"
    )
    outcome = verify_shard.supervise(
        [str(PY), "-c", program], cap=1, home=_home(tmp_path), cwd=tmp_path, grace=10
    )
    assert outcome.killed is True
    pid = int(marker.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    raise AssertionError(f"the child {pid} outlived its cap")


def test_a_shard_with_no_files_is_never_a_pass(capsys: object) -> None:
    assert verify_shard.main([]) == 2
