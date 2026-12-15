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

#: The one line each step prints for itself, keyed by the step's own name: `selftest: exit 2 — 3
#: red(s)`, `reds: exit 2 — this tree has uncommitted work…`, `claims: exit 0 — register sound`,
#: `reap: exit 0 — <legend>` (the recipe's own echo, which is the only carrier of a child's code).
#: **The name is the step's**, so one step's line can never classify another, and the code on the
#: line is the *child's*: `make` turns every failed recipe into 2, so the process code carries
#: nothing (LAW-QUEUE 57). Every step printed by `plan()` has one — `selftest.py`, `reds.py`,
#: `scorecard`, `report.py`, `claims.py`, `reap.py` and the Makefile recipes all print `NAME: exit`.
EXIT_LINE = re.compile(r"^(?P<name>[a-z][a-z_-]*): exit (?P<code>\d+)(?: — (?P<words>.*))?$")

#: A refusal that names its state and no code: `life: NOT MEASURED (no events at …)`. Read for the
#: state only; the code the step exits with is `make`'s, not its own.
REFUSAL_LINE = re.compile(r"^(?P<name>[a-z][a-z_-]*): (?P<words>NOT MEASURED\b.*)$", re.I)

#: The state a page may name, as the *first words* after the dash. A target's legend
#: (`0 = green; 1 = red; 2 = could not be measured…`, `0 nothing open · 1 an untracked red`) matches
#: `EXIT_LINE` too, so the match must start with one of these, never merely contain one: every
#: legend starts with a digit and is therefore never a verdict. A legend line is still evidence of
#: the child's *code*, which is why `status_of` falls back to that code instead of discarding it.
VERDICTS = (
    ("broken", BROKEN),
    ("unmeasurable", UNMEASURED),
    ("could not be measured", UNMEASURED),
    ("not measured", UNMEASURED),
    ("all green", OK),
    ("green", OK),
    ("red", RED),
)

#: A child that died before it could print a verdict: a Python traceback, or a shell that could not
#: find the tool at all (`/bin/sh: uv: command not found`, exit 127). LAW-QUEUE 41: a refusal may
#: not hide a crash, so `broken` is its own word, it halts, and it is never `red` (nothing was
#: measured) and never `NOT MEASURED` (a refusal is a decision, a traceback is an accident).
CRASH = re.compile(
    r"^(?:Traceback \(most recent call last\):|[A-Za-z_][A-Za-z_.]*(?:Error|Exception): )", re.M
)

#: The exit codes a shell uses for "I could not find or run the tool". A step that exits with one
#: measured nothing, whatever legend its recipe printed after it.
MISSING_TOOL = (126, 127)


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


def step_line(step: Step, text: str) -> tuple[int | None, str, str] | None:
    """The first line `text` carries *for this step*, as `(its own code, the words, the line)`.

    `text` is `Ran.text`, stdout before stderr, so the step's own page is read before the legend
    `make` prints after it: for `reds` the child says *why* it refused and the recipe repeats the
    legend, and the reason is the line worth keeping. `code` is `None` only for a step whose
    refusal names its state and no code (`life: NOT MEASURED …`).

    Keyed by the step's own name, not by the line's shape alone: `quick`'s page and `make`'s
    failure banner are both `NAME: exit N — …`, and reading another step's line as this one's
    verdict would let one broken instrument silence another (LAW-QUEUE 57).
    """
    for raw in text.splitlines():
        line = raw.strip()
        found = EXIT_LINE.match(line)
        if found and found.group("name") == step.key:
            return int(found.group("code")), (found.group("words") or "").strip(), line
    for raw in text.splitlines():
        line = raw.strip()
        found = REFUSAL_LINE.match(line)
        if found and found.group("name") == step.key:
            return None, found.group("words").strip(), line
    return None


def words_state(words: str) -> str | None:
    """The state the words after the dash name, or `None` when they are a legend.

    A legend (`0 = green; 1 = red; 2 = could not be measured…`) starts with a digit and therefore
    names nothing here: the reader falls back to the code the same line carries, which is the
    child's own (LAW-QUEUE 81: a word must discriminate, or it is the same lie one level up).
    """
    first = words.split(",", 1)[0].strip().lower()
    return next((state for word, state in VERDICTS if first.startswith(word)), None)


