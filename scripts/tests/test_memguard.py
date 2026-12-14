"""A guard that kills silently teaches people to distrust exit codes.

Three separate lanes saw exit 137 or 124 with an empty log and had to guess whether the memory cap,
the timeout, the shell or their own mangled command killed them: one of them wrote a paragraph of
speculation into its transcript, which is exactly the cost this file prevents. So the guard proves:

- every run leaves one line carrying the verdict, the peak, the cap and the exit code;
- that line goes to `MEMGUARD_RECEIPT` as well as stderr, because a redirected child log is the
  only thing a lane greps afterwards;
- a memory kill says "KILLED FOR MEMORY" and exits 137; a timeout says "KILLED FOR TIMEOUT" and
  exits 124 -- two different accidents that were both reported as "exit 137, nothing printed";
- the child's own exit code passes through unchanged (a red test is still red, not 137).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "scripts" / "memguard.sh"


def run(
    guard_args: list[str], receipt: Path, timeout_env: dict[str, str] | None = None
) -> tuple[int, str]:
    env = {"MEMGUARD_RECEIPT": str(receipt), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    if timeout_env:
        env.update(timeout_env)
    done = subprocess.run(  # noqa: S603 - fixed argv, our own guard, no shell
        ["sh", str(GUARD), *guard_args],  # noqa: S607 - `sh` from PATH, exactly as the guard does
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=60,
    )
    written = receipt.read_text() if receipt.exists() else ""
    return done.returncode, written


def test_a_green_run_leaves_a_receipt_with_its_peak_and_exit(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "true"], receipt)
    assert rc == 0, written
    assert "exit 0" in written and "peak" in written and "cap 256 MB" in written


def test_the_child_exit_code_passes_through_so_a_red_test_stays_red(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "30", "sh", "-c", "exit 3"], receipt)
    assert rc == 3, written
    assert "exit 3" in written


def test_a_memory_kill_names_memory_not_a_generic_137(tmp_path: Path) -> None:
    """The finding, 13 Dec: exit 137 with an empty log, and a lane guessing in its transcript."""
    receipt = tmp_path / "receipt.txt"
    hog = (
        "import time; blob = []; "
        "[blob.append(bytearray(40 * 1024 * 1024)) or time.sleep(0.05) for _ in range(40)]"
    )
    rc, written = run(["64", "60", "python3", "-c", hog], receipt)
    assert rc == 137, (rc, written)
    assert "KILLED FOR MEMORY" in written
    assert "cap 64 MB" in written
    assert "137" in written


def test_a_timeout_names_timeout_and_exits_124(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.txt"
    rc, written = run(["256", "1", "sleep", "30"], receipt)
    assert rc == 124, (rc, written)
    assert "KILLED FOR TIMEOUT" in written
    assert "124" in written


def test_bad_usage_is_rejected_rather_than_guessing(tmp_path: Path) -> None:
    done = subprocess.run(  # noqa: S603 - fixed argv, our own guard, no shell
        ["sh", str(GUARD), "--abort-on-timeout=abc", "256", "10", "true"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 2
    assert "bad grace" in done.stderr


@pytest.mark.parametrize("guard", [GUARD])
def test_the_guard_is_tracked_because_a_fresh_clone_must_have_it(guard: Path) -> None:
    """It lived under gitignored `harness-local/`, so every new agent re-invented `timeout`."""
    tracked = subprocess.run(  # noqa: S603 - this repo's git, fixed argv, no shell
        ["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(guard.relative_to(REPO))],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked.returncode == 0, tracked.stderr


def test_no_command_is_usage_not_ok(tmp_path: Path) -> None:
    """A guard that prints `ok` for a command it never started is the failure it exists to end.

    A blind reviewer found `memguard.sh 900 600 $CMD` with CMD unset printing
    "ok: peak 0 MB ... command:  " and exiting 0 -- the realistic accident, in the idiom both
    AGENTS.md and harness/README.md hand a lane (14 Dec).
    """
    for argv in ([], ["900"], ["900", "600"]):
        done = subprocess.run(  # noqa: S603 - fixed argv, our own guard, no shell
            ["sh", str(GUARD), *argv],  # noqa: S607 - `sh` from PATH, as the guard does
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        assert done.returncode == 2, (argv, done.stdout, done.stderr)
        assert "usage: memguard.sh" in done.stderr
        assert "ok:" not in done.stdout + done.stderr
