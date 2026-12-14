"""`make ops` — the unattended night's one command: measure, regenerate, report. Never land.

The lane loop had no first command. A person woke up, typed six targets in an order held in
their head, read four pages, and decided what to land. G4's first step is to make that order a
file: **one command that runs the instruments in order, stops on the hard failure, and writes the
page a person reads with coffee.**

    make ops                    # run the loop, write evidence/ops/<date>.md, print the page
    make ops ARGS=--dry-run     # the plan, in order, with what each step writes--runs nothing
    make ops ARGS=--json        # the same facts as data, for another tool
    make ops ARGS=--check       # prove the page can still be produced; exit 1 when it cannot

Why each rule below is a rule and not a taste
---------------------------------------------
**No unattended merge, revert or deletion.** The loop measures, regenerates and reports. A merge is
a human-shaped decision (which branch, in which order, with which exception), so v1 prints the
ordered queue and one reason per row and merges nothing. An instrument that can land work unattended
is an instrument that can land the wrong work at 04:00 with nobody watching; the failure is
irreversible and the cost of not having it is one line of typing.

**A red at step 1 stops the run.** `make selftest` is the only instrument that answers "can every
other number here be trusted". When an instrument cannot answer and cannot refuse, the four pages
below it are decoration: `capacity-report` printed `—` in every column and exited 0 for hours with
nothing in the loop noticing. So the loop does not spend four minutes producing numbers from a
broken ruler; it stops, names the instrument, and puts "the ruler is broken" first on the page.

**Every other failure degrades to a line, not to a stop.** Each step prints
`ok | red | NOT MEASURED (reason)` and its seconds. A page that could not be regenerated is a fact
about that page; the ledgers below it are still worth reading, and a loop that dies at 09:01 with no
page is a loop whose death cost the night. The one exception is the page itself: if
`evidence/ops/<date>.md` cannot be written, nothing the loop did can be read, so that is the second
hard stop.

**Five minutes or the slow step is named.** An unattended command that takes twenty minutes is not
run twice, and a command that is not run twice is not a loop. The budget is 300 s; over it the page
says so and names the step that cost the time, because the fix is a slower instrument's problem and
not a mystery for the reader.

**Never `TDT_LANE` on a command line.** Every child is spawned without it (stripped, not inherited)
so a lane that exported it cannot quietly poison the loop's own measurements.

What this file cannot see: whether a green number is *right* (only that it was measured), whether a
branch's gates are the ones that would have caught its bugs (it runs the two cheap ones every lane
already runs), and whether the owner agreed with the escalation default (it proposes one and dates
it; silence is not approval).

Exit contract for `make ops` — 0 every step measured and no finding · 1 a hard failure (selftest
red, or the page cannot be written) · 2 the page was produced but at least one row is red or NOT
MEASURED, or the budget was exceeded (the tree's state is a fact, not the loop's failure) · 3 usage.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_DIR = Path("evidence/ops")
BUDGET_S = 300
OK, RED, UNMEASURED = "ok", "red", "NOT MEASURED"
EXIT_CLEAN, EXIT_HARD, EXIT_FINDING, EXIT_USAGE = 0, 1, 2, 3


# --- running one bounded command -------------------------------------------------------------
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


def run(argv: list[str], *, cwd: Path = ROOT, timeout: int = 120) -> Ran:
    """Run one command in its own process group; kill the group on timeout, never raise.

    `start_new_session` + `killpg` because `make` is a parent of `uv`, which is a parent of the
    tool: killing the direct child leaves the grandchild holding the CPU and the next step's
    measurement is wrong for a reason nobody will find. A hostile environment is a false
    measurement, so `TDT_LANE` is stripped here rather than trusted to be absent upstream.
    """
    env = {k: v for k, v in os.environ.items() if k != "TDT_LANE"}
    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            argv,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except (FileNotFoundError, NotADirectoryError) as exc:
        return Ran(code=None, seconds=0.0, missing=f"{argv[0]}: {exc}")
    try:
        out, err = proc.communicate(timeout=timeout)
        return Ran(code=proc.returncode, seconds=time.monotonic() - started, out=out, err=err)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        out, err = proc.communicate()
        return Ran(
            code=None,
            seconds=time.monotonic() - started,
            out=out or "",
            err=err or "",
            timed_out=True,
        )


def git(*args: str, cwd: Path = ROOT) -> tuple[int, str]:
    got = run(["git", *args], cwd=cwd, timeout=60)
    return (got.code if got.code is not None else 1), got.text


def target_absent(target: str) -> str:
    """Nothing, or why not: the proof that `make <target>` has no recipe on this tree (LAW-QUEUE 38).

    Read from `git show HEAD:Makefile`, not from the working file: the working Makefile is the same
    in this checkout, but the claim being made is about a *commit*, and a lane that measured inside
    a worktree once reported a target absent that had been in the base for hours.
    """
    code, text = git("show", "HEAD:Makefile")
    if code != 0:
        return ""  # could not read the Makefile at all; let the command itself be the witness
    if re.search(rf"^{re.escape(target)}:", text, re.M):
        return ""
    return (
        f"no `{target}:` recipe in Makefile at HEAD - "
        f"proved: `git show HEAD:Makefile | grep -c '^{target}:'` → 0"
    )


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
    """Map one child's exit code to a verdict, using the legend the target itself printed."""
    if ran.missing:
        return UNMEASURED, ran.missing
    if ran.timed_out:
        return RED, f"timeout {step.timeout} s"
    if ran.code == 0:
        return OK, ran.tail(1)
    if ran.code in step.unmeasured_codes:
        return UNMEASURED, f"exit {ran.code} — {ran.tail(2)}"
    return RED, f"exit {ran.code} — {ran.tail(2)}"