def crash(ran: Ran, code: int | None = None) -> str:
    """The line that says this child died, or `""`: a traceback, or a tool the shell cannot find.

    A step that crashes before printing anything is invisible on its page -- 0 bytes on stdout, a
    traceback on stderr, and `make`'s own 2, which every *refusal* also uses. Without this the
    loop records `NOT MEASURED` and keeps the night going on a ruler nobody can read.

    `code` is the child's own code when a recipe printed it: `uv: command not found` is 127 on the
    recipe's line and 2 on `make`'s, so the shell's two codes are read from the child's line.
    """
    found = CRASH.search(ran.err)
    if found:
        named = [row.strip() for row in ran.err.splitlines() if CRASH.match(row.strip())]
        return named[-1] if named else found.group(0)
    if (code if code is not None else ran.code) in MISSING_TOOL:
        return next((row.strip() for row in ran.err.splitlines() if "not found" in row), "")
    return ""


def page_verdict(step: Step, text: str) -> tuple[str, str] | None:
    """The state `text` names for `step`, and the line that named it; `None` when it named none.

    The page's own line is the contract for **every** step, not only for `quick` (LAW-QUEUE 57).
    A line whose words are a legend names no state: `status_of` reads its code instead, so a legend
    is evidence of a verdict, never a verdict.
    """
    found = step_line(step, text)
    if not found:
        return None
    _code, words, line = found
    state = words_state(words)
    return (state, line) if state else None


def status_of(step: Step, ran: Ran) -> tuple[str, str]:
    """Map one child to a verdict: the page's own line first, the exit code only as a fallback.

    LAW-QUEUE 57: every failed recipe makes `make` exit 2, so on this repo the exit code carries no
    information for any step -- `make quick` exits 2 on a page printing `2 red(s)`. So the chain is:

    1. the step's own line: the state its words name, else the code *that line* carries (the
       child's own code, printed before `make` erased it), against the step's legend;
    2. a crash, which prints no line at all: `broken`, because an instrument that measured nothing
       is not a refusal and may not be recorded and continued (LAW-QUEUE 41);
    3. the exit code of a page that printed no line, with `make`'s 2 read against the step's legend.

    A page that holds reds **ranks them in its own code** -- `quick` prints 1 whenever a stage is
    red (`scripts/quick.py`), `selftest` 1 whenever a row is not green (`selftest_page.exit_code`),
    `claims`/`reds`/`reap` 1 for a finding and 2 only for "I could not look" -- so the loop does not
    also guess a count out of the text. It used to: the only fixture for that guess was
    `"quick: exit 2 — unmeasurable, 3 red(s)"`, a line `quick.py` cannot print.

    The decided detail is the page's own line, verbatim -- the tail of the output is kept for that
    line and never decides anything (a 300-character cut of a 346-character tail silently dropped
    `selftest: exit 1 — 2 red(s)` and read the ruler as NOT MEASURED).
    """
    if ran.missing:
        return UNMEASURED, ran.missing
    if ran.timed_out:
        return RED, f"timeout {step.timeout} s"
    found = step_line(step, ran.text)
    if found:
        code, words, line = found
        state = words_state(words)
        if state is None and code is not None:
            # The words are a legend; the code on the same line is the verdict.
            state = OK if code == 0 else (UNMEASURED if code in step.unmeasured_codes else RED)
        if state is not None and crash(ran, code):
            # A child can crash *after* its recipe printed the legend, so the legend's code is 1
            # and would read as a finding. The traceback outranks it: nothing was measured.
            if state != BROKEN:
                return BROKEN, f"no verdict line — {crash(ran, code)}"
        if state is not None:
            return state, line
    died = crash(ran)
    if died:
        return BROKEN, f"no verdict line — {died}"
    if ran.code == 0:
        return OK, ran.tail(1)
    if ran.code in step.unmeasured_codes:
        return UNMEASURED, f"exit {ran.code} — {ran.tail(2)}"
    return RED, f"exit {ran.code} — {ran.tail(2)}"

