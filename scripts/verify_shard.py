"""One shard of the suite, observed, under a cap that leaves a resume behind.

Measured 13 Dec 2026: a manager split the backend suite into five groups, every group was
killed at its cap, and the only evidence was `KILLED FOR TIMEOUT after 900s` plus a line of
dots — no file names, no last test. The whole set had to run again. The events that say
which files ran are appended per test and survive a kill; nothing read them.

So the shard runs *through* `observe run`, and this wrapper kills it at `cap`, then always
prints `observe resume` for that run: on the green path, the red path and the kill path.
Whatever ends the shard — this cap, a manager's `timeout`, Ctrl-C — the next step is a
resume, never a rerun.

    uv run python scripts/verify_shard.py --cap 900 harness/tests/test_a.py harness/tests/test_b.py

No `make` target on purpose: `make` exits `2` for any failed recipe, which would collapse
`3` (did not finish) into `2` (measured nothing) — the two answers a shard must not confuse.

Exit: 0 shard complete and green; 1 complete with failures; 3 did not finish (killed at the
cap or interrupted — never read that as green); 2 measured nothing.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
TOOL = ROOT / "harness" / "bin"
sys.path.insert(0, str(ROOT))

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The verify-fast pytest flags, minus `-x`: the point of a shard is to keep going.
#: The Makefile's `verify-fast` line owns them; `verify_tally.PYTEST_FLAGS` is the sibling
#: copy. Not imported from there: that module imports `harness.core` through the repo
#: root, which a combined pytest run (harness/bin first on sys.path) resolves to
#: `harness/bin/harness.py`, so the import is order-dependent. Measured 14 Dec 2026.
PYTEST_FLAGS = ("-q", "-m", "not slow", "-p", "no:randomly")

GREEN, RED, UNMEASURED, KILLED = 0, 1, 2, 3
OBSERVE = TOOL / "observe"
#: Pointer written by `common.new_run_dir`; RUN_DIR_NAME is `YYYYmmddTHHMMSS-<10 hex>`.
RUN_DIR_NAME = r"^\d{8}T\d{6}-[0-9a-f]{10}$"


def run_home() -> Path:
    """The observer's run root: `TDT_VISIBILITY_HOME`, else the repo's cache.

    Spelled here rather than imported: the harness package moves (bin/ ->
    harness/tdt_test_visibility/) and a wire script must not break with it.
    """
    override = os.environ.get("TDT_VISIBILITY_HOME")
    return Path(override) if override else ROOT / ".cache" / "tdt-visibility" / "runs"


def shard_command(files: Sequence[str], *, jobs: int = 1) -> list[str]:
    """The verify-fast pytest flags plus this shard's files."""
    spread = ["-n", str(jobs), "--dist", "loadfile"] if jobs > 1 else []
    return [sys.executable, "-m", "pytest", *PYTEST_FLAGS, *spread, *files]


@dataclass
class Outcome:
    rc: int
    killed: bool
    run: str | None
    wall_s: float


def _run_names(home: Path) -> set[str]:
    """Only real run directories: the root also holds `CURRENT` and `last/`."""
    if not home.is_dir():
        return set()
    return {
        path.name
        for path in home.iterdir()
        if path.is_dir() and re.fullmatch(RUN_DIR_NAME, path.name)
    }


def _await_run(home: Path, before: set[str], *, timeout: float) -> str | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        fresh = sorted(_run_names(home) - before)
        if fresh:
            return fresh[-1]
        time.sleep(0.02)
    return None


def _pytest_session(home: Path, run: str | None) -> int | None:
    """The pytest child's pid, from the events the plugin already wrote.

    `run_core` starts the child in its own session, so a kill that stops at the
    observer leaves pytest working on — measured 1 Dec 2026 in verify_tally.
    """
    if run is None:
        return None
    path = home / run / "events.jsonl"
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        if '"source":"pytest-plugin"' not in line.replace(" ", ""):
            continue
        start = line.find('"pid":')
        if start < 0:
            continue
        digits = ""
        for char in line[start + len('"pid":') :]:
            if not char.isdigit():
                break
            digits += char
        if digits:
            return int(digits)
    return None


def _stop(pid: int, sig: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, sig)