# --- the plan ---------------------------------------------------------------------------------
# Order is the contract. `quick` first because it prices the tree shape in ten seconds and `selftest`
# cannot see past its own dirty-tree refusal (LAW-QUEUE 41); `selftest` next because it prices every
# number after it; the landing queue
# second because a person's first question in the morning is "what can I land"; the pages third
# because they are what the queue is read against; the ledgers last because they are the only steps
# that can be cheaply re-run alone.
def plan(today: str, json_mode: bool) -> list[Step]:
    check = ["--check"] if json_mode else []
    del check  # --json is a rendering of the same run, never a different run
    return [
        Step(
            key="quick",
            title="the tree's shape in ten seconds, before the expensive ruler",
            argv=["make", "quick"],
            legend="0 no tree-shape defect · 1 a defect named in 10 s · 2 no `quick` target on "
            "this tree (prove absence: `git show <base>:Makefile | grep -c '^quick:'`)",
            # First, and cheap, because `selftest` refuses a dirty tree and a lane is always dirty:
            # that correct refusal can hide a crash behind it (LAW-QUEUE 41 — a missing `rg` sat
            # behind the refusal and the page could not read its own failure). Ten seconds of tree
            # shape runs before the 150 s ruler, so a broken tree is named before anything is spent.
            # Not a hard stop: a tree-shape defect is a finding to carry, and `selftest` is the ruler
            # whose red is the one that stops the night.
            timeout=60,
            target="quick",
        ),
        Step(
            key="selftest",
            title="every instrument answers, refuses and is invoked",
            argv=["make", "selftest", "ARGS=--allow-dirty"],
            legend="0 all answered and refused · 1 an instrument failed to answer or to refuse "
            "(hard stop) · 2 the run could not vouch: dirty tree or an empty filter",
            # `--allow-dirty` on purpose: this loop is not a landing gate and its own outputs
            # (`evidence/ops/`, the pages, `evidence/reds.jsonl`) dirty the tree it stands in. The
            # tree it measures is the tree as it is; the branch gates in step 2 are the ones that
            # need a clean tree, and they run on committed state in each branch's worktree.
            timeout=150,
            hard=True,
        ),
        Step(
            key="land",
            title="the ordered landing queue (measure only: merges nothing)",
            argv=None,
            legend="LANDABLE (n) counts branches green on a scratch merge; nothing is merged",
            timeout=90,
        ),
        Step(
            key="report",
            title="regenerate the product page, then check it",
            argv=["make", "report"],
            legend="0 every fact measured · 1 --check found drift · 2 a fact it could not measure",
            timeout=90,
            writes="harness/report/report.{html,md}",
        ),
        Step(
            key="scorecard",
            title="regenerate the harness page, then check it",
            argv=["make", "scorecard"],
            legend="0 every fact measured · 2 could not measure · under --check: 1 drift",
            timeout=90,
            writes="harness/scorecard/scorecard.{html,md}",
        ),
        Step(
            key="life",
            title="regenerate the lane-life page, then check it",
            argv=["make", "life", "ARGS=--no-append"],
            legend="0 measured · 2 no log to measure at all",
            timeout=60,
            # `--no-append` on purpose: appending tonight's row is the recording step's decision, not
            # the loop's. A loop that writes its own history cannot be re-run to check itself, and
            # the whole value of step 3 is that the same tree renders the same page twice.
        ),
        Step(
            key="reds",
            title="refresh the reds ledger and read its open count",
            argv=["make", "reds"],
            legend="0 nothing open · 1 an untracked, open or expired red · 2 it could not vouch "
            "for itself",
            timeout=200,
            writes="evidence/reds.jsonl",
        ),
        Step(
            key="claims",
            title="the claim register: Brier score and open predictions",
            argv=["make", "claims", "ARGS=--check --score"],
            legend="0 every claim falsifiable · 1 a claim with no falsifier, no expiry or no "
            "evidence",
            timeout=60,
        ),
        Step(
            key="flakes",
            title="the flake ledger, when this tree has one",
            argv=["make", "flakes"],
            legend="0 measured · 1 a flake is open",
            timeout=60,
            target="flakes",
        ),
        Step(
            key="page",
            title=f"write {PAGE_DIR}/{today}.md",
            argv=None,
            legend="20 lines: what ran, what is green, three numbers, the queue, the owner's list",
            hard=True,
        ),
    ]


