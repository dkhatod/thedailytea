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

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import verify_shard  # noqa: E402  # pyrefly: ignore[missing-import]

PY = Path(sys.executable)
OBSERVE = ROOT / "tools" / "observe"

SLOW = {
    "test_a.py": "import time\n\n\ndef test_a():\n    time.sleep(0.8)\n",
    "test_b.py": "import time\n\n\ndef test_b():\n    time.sleep(0.8)\n",
    "test_c.py": "import time\n\n\ndef test_c():\n    time.sleep(0.8)\n",
}
GREEN = {"test_g.py": "def test_g():\n    assert True\n"}

#: The overrun's three files, chosen so the two facts the resume block asserts are arithmetic
#: rather than luck. The old shape was three 0.8 s sleeps under a fixed 2 s cap, so *which* file
#: had finished by the cap depended on how loaded the machine was: alone, one finished and the
#: block named two; on a loaded machine none did, the block named all three, and the lane saw an
#: `assert not all(...)` red it spent a turn proving pre-existing instead of fixing (14 Dec 2026).
#:
#: `test_a` does nothing, so it is finished as soon as the interpreter that runs it is up -- a
#: cost this test *measures* in `_one_file_cost` and multiplies by `CAP_OVER_COST`, so the cap
#: scales with the machine instead of with a hope. `test_b` sleeps `SLEEP`, far past any cap this
#: test will choose, so it cannot have finished. `test_c` is queued behind it and never starts.
FINISHED = {"test_a.py": "def test_a():\n    assert True\n"}
QUEUED = {"test_c.py": "def test_c():\n    assert True\n"}
SLEEP = 120.0
CAP_OVER_COST = 3.0
#: Above this, one interpreter cannot be started inside the cap and the overrun cannot be
#: measured here at all: 40 s is ~40x one do-nothing file on an idle machine.
UNUSABLE_ABOVE = SLEEP / CAP_OVER_COST
STUCK = {"test_b.py": f"import time\n\n\ndef test_b():\n    time.sleep({SLEEP})\n"}


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir(parents=True)
    for name, body in files.items():
        (suite / name).write_text(body, encoding="utf-8")
    return suite


def _one_file_cost(tmp_path: Path) -> float:
    """How long one do-nothing file takes under `observe run`, measured on this machine now.

    This is the clock the cap is derived from. It is the same single-file shard the overrun test
    needs to have finished, so "it finished inside the cap" is a measurement against an identical
    run rather than an assumption about how fast an interpreter starts.
    """
    suite = _suite(tmp_path / "calibration", FINISHED)
    started = time.monotonic()
    outcome = verify_shard.supervise(
        _argv(["test_a.py"]), cap=SLEEP, home=_home(tmp_path / "calibration"), cwd=suite, grace=10
    )
    cost = time.monotonic() - started
    assert (outcome.killed, outcome.rc) == (False, 0), "the calibration shard is one green file"
    assert cost < UNUSABLE_ABOVE, (
        f"one do-nothing file took {cost:.1f} s here, past the {UNUSABLE_ABOVE:.1f} s above which"
        " no cap leaves the stuck file unfinished: this machine cannot measure the overrun"
        " contract, and no cap makes it able to"
    )
    return cost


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
    """Deterministic under load: the cap is 3x a *measured* one-file run, and the stuck file
    sleeps 120 s, so "finished by the cap" and "cannot have finished" are both arithmetic.
    """
    cost = _one_file_cost(tmp_path)
    cap = max(2.0, cost * CAP_OVER_COST)
    suite = _suite(tmp_path / "overrun", {**FINISHED, **STUCK, **QUEUED})
    home = _home(tmp_path / "overrun")

    outcome = verify_shard.supervise(
        _argv(sorted((*FINISHED, *STUCK, *QUEUED))), cap=cap, home=home, cwd=suite, grace=10
    )

    assert outcome.killed is True
    assert outcome.rc == verify_shard.KILLED
    assert outcome.run, "the killed run must still be addressable"
    block = verify_shard.resume_block(home, outcome.run, cwd=suite)
    assert f"run: {outcome.run}" in block
    assert "resume command:" in block
    command = block.split("resume command:", 1)[1].strip().splitlines()[0]
    assert command.endswith(".py") or command.endswith(".py" + " "), block
    # The two facts, each from arithmetic and not from the clock: the file that does nothing
    # finished inside `cap` = 3x its own measured cost, and the file that sleeps 120 s did not.
    assert "test_b.py" in command, block
    assert "test_c.py" in command, "the file queued behind the stuck one never started"
    assert "test_a.py" not in command, (
        f"test_a.py was named as unfinished, so nothing finished in the {cap:.1f} s cap (one file"
        f" measured {cost:.1f} s a moment earlier in this same test): {block}"
    )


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


def test_shard_child_sees_source_mode_env_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DERIVED_GATE_MODE", raising=False)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    monkeypatch.delenv("BASE", raising=False)
    suite = _suite(
        tmp_path,
        {
            "test_env.py": (
                "import os\n\n\ndef test_env():\n"
                "    assert os.environ.get('DERIVED_GATE_MODE') == 'source'\n"
            )
        },
    )
    outcome = verify_shard.supervise(
        _argv(["test_env.py"]), cap=60, home=_home(tmp_path), cwd=suite, grace=10
    )
    assert (outcome.killed, outcome.rc) == (False, 0)


def test_a_shard_with_no_files_is_never_a_pass(capsys: object) -> None:
    assert verify_shard.main([]) == 2
