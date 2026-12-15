"""`Ran`: what one child did -- the value `proc.run` hands back, and its four readings.

Split out of `proc.py` when the process runner's budget (115 lines) met a fact it had to add: a
missing tool. A file at its budget does not grow -- an absent-tool refusal is not a reason to stop
documenting the timeout contract -- so the value object moved here, where it is also the thing a
reader wants on its own (`Ran` is imported directly by `ops`, `reap` and the lane ledger).

Imported through `proc` and not around it: `from harness.core.proc import Ran` keeps working, so
this split changed no caller.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Our own sentinel for a child we killed at its budget. Never a child's own code.
TIMEOUT = 124
#: Our own sentinel for a tool this host does not have. The shell's convention (127) is exactly what
#: a missing command means, and there is no shell here, so no child can report it on our behalf.
MISSING = 127
#: Our own sentinel for a tool this host has and will not run. The shell's convention again -- 126,
#: "found but not executable" -- kept apart from `MISSING` because "not installed" and "not usable"
#: are different repairs, and `stderr` says which one this was.
UNAVAILABLE = 126


@dataclass(frozen=True)
class Ran:
    """What one child did: its exit code, its two streams, and the argv that produced them."""

    code: int
    stdout: str | bytes
    stderr: str | bytes
    argv: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.code == 0

    @property
    def timed_out(self) -> bool:
        """Whether *we* ended this child at its budget, not whether it exited with our number."""
        return self.code == TIMEOUT

    @property
    def missing(self) -> bool:
        """Whether the tool was not on `PATH` at all -- an absence, not a refusal.

        `except subprocess.TimeoutExpired` was the only guard here, so a host with no `git` (or no
        `lsof`, or no `rg`) raised `FileNotFoundError` out of the caller -- a traceback where the
        contract is `NOT MEASURED`, which is LAW-QUEUE 47's defect: invisible on the machine that
        has the tool, and a crash on the machine that does not.
        """
        return self.code == MISSING

    @property
    def unavailable(self) -> bool:
        """Whether *we* never ran anything: absent (127) or found and unstartable (126).

        One question rather than two codes, because a caller asking "was there an answer" is
        asking about the child, not about which errno the kernel picked for a `git` without its
        `x` bit or a `cwd` that is a file.
        """
        return self.code in (MISSING, UNAVAILABLE)

    @property
    def output(self) -> str:
        """Both streams, stdout first, for a tool that reports what a child said.

        Text runs only: a binary run's streams would reach a printed message as `b'..'`, so it is
        refused rather than half-answered.
        """
        if isinstance(self.stdout, bytes) or isinstance(self.stderr, bytes):
            raise TypeError("output is for text runs; read .stdout and .stderr")
        return f"{self.stdout}{self.stderr}"