# --- step 2: the landing queue ----------------------------------------------------------------
QUEUE_RE = re.compile(r"^origin/land/queue(\d+)$")


def queue_tip() -> tuple[str, str, list[str]]:
    """The newest `origin/land/queueN` that exists, its sha, and every candidate name.

    Reading the highest number rather than a hardcoded one is the difference between a loop that
    survives a landing night and one that silently measures a stale tip: queue6 arriving should be
    a row on the page, not an edit to this file.
    """
    code, out = git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/land/")
    if code != 0:
        return "", "", []
    refs = sorted(
        (int(m.group(1)), r.removeprefix("refs/remotes/"))
        for raw in out.split()
        if (m := QUEUE_RE.match(raw.removeprefix("refs/remotes/")))
        for r in [raw]
    )
    if not refs:
        return "", "", []
    newest = refs[-1][1]
    sha_code, sha = git("rev-parse", "--short=9", newest)
    if sha_code != 0:
        return newest, "", []
    ahead_code, names = git("branch", "-r", "--no-merged", newest)
    candidates = [n.strip() for n in names.splitlines() if n.strip() and n.strip() != "origin/HEAD"]
    return newest, sha.strip(), candidates


def merge_free(tip: str, branch: str) -> tuple[bool | None, str]:
    """Does `git merge-tree` merge this branch into the tip with no conflict?

    `merge-tree --write-tree` is the scratch merge: it computes the tree in the object store and
    writes nothing to any working tree. That is the one property that lets the loop answer "would
    this land cleanly" without creating the state a person has to clean up at 04:00.
    """
    code, out = git("merge-tree", "--write-tree", "--name-only", tip, branch)
    if code == 0:
        return True, "clean"
    if code == 1:
        files = [r for r in out.splitlines()[1:] if r.strip()][:3]
        return False, "conflict: " + ", ".join(files) if files else "conflict"
    return None, f"merge-tree exit {code} — {out.strip().splitlines()[:1]}"


def worktrees() -> dict[str, Path]:
    """branch name -> worktree path, so the gates run where the branch actually lives."""
    code, out = git("worktree", "list", "--porcelain")
    found: dict[str, Path] = {}
    path = ""
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line.startswith("branch refs/heads/") and path:
            found[line[len("branch refs/heads/") :]] = Path(path)
    return found


def branch_gates(branch: str, base: str, where: Path, budget: int) -> tuple[str, str]:
    """The two cheap gates every lane already runs, on the branch's own worktree.

    Not the full suite, deliberately: a per-branch suite would blow the five-minute budget on the
    third branch and the loop would report numbers about other people's commits. `check_sizes` and
    `static_delta` are the two that answer "did *this* branch break something", in seconds, and both
    are named in the nightly standard. Anything they cannot see is printed as NOT MEASURED rather
    than implied green.
    """
    started = time.monotonic()
    for label, argv in (
        ("sizes", ["uv", "run", "python", "scripts/check_sizes.py", "--changed", base, "--quiet"]),
        ("static", ["uv", "run", "python", "scripts/static_delta.py", "--base", base]),
    ):
        left = budget - int(time.monotonic() - started)
        if left <= 5:
            return UNMEASURED, "budget spent before " + label
        ran = run(argv, cwd=where, timeout=left)
        if ran.missing:
            return UNMEASURED, f"{label}: {ran.missing}"
        if ran.timed_out:
            return UNMEASURED, f"{label}: timeout {left} s"
        if ran.code != 0:
            return RED, f"{label}: {ran.tail(1)}"
    return OK, "sizes + static_delta"


