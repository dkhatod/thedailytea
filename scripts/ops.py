"""`make ops` — the unattended night's one command: measure, regenerate, report. Never land.

The lane loop had no first command. A person woke up, typed six targets in an order held in
their head, read four pages, and decided what to land. G4's first step is to make that order a
file: **one command that runs the instruments in order, stops on the hard failure, and writes the
page a person reads with coffee.**

    make ops                    # run the loop, write evidence/ops/<date>.md, print the page
    make ops ARGS=--dry-run     # the plan, in order, with what each step writes--runs nothing
    make ops ARGS=--json        # the same facts as data, for another tool
    make ops ARGS=--check       # prove the page can be produced, and WRITE NOTHING (see below)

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

**A check never writes.** `make ops ARGS=--check` runs the same steps, renders the same page and
puts it nowhere: `main` used to read `args.check` *after* `write_page` had run, so the check dirtied
the tree it was checking -- and then `reds`, which refuses a dirty tree, refused. That is LAW-QUEUE
52 seen a second time, in the file that quotes it. The row now says `NOT written (--check)`.

**Order is LAW-QUEUE 58.** a step that refuses a dirty tree runs before the steps that dirty it.
`reap` first (an orphaned suite is work already on the machine), `quick` and `selftest` next, then
the landing queue, then **`reds` and `scorecard` before the three page writers** -- `reds` refuses a
dirty tree, and every page step below it regenerates a tracked file, so a `reds` placed after them
was structurally NOT MEASURED on any night a page changed.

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
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ops_page import (  # pyrefly: ignore[missing-import]
    claims_facts,
    reds_facts,
    render,
    selftest_facts,
)
from ops_types import (  # pyrefly: ignore[missing-import]
    BUDGET_S,
    EXIT_CLEAN,
    EXIT_FINDING,
    EXIT_HARD,
    OK,
    PAGE_DIR,
    RED,
    ROOT,
    UNMEASURED,
    Measure,
    Ran,
    Step,
    status_of,
)


# --- running one bounded command -------------------------------------------------------------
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
        proc = subprocess.Popen(  # noqa: S603 - argv is this file's own list, never a shell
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
    """Nothing, or why not: proof that `make <target>` has no recipe here (LAW-QUEUE 38).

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