def supervise(
    observe_argv: Sequence[str],
    *,
    cap: float,
    home: Path,
    cwd: Path,
    grace: float = 20.0,
) -> Outcome:
    """Run `observe_argv` under `cap` seconds; on overrun kill the whole tree.

    The panic path is the point: an observed shard that overruns is killed here, so
    the events end at a real test boundary instead of wherever a manager's `timeout`
    lands, and the caller can still name the files that never ran.
    """
    started = time.monotonic()
    before = _run_names(home)
    env = dict(os.environ, TDT_VISIBILITY_HOME=str(home))
    child = subprocess.Popen(  # noqa: S603 - a fixed command
        list(observe_argv), cwd=cwd, env=env, start_new_session=True
    )
    run = _await_run(home, before, timeout=min(30.0, cap))
    killed = False
    try:
        child.wait(timeout=cap)
    except subprocess.TimeoutExpired:
        killed = True
        for sig in (signal.SIGTERM, signal.SIGKILL):
            _stop(child.pid, sig)
            try:
                child.wait(timeout=grace)
                break
            except subprocess.TimeoutExpired:
                continue
    except KeyboardInterrupt:
        killed = True
        _stop(child.pid, signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(timeout=grace)
    finally:
        # Whatever path we left by, no pytest may outlive this shard.
        session = _pytest_session(home, run)
        if session is not None:
            _stop(session, signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(timeout=5)
        _stop(child.pid, signal.SIGKILL)
    wall = time.monotonic() - started
    if killed:
        return Outcome(rc=KILLED, killed=True, run=run, wall_s=wall)
    return Outcome(rc=_verdict(child.returncode), killed=False, run=run, wall_s=wall)


def _verdict(code: int | None) -> int:
    if code == 0:
        return GREEN
    if code == 1:
        return RED
    return UNMEASURED


def resume_block(home: Path, run: str | None, *, cwd: Path) -> str:
    """`observe resume` for this shard, or the reason it cannot be measured."""
    argv = [sys.executable, str(OBSERVE), "resume", *([run] if run else [])]
    done = proc_run(argv, cwd=cwd, env=dict(os.environ, TDT_VISIBILITY_HOME=str(home)), timeout=120)
    if done.code == 2:
        return f"no resume possible: {done.stderr.strip() or 'the run could not be measured'}\n"
    return done.stdout


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run one shard through `observe run` under a cap, then print its resume."
    )
    parser.add_argument(
        "--cap", type=float, default=900.0, help="seconds the whole shard may run (default 900)"
    )
    parser.add_argument("--jobs", type=int, default=1, help="pytest -n workers inside the shard")
    parser.add_argument("files", nargs="*", help="the test files of this shard")
    args = parser.parse_args(argv)
    if not args.files:
        print(
            "verify-shard: name the shard's test files (FILES=... / positional); "
            "an empty shard measures nothing",
            file=sys.stderr,
        )
        return UNMEASURED
    if args.cap <= 0:
        print("verify-shard: --cap must be positive", file=sys.stderr)
        return UNMEASURED
    cwd = Path.cwd()
    outcome = supervise(
        [
            sys.executable,
            str(OBSERVE),
            "run",
            "verify-shard",
            # A shard is the run most often killed at its cap, and a cap kill is the case
            # where `progress.txt` would otherwise be up to one period stale: 5 s, not the
            # 30 s default. Costs 127 B per busy worker per line, ~179 KiB for a 900 s
            # 8-worker shard (`docs/testing-visibility.md` §1b-i).
            "--progress-every",
            "5",
            "--",
            *shard_command(args.files, jobs=args.jobs),
        ],
        cap=args.cap,
        home=run_home(),
        cwd=cwd,
    )
    label = (
        "KILLED" if outcome.killed else {GREEN: "green", RED: "red"}.get(outcome.rc, "unmeasured")
    )
    print(
        f"verify-shard: {label} rc={outcome.rc} {outcome.wall_s:.0f}s "
        f"{len(args.files)} files run={outcome.run or '?'}"
    )
    sys.stdout.write(resume_block(run_home(), outcome.run, cwd=cwd))
    return outcome.rc


if __name__ == "__main__":
    sys.exit(main())