def landing_queue(budget: int) -> Measure:
    """Ordered, reasoned, and measured — never landed."""
    started = time.monotonic()
    tip, sha, candidates = queue_tip()
    if not tip:
        return Measure("land", UNMEASURED, 0.0, "no origin/land/queueN ref", {})
    rows: list[dict[str, object]] = []
    trees = worktrees()
    for name in candidates:
        ahead_code, ahead = git("rev-list", "--count", f"{tip}..{name}")
        count = int(ahead) if ahead_code == 0 and ahead.strip().isdigit() else -1
        free, why = merge_free(tip, name) if count > 0 else (None, "already in the tip")
        local = name.removeprefix("origin/")
        where = trees.get(local)
        gate, gate_why = UNMEASURED, "no worktree for this branch"
        if free and where is not None:
            gate, gate_why = branch_gates(local, tip, where, budget)
        elif free and where is None:
            gate_why = f"no worktree (looked for {local})"
        verdict = (
            "LANDABLE"
            if free and gate == OK
            else "MERGEABLE, gates NOT MEASURED"
            if free and gate == UNMEASURED
            else "RED gates"
            if free and gate == RED
            else "CONFLICT"
            if free is False
            else "SKIP"
        )
        rows.append(
            {
                "branch": name,
                "ahead": count,
                "merge": why,
                "gates": gate,
                "gates_detail": gate_why,
                "verdict": verdict,
            }
        )
    # The order a lander takes them: fewest commits first (the cheapest review to read), then by
    # name so two runs of the loop print the same order.
    rows.sort(key=lambda r: (9_999 if r["ahead"] < 0 else r["ahead"], str(r["branch"])))
    landable = sum(1 for r in rows if r["verdict"] == "LANDABLE")
    return Measure(
        "land",
        OK,
        time.monotonic() - started,
        f"{tip} @ {sha} · {len(rows)} ahead · LANDABLE ({landable})",
        {"tip": tip, "sha": sha, "rows": rows, "landable": landable, "candidates": len(rows)},
    )


# --- what each step's text means for the page -------------------------------------------------
SELFTEST_REDS = re.compile(r"(\d+)\s+red", re.I)
SELFTEST_INSTRUMENTS = re.compile(r"(\d+)\s+instruments", re.I)
REDS_OPEN = re.compile(r"open[^\n]*?(\d+)", re.I)
BRIER = re.compile(r"Brier[^\n]*?([0-9]*\.[0-9]+)", re.I)


def selftest_facts(ran: Ran) -> dict[str, object]:
    """The two counts the page needs: how many instruments were judged, and how many are red.

    A green run prints no "N red(s)" line, which read as `NOT MEASURED (no count on the selftest
    summary)` for a run that had just proved every instrument answers. Zero is the right number
    when the target says `exit 0`; the absence of a red line is the count.
    """
    text = ran.text
    reds = SELFTEST_REDS.search(text)
    if reds:
        count: int | None = int(reds.group(1))
    elif ran.code == 0:
        count = 0
    else:
        count = None
    instruments = SELFTEST_INSTRUMENTS.search(text)
    return {
        "reds": count,
        "instruments": int(instruments.group(1)) if instruments else None,
        "summary": ran.tail(1),
    }


def reds_facts(ran: Ran) -> dict[str, object]:
    text = ran.text
    found = REDS_OPEN.search(text)
    return {"open": int(found.group(1)) if found else None, "summary": ran.tail(1)}


def claims_facts(ran: Ran) -> dict[str, object]:
    text = ran.text
    brier = BRIER.search(text)
    open_count = len([ln for ln in text.splitlines() if re.match(r"^\s*[A-Za-z0-9_.-]+/\S+\s", ln)])
    return {
        "brier": float(brier.group(1)) if brier else None,
        "open": open_count or None,
        "summary": ran.tail(1),
    }


