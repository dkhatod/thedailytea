"""Run a child process: one argv, one cwd, one env, one timeout, two exit contracts.

`scripts/` still has raw `subprocess.run` calls, each with its own opinion about timeouts, exit
codes and the two streams; `harness/tests/test_primitive_duplication.py` owns how many and why.
The contracts below are the ones those callers actually rely on, and they are the whole surface:

1. **Passthrough.** `Ran.code` is the child's own status. A child killed by a signal keeps its
   negative code (`-9`), because "died of SIGKILL" and "exited 137" are different facts and a
   caller that wants to say which must not be handed a friendly number instead.
2. **Sentinel.** `TIMEOUT` (124, what coreutils' `timeout` uses) means *we* killed it: our own
   budget expired. A child that exits 124 by itself is indistinguishable, which is the known price
   of a contract a caller can compare with `==` instead of catching an exception thrown across a
   module boundary.
3. **One mode, chosen once.** `text=True` (the default) means `str` streams and a `str` on stdin;
   `text=False` means `bytes` on all three. One argument rather than a second function, because a
   caller holding bytes to write holds bytes to read (`git cat-file --batch`), and a second entry
   point would be a second place deciding what a timeout means.
4. **No start is an exception.** An `OSError` from starting the child -- a tool this host lacks
   (`MISSING`), a tool it has and will not execute (`UNAVAILABLE`, 126), a `cwd` that is not a
   directory -- comes back as a `Ran` with an empty `stdout` and a sentence in `stderr`. LAW-QUEUE
   47: "a missing tool is not a crash" is about a tool this host cannot *use*, and which errno the
   kernel picked for it is not a fact a caller can be asked to enumerate.

Nothing is raised for a nonzero code or for a child that never started, and no output is offered
after a timeout: partial capture
depends on how much the pipe had flushed when the child died, so it would be a number a caller
could read and be wrong about. `timeout` bounds the child, not its descendants -- a caller that
needs a process *tree* to die owns a session, and is not sharing this primitive.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

# The value `run` returns lives in its own module (see `ran.py`); re-exported here because every
# caller -- `ops`, `reap`, the lane ledger -- imports it from the module that runs things.
from harness.core.ran import MISSING, TIMEOUT, UNAVAILABLE, Ran


def run(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
    to_log: Path | None = None,
    input: bytes | str | None = None,
    text: bool = True,
) -> Ran:
    """Run `argv` to completion, both streams captured.

    `env` replaces the environment when given (a child that must not inherit a lane's variables
    says so); `None` inherits ours. There is no shell: every word of `argv` is the caller's.

    `to_log` sends both streams to a file instead of memory, and the returned `Ran` carries the
    code and the argv only. That is for a child whose log is bigger than the caller's interest in
    it (a guarded pytest run writes megabytes); capturing it would double the memory the caller is
    measuring. The file follows `text`: a binary run's log is not run through a decoder.

    `input` is written to the child's stdin and that pipe closed. It is what a protocol answered
    line by line needs (`git cat-file --batch`); a caller feeding bytes also asks for `text=False`
    so the answer keeps its bytes. Nothing here decides what bytes mean: `text=True` on a
    non-UTF-8 child is a `UnicodeDecodeError` from the caller's own choice, not a silent `replace`.
    """
    command = [str(word) for word in argv]
    empty: str | bytes = "" if text else b""
    streams: dict[str, Any] = {"capture_output": True, "text": text}
    handle = None
    if to_log is not None:
        handle = to_log.open("w" if text else "wb")
        streams = {"stdout": handle, "stderr": subprocess.STDOUT, "text": text}
    if input is not None:
        streams["input"] = input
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
        return Ran(TIMEOUT, empty, empty, tuple(command), text=text)
    except OSError as exc:
        # Wider than `FileNotFoundError` on purpose: a `git` that exists without its `x` bit is
        # `PermissionError` and a `cwd` that is a file is `NotADirectoryError`, and both are the
        # same fact to a caller -- no child ran, so there is no answer (contract 4). The detail is
        # built in the caller's mode so a `text=False` run never gets a `str` on one stream and
        # bytes on the other (the path a reader never exercises, because it needs a host without
        # the tool).
        absent = f"no such tool: {command[0]}\n"
        if isinstance(exc, FileNotFoundError):
            mode_absent = absent if text else absent.encode()
            return Ran(MISSING, empty, mode_absent, tuple(command), text=text)
        detail = f"could not run {command[0]}: {exc}\n"
        mode_detail = detail if text else detail.encode()
        return Ran(UNAVAILABLE, empty, mode_detail, tuple(command), text=text)
    finally:
        if handle is not None:
            handle.close()
    return Ran(
        done.returncode, done.stdout or empty, done.stderr or empty, tuple(command), text=text
    )
