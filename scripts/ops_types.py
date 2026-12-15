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
OK, RED, UNMEASURED, BROKEN = "ok", "red", "NOT MEASURED", "broken"
EXIT_CLEAN, EXIT_HARD, EXIT_FINDING, EXIT_USAGE = 0, 1, 2, 3

#: The count a target prints when it already holds reds ("3 red(s)"). It corroborates the page's
#: verdict line and is printed as the detail; it is never the only source.
REDS_REPORTED = re.compile(r"(\d+)\s+red", re.I)

#: The page's own verdict line, which is the contract (LAW-QUEUE 57). `quick` prints
#: `quick: exit 1 — red, 2 red(s), 22.3 s of 60 s`; a page that leads with its base
#: (`base <sha> · exit N — <verdict>`) matches the first pattern, which no step on this tree prints
#: yet. `make` erases the child's code for every failed recipe (always 2), so the words after the
#: dash are the only thing a loop may read.
VERDICT_LINES = (
    re.compile(r"^(?:quick: )?base .* · exit \d+ — (.+)$"),
    re.compile(r"^quick: exit \d+ — (.+)$"),
)

#: The three verdicts a page may carry, as the *first word* of the words after the dash. A target's
#: legend (`0 = green; 1 = red; 2 = could not be measured…`) also matches `VERDICT_LINES` when it is
#: printed as `quick: exit N — …`, so the match must start with one of these, never merely contain
#: one: the legend starts with a digit and is therefore never a verdict.
VERDICTS = (
    ("broken", BROKEN),
    ("unmeasurable", UNMEASURED),
    ("could not be measured", UNMEASURED),
    ("red", RED),
)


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


def page_verdict(text: str) -> tuple[str, str] | None:
    """The first verdict line in `text`, as `(state, that line)`; `None` when the page printed none.

    `text` is `Ran.text`, stdout before stderr, so a target's own verdict line is read before the
    legend `make` prints after it. A line only counts when the words after the dash *begin* with a
    verdict: a legend (`0 = green; 1 = red; 2 = could not be measured…`) matches the pattern too,
    and reading it as a verdict would turn every green run into a refusal.
    """
    for line in text.splitlines():
        for pattern in VERDICT_LINES:
            found = pattern.match(line.strip())
            if not found:
                continue
            words = found.group(1).split(",", 1)[0].strip().lower()
            state = next((state for word, state in VERDICTS if words.startswith(word)), None)
            if state:
                return state, line.strip()
    return None


def status_of(step: Step, ran: Ran) -> tuple[str, str]:
    """Map one child to a verdict: the page's own line first, the exit code only as a fallback.

    LAW-QUEUE 57: every failed recipe makes `make` exit 2, so on this repo the exit code carries no
    information for any step -- `make quick` exits 2 on a page printing `2 red(s)`. The words after
    the dash are the contract; `N red(s)` corroborates them (an `unmeasurable` line that also holds
    reds is red, LAW-QUEUE 41: a refusal may not mask a red) and is printed as the detail.

    `broken` is its own verdict, not a refusal: an instrument that crashed measured nothing, and a
    loop may record a refusal and continue but must halt on a broken ruler.
    """
    if ran.missing:
        return UNMEASURED, ran.missing
    if ran.timed_out:
        return RED, f"timeout {step.timeout} s"
    found = page_verdict(ran.text)
    if found:
        state, line = found
        reported = REDS_REPORTED.search(line)
        count = int(reported.group(1)) if reported else 0
        if count and state == UNMEASURED:
            state = RED
        detail = (
            f"exit {ran.code} — {count} red(s): {line}" if count else f"exit {ran.code} — {line}"
        )
        return state, detail
    if ran.code == 0:
        return OK, ran.tail(1)
    reported = REDS_REPORTED.search(ran.tail(4))
    if reported and int(reported.group(1)) > 0:
        return RED, f"exit {ran.code} — {reported.group(1)} red(s): {ran.tail(2)}"
    if ran.code in step.unmeasured_codes:
        return UNMEASURED, f"exit {ran.code} — {ran.tail(2)}"
    return RED, f"exit {ran.code} — {ran.tail(2)}"