# --- the page ---------------------------------------------------------------------------------
def three_numbers(measures: dict[str, Measure]) -> list[str]:
    """The three numbers that moved, and an honest absence for each one it could not read."""
    rows = []
    selftest = measures.get("selftest")
    if selftest and selftest.facts.get("reds") is not None:
        judged = selftest.facts.get("instruments")
        rows.append(
            f"instrument reds: {selftest.facts['reds']}"
            + (f" of {judged} judged" if judged is not None else "")
        )
    else:
        rows.append("instrument reds: NOT MEASURED (no count on the selftest summary)")
    reds = measures.get("reds")
    rows.append(
        "open reds: "
        + (
            str(reds.facts["open"])
            if reds and reds.facts.get("open") is not None
            else "NOT MEASURED (ledger printed no open count)"
        )
    )
    claims = measures.get("claims")
    rows.append(
        "claims Brier: "
        + (
            f"{claims.facts['brier']}"
            if claims and claims.facts.get("brier") is not None
            else "NOT MEASURED (no scored claim yet)"
        )
    )
    return rows


def escalations(measures: dict[str, Measure], queue: Measure, today: str) -> list[str]:
    """What needs the owner: one line each, with the reversible default and the date it takes.

    A default is only reversible if it moves nothing outside this tree: printing, keeping and
    measuring are all reversible; merging, reverting and deleting are not. Silence must never be
    approval, so every row names the day the default happens.
    """
    later = (datetime.fromisoformat(today) + timedelta(days=2)).date().isoformat()
    rows: list[str] = []
    ruler = measures.get("selftest")
    if ruler is not None and ruler.status == RED:
        # First, because every number below this page came from a ruler that failed. A stopped run
        # used to open with "0 landable of 0 ahead", which is a confident claim about a queue it
        # never measured -- the exact slop the standard bans.
        reds = ruler.facts.get("reds")
        rows.append(
            f"**The ruler is broken: {reds if isinstance(reds, int) else 'an instrument'}"
            f" red{'' if reds == 1 else 's'} at step 1, so the loop stopped and nothing below it "
            "was measured.** A red instrument is its owner's to fix; the loop will not touch it. "
            f"*If unanswered by {later}, I take option A:* fix the cheapest named instrument "
            "first (a stale manifest row costs one line; a crash costs a lane) and re-run "
            "`make ops`."
        )
    if queue.detail == "not reached":
        rows.append(
            "**The landing queue was not measured.** The loop stopped before step 2, so this "
            "page can say nothing about what is landable. *If unanswered by "
            f"{later}, I take option A:* run `make ops` again once the ruler is green; landing "
            "nothing in the meantime is reversible and landing on a guess is not."
        )
    else:
        landable = queue.facts.get("landable", 0)
        rows.append(
            f"**The landing queue: {landable} landable of "
            f"{queue.facts.get('candidates', 0)} ahead.** A merge is a person's decision and the "
            f"loop will not take it. *If unanswered by {later}, I take option A:* take "
            f"`land-batch`'s next six and paste their gates — the batch is the same six a person "
            f"would pick, and printing their gates is reversible; the merge stays the person's."
        )
    blocked = [
        r
        for r in queue.facts.get("rows", [])
        if isinstance(r, dict) and r.get("verdict") != "LANDABLE"
    ]
    if blocked:
        names = ", ".join(f"`{r['branch']}`" for r in blocked[:3])
        rows.append(
            f"**{len(blocked)} branch(es) ahead are not landable** ({names}). Why is on the queue "
            f"table. *If unanswered by {later}, I take option A:* leave them unlanded and rebase "
            f"none — a stale branch costs a review, a bad rebase costs the branch."
        )
    unmeasured = [m for m in measures.values() if m.status == UNMEASURED]
    if unmeasured:
        rows.append(
            f"**{len(unmeasured)} step(s) could not be measured** "
            f"({', '.join('`' + m.key + '`' for m in unmeasured)}). Each carries its reason above. "
            f"*If unanswered by {later}, I take option A:* keep the reason on the page and fix the "
            f"cheapest instrument first, not the loudest."
        )
    reds = measures.get("reds")
    if reds and reds.status == RED:
        rows.append(
            "**The reds ledger has an open or expired row.** Fixing it means touching a test or a "
            "ledger entry, and the loop will not edit either. *If unanswered by "
            f"{later}, I take option A:* leave the entry open and unchanged — an accepted red "
            "with an owner is not made greener by being deleted."
        )
    return rows


def what_ran(rows: list[Measure]) -> list[str]:
    """One line for what is green, then one line per step that is not.

    The page is read at 06:00 by someone deciding whether to open the laptop. Nine green rows all
    saying `ok` spend nine lines to say one thing; the reader needs the names of what answered and
    the reason for anything that did not. `--json` still carries every row in order.
    """
    green = [m for m in rows if m.status == OK]
    rest = [m for m in rows if m.status != OK]
    lines = []
    if green:
        lines.append(
            f"- green ({len(green)} of {len(rows)}): " + ", ".join(f"`{m.key}`" for m in green)
        )
    lines += [f"- `{m.key}` {m.status} {m.seconds:.1f} s — {m.detail}" for m in rest]
    return lines


