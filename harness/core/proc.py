"""Run a child process: one argv, one cwd, one env, one timeout, two exit contracts.

Twenty files under `scripts/` call `subprocess.run`, and each decided for itself what a timeout
means, whether a nonzero exit is an exception, and what to do with the two streams. The contracts
below are the ones those callers actually rely on, and they are the whole surface:

1. **Passthrough.** `Ran.code` is the child's own status. A child killed by a signal keeps its
   negative code (`-9`), because "died of SIGKILL" and "exited 137" are different facts and a
   caller that wants to say which must not be handed a friendly number instead.
2. **Sentinel.** `TIMEOUT` (124, what coreutils' `timeout` uses) means *we* killed it: our own
   budget expired. A child that exits 124 by itself is indistinguishable, which is the known price
   of a contract a caller can compare with `==` instead of catching an exception thrown across a
   module boundary.

Nothing is raised for a nonzero code, and no output is offered after a timeout: partial capture
depends on how much the pipe had flushed when the child died, so it would be a number a caller
could read and be wrong about. `timeout` bounds the child, not its descendants -- a caller that
needs a process *tree* to die owns a session, and is not sharing this primitive.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Our own sentinel for a child we killed at its budget. Never a child's own code.
TIMEOUT = 124


@dataclass(frozen=True)
class Ran:
    """What one child did: its exit code, its two streams, and the argv that produced them."""

    code: int
    stdout: str
    stderr: str
    argv: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.code == 0

    @property
    def timed_out(self) -> bool:
        """Whether *we* ended this child at its budget, not whether it exited with our number."""
        return self.code == TIMEOUT

    @property
    def output(self) -> str:
        """Both streams, stdout first, for a tool that reports what a child said."""
        return f"{self.stdout}{self.stderr}"


def run(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
    to_log: Path | None = None,
) -> Ran:
    """Run `argv` to completion, both streams captured as text.

    `env` replaces the environment when given (a child that must not inherit a lane's variables
    says so); `None` inherits ours. There is no shell: every word of `argv` is the caller's.

    `to_log` sends both streams to a file instead of memory, and the returned `Ran` carries the
    code and the argv only. That is for a child whose log is bigger than the caller's interest in
    it (a guarded pytest run writes megabytes); capturing it would double the memory the caller is
    measuring.
    """
    command = [str(word) for word in argv]
    streams: dict[str, Any] = {"capture_output": True, "text": True}
    handle = None
    if to_log is not None:
        handle = to_log.open("w")
        streams = {"stdout": handle, "stderr": subprocess.STDOUT, "text": True}
    try:
        done = subprocess.run(  # noqa: S603 - argv, no shell, every word written by the caller
            command,
            cwd=cwd,
            env=None if env is None else dict(env),
            timeout=timeout,
            check=False,
            **streams,
        )
    except subprocess.TimeoutExpired:
        return Ran(TIMEOUT, "", "", tuple(command))
    finally:
        if handle is not None:
            handle.close()
    return Ran(done.returncode, done.stdout or "", done.stderr or "", tuple(command))
