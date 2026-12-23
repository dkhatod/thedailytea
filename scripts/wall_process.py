"""Process groups for walls and gates: start a child in its own session, stop the whole group.

One owner for the mechanism two readers share: `sabotage.run_gate` for each mutation's gate, and
`tip_stamps`'s refresh for a whole wall command. A wall child that survives its parent keeps
mutating tracked files (SELF-IMPROVE rot #2), so every child here starts with
`start_new_session` and every exit path -- timeout, signal, KeyboardInterrupt, exception -- stops
the group: SIGTERM first, a short grace for `sabotage` to restore its in-memory mutant, then
SIGKILL for a child that ignores it.

The same module owns the SIGTERM unwind `sabotage` needs: a cancelled refresh signals the wall's
group, and `restore_on_terminate` turns that signal into `SystemExit` so the existing
`finally` blocks put every cached file back before the process exits.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

#: How long a cancelled or timed-out group gets after SIGTERM before SIGKILL.
TERM_GRACE = 3.0


class Stopped(BaseException):
    """A signal stopped the caller; carries the signal number for a conventional exit code."""

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def group_alive(pgid: int) -> bool:
    """Whether any process remains in this child process group."""
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_group(process: subprocess.Popen[str], grace: float = TERM_GRACE) -> None:
    """SIGTERM the child's process group, wait a short grace, then SIGKILL what remains.

    The command was started with `start_new_session`, so this group is exactly the child command
    and everything it spawned -- never this process or its caller.
    """
    pgid = process.pid
    if not group_alive(pgid):
        process.poll()
        return
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signal.SIGTERM)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        process.poll()
        if not group_alive(pgid):
            break
        time.sleep(0.05)
    else:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(pgid, signal.SIGKILL)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=5)


def _kill_now(process: subprocess.Popen[str]) -> None:
    """Kill a gate's whole session at once: a timeout or interrupted mutation leaves no reader."""
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=10)


def run_gate(root: Path, command: str, timeout: float) -> tuple[str, str, float]:
    """Run one gate in its own session so a timeout or cancellation kills the whole child tree."""
    started = time.monotonic()
    process = subprocess.Popen(  # noqa: S602 - a gate is a stated shell command
        command,
        shell=True,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        try:
            out, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_now(process)
            with suppress(subprocess.TimeoutExpired):
                out, _ = process.communicate(timeout=10)
            kind = "timeout"
        else:
            kind = "green" if process.returncode == 0 else "red"
    except BaseException:
        _kill_now(process)
        raise
    return kind, out or "", time.monotonic() - started


@contextmanager
def restore_on_terminate():
    """Turn SIGTERM/SIGHUP into unwinding, so the caller's `finally` restores before exit.

    SIGINT already raises `KeyboardInterrupt`, which unwinds the same way.
    """
    previous: dict[signal.Signals, Any] = {}

    def _stop(signum: int, _frame: object) -> None:
        raise SystemExit(128 + signum)

    for sig in (signal.SIGTERM, signal.SIGHUP):
        try:
            previous[sig] = signal.getsignal(sig)
            signal.signal(sig, _stop)
        except (ValueError, OSError):
            pass
    try:
        yield
    finally:
        for sig, handler in previous.items():
            with suppress(ValueError, OSError, TypeError):
                signal.signal(sig, handler)


class WallRunner:
    """Runs wall commands in their own process groups and owns every group it starts.

    A signal handler cannot reach a `communicate()` stack frame, so the runner keeps the one
    active process and stops its group from `_on_signal`; the `finally` in `run` stops it for
    KeyboardInterrupt, any exception, or a command that tried to leave a background child behind.
    """

    def __init__(self, root: Path, cap: float, grace: float = TERM_GRACE) -> None:
        self.root = root
        self.cap = cap
        self.grace = grace
        self.active: subprocess.Popen[str] | None = None
        self._previous: dict[int, Any] = {}

    def __enter__(self) -> WallRunner:
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            try:
                self._previous[sig] = signal.getsignal(sig)
                signal.signal(sig, self._on_signal)
            except (ValueError, OSError):
                pass
        return self

    def __exit__(self, *_exc: object) -> None:
        self._cancel()
        for sig, handler in self._previous.items():
            with suppress(ValueError, OSError, TypeError):
                signal.signal(sig, handler)
        self._previous.clear()

    def _on_signal(self, signum: int, _frame: object) -> None:
        self._cancel()
        raise Stopped(signum)

    def _cancel(self) -> None:
        process, self.active = self.active, None
        if process is not None:
            stop_group(process, self.grace)

    def run(self, command: str, cap: float | None = None) -> tuple[str, str, float]:
        """Run one command in its own group, stopping the group on every exit path."""
        started = time.monotonic()
        limit = self.cap if cap is None else cap
        process = subprocess.Popen(  # noqa: S602 - a wall's remedy is a stated shell command
            command,
            shell=True,
            cwd=self.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        self.active = process
        try:
            try:
                out, _ = process.communicate(timeout=limit)
            except subprocess.TimeoutExpired:
                self._cancel()
                with suppress(subprocess.TimeoutExpired):
                    out, _ = process.communicate(timeout=5)
                return "timeout", out or "", time.monotonic() - started
            kind = "green" if process.returncode == 0 else "red"
            return kind, out or "", time.monotonic() - started
        finally:
            if self.active is process:
                self._cancel()
            elif process.poll() is None:
                stop_group(process, self.grace)