def render(
    today: str,
    measures: list[Measure],
    queue: Measure,
    seconds: float,
    head: str,
    budget_note: str = "",
) -> str:
    """A page a person reads with coffee: 5 sections, one line per step, hard caps on the rows.

    The caps are the point. Every row exists (`--json` carries all of them), but the page keeps
    the three queue rows a lander can act on and the three owner rows a person must answer: a
    page that lists ten branches is a page nobody finishes, and this is read at 06:00 by someone
    deciding whether to open the laptop at all.
    """
    by_key = {m.key: m for m in measures}
    rows = [m for m in measures if m.key != "page"]
    worst = (
        RED
        if any(m.status == RED for m in rows)
        else UNMEASURED
        if any(m.status == UNMEASURED for m in rows)
        else OK
    )
    slowest = max(rows, key=lambda m: m.seconds) if rows else None
    page = by_key.get("page")
    written = f" · page {page.detail}" if page and page.facts.get("path") else ""
    lines = [
        f"# ops — {today} · verdict **{worst}** · {seconds:.0f} s of {BUDGET_S} s"
        + (f" · slowest `{slowest.key}` {slowest.seconds:.0f} s" if slowest else ""),
        f"`make ops` on `{head}` · queue {queue.detail} · merges nothing{written}",
        *([budget_note] if budget_note else []),
        "",
        "## What ran",
        *what_ran(rows),
        "",
        "## The three numbers that moved — " + " · ".join(three_numbers(by_key)),
        "",
    ]
    queue_rows = [r for r in queue.facts.get("rows", []) if isinstance(r, dict)]
    # Landable first: the morning question is "what can I land", and this page used to open with
    # three branches that cannot. Ordering is a decision about the reader, not about the branch.
    queue_rows.sort(key=lambda r: (r.get("verdict") != "LANDABLE", -int(r.get("ahead", 0))))
    shown, rest = queue_rows[:2], max(0, len(queue_rows) - 2)
    lines.append(
        "## The landing queue (measured, never merged) — "
        + (
            "not measured: the loop stopped before step 2"
            if queue.detail == "not reached"
            else f"{queue.facts.get('landable', 0)} landable of "
            f"{queue.facts.get('candidates', len(queue_rows))} ahead"
            + (f", +{rest} more in `--json`" if rest else "")
        )
    )
    for row in shown:
        # Cap the row: the third branch's git conflict dump ran to 800 characters and pushed the
        # owner's list off the page. The full text stays in `--json`, which is where a lander who
        # wants the conflict paths goes; the page keeps the decision.
        why = f"{row['merge']}, gates {row['gates']} ({row['gates_detail']})"
        if len(why) > 160:
            why = why[:157].rstrip(", ;") + "…"
        lines.append(
            f"- `{row['branch']}` — **{row['verdict']}**: {row['ahead']} ahead, {why}"
        )
    lines += ["", "## What needs the owner"]
    escalations_ = escalations(by_key, queue, today)
    lines += [f"{i}. {row}" for i, row in enumerate(escalations_[:3], 1)]
    if len(escalations_) > 3:
        lines.append(f"4. +{len(escalations_) - 3} more in `--json`")
    return "\n".join(lines) + "\n"


# --- the loop ---------------------------------------------------------------------------------
@dataclass
class Outcome:
    measures: list[Measure]
    queue: Measure
    seconds: float
    head: str
    code: int