# --- the plan ---------------------------------------------------------------------------------
# Order is the contract, and the contract is LAW-QUEUE 58: a step that refuses a dirty tree runs
# before the steps that dirty it. `reap` first (an orphaned suite is work already on the machine);
# `quick` next, because it prices the tree shape in ten seconds and `selftest` cannot see past its
# own dirty-tree refusal (LAW-QUEUE 41); `selftest` next because it prices every number after it;
# the landing queue after that, because a person's first morning question is "what can I land";
# **then `reds` and `scorecard`, both before the pages that write** -- `reds` refuses a dirty tree
# (one line edit -> exit 2 in 0.1 s) and every step below it regenerates a tracked page, so a
# `reds` placed after them was structurally NOT MEASURED on any night a page changed (§52's second
# sighting, and this plan was it); then the three page writers; the ledgers last because they are
# the only steps that can be cheaply re-run alone.
def plan(today: str, json_mode: bool) -> list[Step]:
    check = ["--check"] if json_mode else []
    del check  # --json is a rendering of the same run, never a different run
    return [
        Step(
            key="reap",
            title="end the test trees whose lane is gone, before anything measures",
            argv=["make", "reap", "ARGS=--execute"],
            legend="0 nothing to reap, or the orphans named were ended · 1 a candidate the "
            "reaper could not end (survived SIGKILL) · 2 usage",
            # FIRST, and before the ruler, for the mechanism it exists for: a killed agent
            # reparents its pytest tree to launchd and the tree keeps running (LAW-QUEUE 60), so
            # every step below would be measured on a machine already carrying work from lanes that
            # stopped. `--execute` because this loop is the supervisor; the reaper's own guard is
            # that a process under a LIVE claim is never touched, and a rule-2 row (a quiet
            # worktree, the weaker witness) is spared for a person to name.
            timeout=120,
            target="reap",
        ),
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
            # Not a hard stop: a tree-shape defect is a finding to carry, and `selftest` is the
            # ruler whose red is the one that stops the night.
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
            key="reds",
            title="refresh the reds ledger and read its open count",
            argv=["make", "reds"],
            legend="0 nothing open · 1 an untracked, open or expired red · 2 it could not vouch "
            "for itself",
            timeout=200,
            writes="evidence/reds.jsonl",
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
            key="report",
            title="regenerate the product page, then check it",
            argv=["make", "report"],
            legend="0 every fact measured · 1 --check found drift · 2 a fact it could not measure",
            timeout=90,
            writes="harness/report/report.{html,md}",
        ),
        Step(
            key="life",
            title="regenerate the lane-life page, then check it",
            argv=["make", "life", "ARGS=--no-append"],
            legend="0 measured · 2 no log to measure at all",
            timeout=60,
            # `--no-append` on purpose: appending tonight's row is the recording step's decision,
            # not the loop's. A loop that writes its own history cannot be re-run to check itself,
            # and the whole value of step 3 is that the same tree renders the same page twice.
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
    _ahead_code, names = git("branch", "-r", "--no-merged", newest)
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
    _code, out = git("worktree", "list", "--porcelain")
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
    # name so two runs of the loop print the same order. `ahead` arrives as `object` from a JSON
    # row, so it is coerced once here rather than trusted to be an int.
    def commits(row: dict[str, object]) -> int:
        try:
            return int(str(row.get("ahead", 0)))
        except ValueError:
            return 0

    rows.sort(key=lambda r: (9_999 if commits(r) < 0 else commits(r), str(r["branch"])))
    landable = sum(1 for r in rows if r["verdict"] == "LANDABLE")
    return Measure(
        "land",
        OK,
        time.monotonic() - started,
        f"{tip} @ {sha} · {len(rows)} ahead · LANDABLE ({landable})",
        {"tip": tip, "sha": sha, "rows": rows, "landable": landable, "candidates": len(rows)},
    )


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
    write: bool = True,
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
        today, measures, queue, seconds, head, page_dir, hard_stop, warnings, write=write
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
    *,
    write: bool = True,
) -> tuple[Measure, int]:
    """Write the page. Failing to write it is the second and last hard stop.

    `write=False` is `--check`: the page is rendered and its row is reported, and nothing reaches
    the disk. A check with a writer's name dirtied the tree it was checking -- and then `reds`,
    which refuses a dirty tree, refused -- which is LAW-QUEUE 52 seen a second time.
    """
    started = time.monotonic()
    if hard_stop:
        # A stopped loop still owes a page: the reason it stopped is the most valuable line of the
        # night, and a page that only exists when everything worked is a page nobody trusts.
        measures = [
            *measures,
            Measure("stopped", RED, 0.0, hard_stop, {}),
        ]
    rows = [m for m in measures if m.key != "page"]
    slowest = max(rows, key=lambda m: m.seconds) if rows else None
    over = seconds > BUDGET_S
    budget_note = ""
    if over and slowest is not None:
        budget_note = (
            f"**OVER BUDGET {seconds:.0f} s > {BUDGET_S} s — slowest `{slowest.key}` "
            f"{slowest.seconds:.0f} s.** The promise is a loop that can run twice; the fix is in "
            f"that instrument, not in the budget."
        )
    text = render(today, measures, queue, seconds, head, budget_note)
    if warnings:
        note = "\n".join(f"**{w}**" for w in warnings)
        text = text.replace("\n\n## What ran", "\n" + note + "\n\n## What ran", 1)
    path = page_dir / f"{today}.md"
    if not write and path.parent.exists() and not path.parent.is_dir():
        # The one way a page is unproducible that `--check` can still see without writing: the
        # directory that would receive it is not a directory. Rendering succeeded, so this is not a
        # failure of the run -- it is the shape of the tree tonight's *writer* would fail on.
        return Measure(
            "page", RED, time.monotonic() - started, f"cannot write: {path.parent} is not a dir", {}
        ), (EXIT_HARD)
    if write:
        try:
            page_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        except OSError as exc:
            return Measure(
                "page", RED, time.monotonic() - started, f"cannot write: {exc}", {}
            ), (EXIT_HARD)
    # The row's wording is the proof a reader has: a page that was not written must never print
    # the words "written", or `--check` reads like a run that produced tonight's page.
    spoke = f"{path.name} written" if write else f"{path.name} NOT written (--check)"
    if over:
        return (
            Measure(
                "page",
                UNMEASURED,
                time.monotonic() - started,
                f"{spoke} · OVER BUDGET {seconds:.0f} s > {BUDGET_S} s — slowest "
                f"`{slowest.key}` {slowest.seconds:.0f} s"
                if slowest
                else f"{spoke} · OVER BUDGET {seconds:.0f} s > {BUDGET_S} s",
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
            f"{spoke} · {text.count(chr(10))} lines",
            {"path": str(path), "lines": text.count(chr(10)), "text": text, "written": write},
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
        dry_run=False,
        page_dir=args.page_dir,
        today=today,
        keep_going=args.keep_going,
        write=not args.check,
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
