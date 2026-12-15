"""The three nouns `make ops` is built from: what ran, what a step is, what it produced.

Split out of `scripts/ops.py` when that module reached 967 lines against a 700-line budget: a
`Measure` is what the page reads and a `Ran` is what a child process returns, and neither needs the
loop that produced them. Nothing here runs anything -- `run()` keeps its home in `ops.py`, beside
the process-group kill that makes its timeout honest.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_DIR = Path("evidence/ops")
BUDGET_S = 300
OK, RED, UNMEASURED = "ok", "red", "NOT MEASURED"
EXIT_CLEAN, EXIT_HARD, EXIT_FINDING, EXIT_USAGE = 0, 1, 2, 3

#: The count a target prints when it already holds reds ("3 red(s)"). An exit code is a summary a
#: target may have written before it finished judging; the count is the verdict itself.
REDS_REPORTED = re.compile(r"(\d+)\s+red", re.I)


@dataclass
class Ran:
    """One child: its verdict, its seconds, and the text it printed (kept, never re-read)."""

    code: int | None  # None: never started
    seconds: float
    out: str = ""
    err: str = ""
    timed_out: bool = False
    missing: str = ""

    @property
    def text(self) -> str:
        return (self.out + self.err).strip()

    def tail(self, lines: int = 2) -> str:
        rows = [r for r in self.text.splitlines() if r.strip()]
        return " / ".join(rows[-lines:])[:300]


# --- one step ---------------------------------------------------------------------------------
@dataclass
class Step:
    """A step is a name, one command, and the legend that says what its exit code means."""

    key: str
    title: str
    argv: list[str] | None = None  # None: measured inside this file (the landing queue)
    legend: str = ""
    timeout: int = 120
    hard: bool = False
    writes: str = ""
    # The exit code each target's own legend uses for "I could not vouch for this" (a dirty tree,
    # a missing ledger, a fact it could not measure). Mapped to NOT MEASURED rather than red,
    # because a red row means "this instrument says something is wrong" and a 2 means "this
    # instrument could not look" -- the difference the whole page exists to keep.
    unmeasured_codes: tuple[int, ...] = (2,)
    # The recipe this step invokes, when it is one: checked for presence before the command runs so
    # an absent target reads `NOT MEASURED (proved absent)` instead of a make traceback. LAW-QUEUE
    # 38: "not present" is a claim like any other, and the proof is `git show <ref>:Makefile`.
    target: str = ""

    def shown(self) -> str:
        return " ".join(shlex.quote(a) for a in self.argv) if self.argv else "(in-process)"


@dataclass
class Measure:
    """What one step produced: the verdict, and the facts the page needs from it."""

    key: str
    status: str
    seconds: float
    detail: str = ""
    facts: dict[str, object] = field(default_factory=dict)

    def row(self) -> str:
        return f"| `{self.key}` | {self.status} | {self.seconds:.1f} s | {self.detail} |"


def status_of(step: Step, ran: Ran) -> tuple[str, str]:
    """Map one child's exit code to a verdict, using the legend the target itself printed.

    One exception, and it is a ruling rather than a heuristic: **a run that already holds a red is
    red, whatever code carries it** (LAW-QUEUE 41 -- a correct refusal must not mask another
    refusal). `selftest` proved the shape first: `--allow-dirty` on a dirty tree exits 2 ("I could
    not vouch") *after* judging 3 instruments red, and mapping that to NOT MEASURED made the hard
    stop unfireable. `quick` is the second: it exits 2 for a stage that declined while three other
    stages are red, so the nightly page lost three real reds. The rule lives here, once, for every
    step -- the target's own printed count outranks its exit code.
    """
    if ran.missing:
        return UNMEASURED, ran.missing
    if ran.timed_out:
        return RED, f"timeout {step.timeout} s"
    if ran.code == 0:
        return OK, ran.tail(1)
    reported = REDS_REPORTED.search(ran.tail(4))
    if reported and int(reported.group(1)) > 0:
        return RED, f"exit {ran.code} — {reported.group(1)} red(s): {ran.tail(2)}"
    if ran.code in step.unmeasured_codes:
        return UNMEASURED, f"exit {ran.code} — {ran.tail(2)}"
    return RED, f"exit {ran.code} — {ran.tail(2)}"