def loop(
    *,
    dry_run: bool,
    page_dir: Path | None = None,
    today: str | None = None,
    keep_going: bool = False,
) -> Outcome:
    """Run the plan in order. The only two hard stops are named in `plan()` and the docstring."""
    today = today or datetime.now(UTC).date().isoformat()
    page_dir = page_dir or (ROOT / PAGE_DIR)
    head_code, head = git("rev-parse", "--short=9", "HEAD")
    head = head.strip() if head_code == 0 else "unknown"
    steps = plan(today, json_mode=False)

    if dry_run:
        return Outcome([], Measure("land", OK, 0.0, ""), 0.0, head, EXIT_CLEAN)

    started = time.monotonic()
    measures: list[Measure] = []
    queue = Measure("land", UNMEASURED, 0.0, "not reached")
    hard_stop: str = ""
    warnings: list[str] = []
    for step in steps:
        if step.key == "page":
            continue
        if step.key == "land":
            queue = landing_queue(budget=45)
            measures.append(queue)
            continue
        if step.target:
            absent = target_absent(step.target)
            if absent:
                measures.append(Measure(step.key, UNMEASURED, 0.0, absent, {}))
                continue
        ran = run(step.argv or [], timeout=step.timeout)
        status, detail = status_of(step, ran)
        facts: dict[str, object] = {}
        if step.key == "selftest":
            facts = selftest_facts(ran)
            # The instrument's own printed count outranks its exit code, because a `2` ("could not
            # vouch: dirty tree") can be reported *by a run that already judged 3 instruments red*.
            # That is LAW-QUEUE 41 exactly -- a correct refusal masking another refusal -- and it
            # made the halt unfireable: `make ops` on a dirty worktree saw `exit 2` here, called it
            # NOT MEASURED, and spent 20 s producing numbers from a ruler it had been told was
            # broken. Three reds is a red no matter which code carries it.
            red = facts.get("reds")
            if isinstance(red, int) and red > 0:
                status = RED
                detail = f"exit {ran.code} — {red} red(s): {ran.tail(2)}"
        elif step.key == "reds":
            facts = reds_facts(ran)
        elif step.key == "claims":
            facts = claims_facts(ran)
        measure = Measure(step.key, status, ran.seconds, detail, facts)
        if step.key in {"report", "scorecard", "life"} and status == OK:
            measure = with_check(step, measure)
        measures.append(measure)
        if step.hard and status == RED:
            if not keep_going:
                hard_stop = f"`{step.key}` is red — {detail}"
                break
            # The person's override: the four pages below are worth having even with a red ruler,
            # as long as the first line of the page says the ruler is red. Never the default --
            # an unattended loop that runs past a broken instrument reports numbers nobody can use.
            continued = f"RULER RED, continued on request — `{step.key}` {detail}"
            measures.append(Measure("continued", RED, 0.0, continued, {}))
            warnings.append(continued)

    # The budget is the sum of what the steps reported, floored by the wall clock: a step knows its
    # own duration best (and a killed grandchild still spent its time), while the wall clock is the
    # floor that no accounting can undercut. Taking the larger of the two can only over-report,
    # which is the direction that keeps the 300 s promise honest.
    seconds = max(time.monotonic() - started, sum(m.seconds for m in measures))
    page_measure, code = write_page(
        today, measures, queue, seconds, head, page_dir, hard_stop, warnings
    )
    measures.append(page_measure)
    if hard_stop:
        code = EXIT_HARD
    return Outcome(measures, queue, seconds, head, code)


def with_check(step: Step, measure: Measure) -> Measure:
    """Run the same target with `--check`, so the page is proven to match what it regenerated."""
    if step.key == "life":
        # `life` has no `--check`; its proof is the cut it prints (sha256 + bytes) and `--no-append`
        # leaving the log alone. Reporting that as "no check" is cheaper than inventing one.
        return Measure(
            step.key,
            measure.status,
            measure.seconds,
            measure.detail + " · no --check on this target (it prints its cut)",
            measure.facts,
        )
    ran = run([*step.argv, "ARGS=--check"], timeout=step.timeout)
    status, detail = status_of(step, ran)
    total = measure.seconds + ran.seconds
    if status == OK:
        return Measure(step.key, OK, total, measure.detail + " · --check agrees", measure.facts)
    return Measure(step.key, status, total, measure.detail + f" · --check: {detail}", measure.facts)


def write_page(
    today: str,
    measures: list[Measure],
    queue: Measure,
    seconds: float,
    head: str,
    page_dir: Path,
    hard_stop: str,
    warnings: list[str] | None = None,
) -> tuple[Measure, int]:
    """Write the page. Failing to write it is the second and last hard stop."""
    started = time.monotonic()
    if hard_stop:
        # A stopped loop still owes a page: the reason it stopped is the most valuable line of the
        # night, and a page that only exists when everything worked is a page nobody trusts.
        measures = [
            *measures,
            Measure("stopped", RED, 0.0, hard_stop, {}),
        ]
    rows = [m for m in measures if m.key != "page"]
    over = seconds > BUDGET_S
    budget_note = ""
    if over:
        slowest = max(rows, key=lambda m: m.seconds)
        budget_note = (
            f"**OVER BUDGET {seconds:.0f} s > {BUDGET_S} s — slowest `{slowest.key}` "
            f"{slowest.seconds:.0f} s.** The promise is a loop that can run twice; the fix is in "
            f"that instrument, not in the budget."
        )
    text = render(today, measures, queue, seconds, head, budget_note)
    if warnings:
        note = "\n".join(f"**{w}**" for w in warnings)
        text = text.replace("\n\n## What ran", "\n" + note + "\n\n## What ran", 1)
    try:
        page_dir.mkdir(parents=True, exist_ok=True)
        path = page_dir / f"{today}.md"
        path.write_text(text, encoding="utf-8")
    except OSError as exc:
        return Measure("page", RED, time.monotonic() - started, f"cannot write: {exc}", {}), (
            EXIT_HARD
        )
    if over:
        return (
            Measure(
                "page",
                UNMEASURED,
                time.monotonic() - started,
                f"{path.name} written · OVER BUDGET {seconds:.0f} s > {BUDGET_S} s — slowest "
                f"`{slowest.key}` {slowest.seconds:.0f} s",
                {"path": str(path), "lines": text.count(chr(10))},
            ),
            EXIT_FINDING,
        )
    verdict = EXIT_CLEAN
    if any(m.status != OK for m in rows):
        verdict = EXIT_FINDING
    return (
        Measure(
            "page",
            OK,
            time.monotonic() - started,
            f"{path.name} written · {text.count(chr(10))} lines",
            {"path": str(path), "lines": text.count(chr(10)), "text": text},
        ),
        verdict,
    )


# --- CLI --------------------------------------------------------------------------------------
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops", description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true", help="print the plan in order; run nothing")
    p.add_argument("--json", action="store_true", help="the same facts as data")
    p.add_argument(
        "--check",
        action="store_true",
        help="fail when the page cannot be produced; a missing source stays NOT MEASURED",
    )
    p.add_argument(
        "--continue",
        dest="keep_going",
        action="store_true",
        help="run past a red step 1 and stamp the page RULER RED (a person's override, never the "
        "default)",
    )
    p.add_argument("--today", help="the page's date (YYYY-MM-DD); for tests")
    p.add_argument("--page-dir", type=Path, help="where to write the page; for tests")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    today = args.today or datetime.now(UTC).date().isoformat()
    if args.dry_run:
        steps = plan(today, json_mode=args.json)
        if args.json:
            print(json.dumps([{"key": s.key, "runs": s.shown()} for s in steps], indent=2))
            return EXIT_CLEAN
        print(f"ops --dry-run · {len(steps)} steps · nothing is run, nothing is written")
        for i, step in enumerate(steps, 1):
            stop = " [STOP: hard failure]" if step.hard else ""
            writes = f" → {step.writes}" if step.writes else ""
            print(f"{i}. {step.key:<9} {step.shown()}{writes}{stop}")
            print(f"   {step.title} · timeout {step.timeout} s")
            print(f"   legend: {step.legend}")
        print(f"budget: {BUDGET_S} s total; over it the page names the slowest step")
        print("never: merge, revert, delete — the loop measures, regenerates and reports")
        return EXIT_CLEAN

    outcome = loop(
        dry_run=False, page_dir=args.page_dir, today=today, keep_going=args.keep_going
    )
    page = outcome.measures[-1]
    if args.json:
        print(
            json.dumps(
                {
                    "date": today,
                    "head": outcome.head,
                    "seconds": round(outcome.seconds, 1),
                    "budget": BUDGET_S,
                    "exit": outcome.code,
                    "steps": [
                        {
                            "key": m.key,
                            "status": m.status,
                            "seconds": round(m.seconds, 1),
                            "detail": m.detail,
                            "facts": m.facts,
                        }
                        for m in outcome.measures
                    ],
                    "queue": outcome.queue.facts,
                },
                indent=2,
            )
        )
        return outcome.code
    for m in outcome.measures:
        print(f"{m.key:<9} {m.status:<12} {m.seconds:6.1f} s  {m.detail}")
    print(f"total     {outcome.seconds:6.1f} s of {BUDGET_S} s")
    if args.check:
        # `--check` asks one question: can this loop still produce its page? A source it could not
        # read is NOT MEASURED and printed above; only an unproducible page is a failure.
        producible = page.status == OK
        print(f"check: {'page produced' if producible else 'page NOT produced'} — {page.detail}")
        return EXIT_CLEAN if producible else EXIT_HARD
    text = page.facts.get("text")
    if isinstance(text, str):
        print()
        print(text, end="")
    return outcome.code


if __name__ == "__main__":
    sys.exit(main())
