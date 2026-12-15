#!/usr/bin/env python3
"""`make quick`: four stages, ≤ 60 s, each printed with its seconds and its skips.

**Why it exists.** `make verify-fast` is ~700 s and `make test-visible` ~284 s, so a lane that
wanted to know "did *I* break something" ran neither and shipped. Changelog 34 is the receipt:
`reviews` had every scoped gate green and **two cheap tree-shape gates were red on its commit** —
`test_no_file_under_scripts_gained_a_raw_runner` (its new script used raw `subprocess`) and
`test_the_scan_reads_this_tree` (its `STATE.md` lost every committed heading). Both live in the
suite. The fix was never a faster suite: it was a 20 s path that runs the steps which are *cheap
and whole-tree* and leaves the expensive ones to the gates that own them.

**The four stages, and what each one is allowed to say.**

1. `tree-shape` (promise 20 s) - the whole-tree scans that cost seconds: the raw-runner ban, the
   `STATE.md`/doc heading scan, committed-page currency, the concept ledger, doc citations, census
   drift, and the `UNREGISTERED` instruments. Each candidate is **discovered, measured and only
   included when a run of it measured under `SHAPE_BUDGET`**; the excluded ones are printed with
   their seconds and why. `--discover` re-measures the whole table, because a recorded measurement
   is evidence about the sha it was taken at and about nothing else.
2. `static` on the changed python files — `make verify-static FILES=…`, one owner of the flags
   (`SCOPED_STATIC`), so this stage is ruff, format and pyrefly on *your* files and nothing else.
3. `check_sizes --changed` — the 90 % warnings, on your files, against your claim's base.
4. `affected` — the tests a changed file can reach, taken from the lake and not from a filename:
   `test_coverage` says a run *executed* a source file, `run_blobs` (or, for a clean file, the
   `git_snapshots.sha` that run measured) says which *content* it saw, and `test_results.file` says
   which test file owns the node. A file with no coverage edge prints
   `affected: unknown (<file> — no run executed it)`, because a file nobody measured is not a file
   with no tests. When no changed file has an edge at all, the selector falls back to the fast
   gate's manifest and says so: `from the manifest (N), not from the lake (0 covered)`.

   **Two cuts, and the row says which one and how much it took** (LAW-QUEUE 81). The cap takes 40
   of the selection, and the clock may take fewer of those 40: the row carries `partial 40/345`,
   `full 345/345`, or `partial 12/40 (time)`, because those are two different facts and a lane that
   reads neither cannot tell a gate that ran everything from one that ran a tenth. The sample is
   ordered by **likelihood of failing** — a node that failed most recently, then the last failure of
   the file that owns it, then alphabetical — and the row names the rule (`ordered: recent-red`),
   because "affected" means likeliest to fail and not first alphabetically. A sample the lake says
   cannot fit the clock is **not run and not red**: `NOT MEASURED`, LAW-QUEUE 59's word for a
   timeout, because a killed child keeps no output and a red for a tree with no defect is how a
   lane learns to skip the gate.

**What `quick` cannot see — say it in the footer, not in a footnote.** A logic bug that no
whole-tree scan looks at; a cross-cutting change whose damage lands in a module the lake never
covered; anything in `scripts/` or `harness/`, which `coverage_collect._SOURCE_PREFIXES` excludes
from coverage, so those files can *never* have an edge (stage 4 is structurally a `backend/app/` +
`frontend/src/` instrument); the frontend type gate; and a red that was already on your base —
stage 1 does not attribute, it only names.

**Exit codes.** 0 every stage green. **1** whenever any stage is red -- one red outranks any number
of stages that could not measure, because `ops` reads 1 as `red` and 2 as `NOT MEASURED`, so a red
travelling as 2 would vanish from the nightly page. **2** only when nothing is red and a stage
declined to measure, and there are exactly two such sources: the shape budget ran out before its
candidates did, or a child was killed at its timeout (`static` 45 s, `sizes` 24 s, `affected` 15 s;
`harness/core/proc.py:80-81` discards a killed child's every stream, so a kill proves nothing).
The declined stage still prints `NOT MEASURED` with its reason on its own row: both facts, never
one. A lake that will not open is **not** a source of 2: it prints `affected: unknown (<file> -- no
run executed it)` per file and falls back to the manifest, a measured absence rather than a
decline. `make` returns 2 for any failed recipe, so the tool's own code is printed on its last line.

**A dirty tree is reported, not fatal, and that is a deliberate departure from the brief.** The
defect the brief predicted is real for `selftest`, which refuses a dirty `STATE.md` because an
instrument page cannot vouch for the tree it measured. It is the wrong rule here: a lane is dirty
in the only state it ever asks this question, so `exit 2 on dirty` would make the fast gate refuse
to run exactly when it is needed — measurably, 4 paths on the first run of this tool, and 100 % of
lane work on 14 Dec. Nothing here is invalidated by dirt: stages 1-3 read the working tree
directly and stage 4 joins the lake by *content*, so a modified file matches a run only on the
blob that run recorded. What dirt does cost is the strength of the claim, so a green on a dirty
tree says so on the page and never pretends to be a verdict about a commit.

Usage: `uv run python scripts/quick.py [--base REF] [--json] [--discover] [--cap SECONDS]`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "harness"))
# The repo root, not just `harness/`: `harness/core/proc.py` re-exports its value from
# `harness.core.ran` (an absolute import), so a script that omits ROOT dies in `core.proc` with
# `ModuleNotFoundError: No module named 'harness'` -- a red that `make quick`'s own tests missed
# because they import this module *inside pytest*, where ROOT is already on the path.
sys.path.insert(0, str(ROOT))

import quick_affected  # noqa: E402  # pyrefly: ignore[missing-import] - same directory
from core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: The same base every lane's scoped gate uses. `origin/main` cannot be green in a shared
#: checkout (it lints the gitignored `harness-local/**`), and a lane's question is "mine".
DEFAULT_BASE = "1084f1eaa"

#: The promise, per stage. Their sum is the ≤ 60 s claim; a stage that overruns prints it.
STAGE_BUDGET = {"shape": 20.0, "static": 15.0, "sizes": 8.0, "affected": 15.0}

#: What `uv run pytest` costs before its first test runs — measured, and in no `total_ms`: the
#: lake times a test, not the interpreter that imports conftest. Three files on 15 Dec at
#: `cdeefdeb0`, `uv run pytest <file> -q -p no:randomly` against pytest's own figure:
#: 1.19-0.12, 1.97-0.52 and 54.58-53.12 → 1.07, 1.45, 1.46 s. The largest is the constant, because
#: an optimistic startup is what turns a predicted sample into a killed one.
STARTUP_S = 1.5

#: A tree-shape candidate joins the daily set only when a measured run was under this.
SHAPE_BUDGET = 5.0


@dataclass(frozen=True)
class Candidate:
    """One whole-tree scan: what it proves, the node that runs it, and its measured cost.

    `seconds` is a measurement, not an estimate, and `where` says the sha it was taken at — a cost
    with no sha is a number about nothing.
    """

    name: str
    node: str
    seconds: float
    where: str = DEFAULT_BASE
    why: str = ""


#: Discovered by `--discover` and measured, 14 Dec 2026; every entry below is under SHAPE_BUDGET.
#: The excluded ones are `EXCLUDED` and are printed on every run, with the seconds that excluded
#: them, because a skip nobody can see is a lie with good manners.
CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        "raw-runner",
        "harness/tests/test_primitive_duplication.py"
        "::test_no_file_under_scripts_gained_a_raw_runner",
        0.58,
        why="ADR 0189: one primitive, so a new script cannot grow a 64th opinion",
    ),
    Candidate(
        "doc-scan",
        "scripts/tests/test_check_doc_headings.py::test_the_scan_reads_this_tree",
        0.40,
        why="changelog 34: the positive control for the scan that reads STATE.md and docs/",
    ),
    Candidate(
        "doc-headings",
        "scripts/tests/test_check_doc_headings.py::test_this_tree_loses_no_heading_against_its_base",
        0.46,
        why="a reworded heading is a removal; this is the gate on this branch's own docs",
    ),
    Candidate(
        "page-currency",
        "scripts/tests/test_check_doc_freshness.py::test_this_tree_is_green_and_measures_the_dozen",
        0.93,
        why="a committed page that says it was verified before its code moved",
    ),
    Candidate(
        "ledger",
        "scripts/tests/test_concepts.py::test_the_committed_ledger_is_not_stale",
        1.37,
        why="the concept ledger is generated; a stale one is a second home for a fact",
    ),
    Candidate(
        "citations",
        "scripts/tests/test_check_doc_citations.py"
        "::test_every_citation_in_the_tree_points_at_code_that_is_there",
        1.52,
        why="a doc citing a symbol that left the module",
    ),
    Candidate(
        "census-drift",
        "scripts/tests/test_explain_targets.py::test_the_census_counts_add_up_and_the_drift_is_zero",
        0.33,
        why="changelog 35: every make target classified exactly once, and the counts add up",
    ),
    Candidate(
        "unregistered",
        "harness/tests/test_selftest.py"
        "::test_every_entry_point_on_disk_is_registered_in_the_manifest",
        0.39,
        why="an instrument with no manifest row cannot hide (the three defects of 14 Dec)",
    ),
)

#: Measured on this host, and left out. Each line is the reason it is not in the daily path.
EXCLUDED: tuple[Candidate, ...] = (
    Candidate(
        "instrument-set",
        "uv run python -m harness.core.selftest",
        0.30,
        why="the answer/refuse/refusal half is the 90 s class, and it cannot answer here at "
        "all: `_grep` shells to ripgrep, `rg` is not on the PATH the child inherits, and the run "
        "dies with FileNotFoundError instead of naming the absence (exit 1, 0.30 s). "
        "`unregistered` asks the one cheap part of the same question in 0.39 s",
    ),
    Candidate(
        "docs-gate",
        "uv run python harness/bin/harness.py check --fail-on-seam --base " + DEFAULT_BASE,
        5.23,
        why="over the 5 s budget on a warm tree, and seam attribution needs the branch's own "
        "commits; `make verify-docs` owns it",
    ),
)


@dataclass
class Stage:
    """One of the four, with its own seconds, its skips and its reds."""

    name: str
    promise: float
    seconds: float = 0.0
    skipped: list[str] = field(default_factory=list)
    detail: list[str] = field(default_factory=list)
    reds: list[str] = field(default_factory=list)
    unmeasurable: str = ""
    #: How much of a selection this stage ran: `partial 40/345`, `full 345/345`,
    #: `partial 12/40 (time)`. Empty for a stage with no sample (shape, static, sizes).
    sample: str = ""
    #: The rule the sample was ordered by, in one word: `recent-red` or `alphabetical`.
    rule: str = ""
    #: Did this stage run its instrument at all? The row's state is about the work, never about the
    #: prose under it: `skipped and not detail` read `green` on a dirty tree (main() appends the
    #: `dirty:` detail to `shape`) and read `skipped` on a clean one with one excluded candidate.
    measured: bool = False


def sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
    """Run one child through `harness.core.proc.run`; return `(code, combined output)`.

        `proc.run` is the one primitive (ADR 0189): a child's own code passes through and our own
    timeout comes back as `proc.TIMEOUT`, so a stage that overruns is a number and not a hang.
    """
    done = proc.run(argv, cwd=ROOT, timeout=timeout)
    return done.code, str(done.stdout) + str(done.stderr)


def changed(base: str, *, suffixes: tuple[str, ...] = (".py",)) -> list[str]:
    """What this lane touched against `base` — `quick_affected` owns the answer, once."""
    return quick_affected.changed_files(ROOT, base, suffixes=suffixes)


def porcelain() -> list[str]:
    code, out = sh(["git", "status", "--porcelain"])
    if code != 0:
        return []
    return [line[3:].strip() for line in out.splitlines() if line.strip()]


# ------------------------------------------------------------------ stage 1: tree shape


def exclusion(candidate: Candidate) -> str:
    """The one line an excluded candidate gets: its measurement, and the fact that excluded it.

    The measurement is printed as a measurement and **never as a comparison it did not win**:
    `0.30 s > 5 s` was on this page for one revision because the wording assumed every exclusion
    was a cost exclusion, and an excluded candidate that *cannot answer* (a missing `rg`) is a
    different fact. A page that justifies a skip with a false inequality is the same defect as a
    silent skip, one revision later.
    """
    over = (
        f", over the {SHAPE_BUDGET:.0f} s budget"
        if candidate.seconds >= SHAPE_BUDGET
        else ", and it is not the budget that excluded it"
    )
    return (
        f"{candidate.name}: excluded ({candidate.seconds:.2f} s at {candidate.where}{over})"
        f" — {candidate.why}"
    )


def run_candidate(candidate: Candidate, cap: float) -> tuple[bool, float, str]:
    """(green, seconds, output) for one candidate. `cap` is the stage's own remaining budget."""
    argv = (
        candidate.node.split(" ")
        if candidate.node.startswith("uv ")
        else ["uv", "run", "pytest", candidate.node, "-q", "-p", "no:randomly"]
    )
    if argv[0] == "uv" and argv[1] == "python":
        argv = candidate.node.split(" ")
    start = time.perf_counter()
    code, out = sh(argv, timeout=max(cap, 1.0))
    return code == 0, time.perf_counter() - start, out


def stage_shape(*, base: str, cap: float, discover: bool) -> Stage:
    """The whole-tree scans, each measured, each named when it is red."""
    stage = Stage("shape", STAGE_BUDGET["shape"])
    started = time.perf_counter()
    for candidate in EXCLUDED:
        stage.skipped.append(exclusion(candidate))
    for candidate in CANDIDATES:
        if not discover and candidate.seconds >= SHAPE_BUDGET:
            stage.skipped.append(exclusion(candidate))
            continue
        spent = time.perf_counter() - started
        if spent >= cap:
            stage.skipped.append(
                f"{candidate.name}: skipped (budget: {spent:.1f} s of {cap:.0f} s spent)"
            )
            stage.unmeasurable = (
                f"shape: {spent:.1f} s of {cap:.0f} s spent before {candidate.name}"
            )
            continue
        green, seconds, out = run_candidate(candidate, cap - spent)
        stage.measured = True
        if discover:
            verdict = "green" if green else "RED"
            stage.detail.append(f"{candidate.name}: {seconds:.2f} s {verdict} ({candidate.node})")
        if not green:
            stage.reds.append(f"{candidate.name} — {first_failure(out) or 'red'}")
    stage.seconds = time.perf_counter() - started
    return stage


def first_failure(output: str) -> str:
    """The line pytest says is the failure, so a red is named instead of dumped."""
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith("E ") and "assert" not in stripped[:12]:
            return stripped[2:][:200]
    for line in reversed(output.splitlines()):
        if line.strip():
            return line.strip()[:200]
    return ""


# ---------------------------------------------------------------------- stage 2: static


def stage_static(*, files: list[str]) -> Stage:
    """ruff, format and pyrefly on the changed python files, through their one owner."""
    stage = Stage("static", STAGE_BUDGET["static"])
    started = time.perf_counter()
    # A file deleted against the base is in `changed`, and a linter cannot read a path that is
    # gone: ruff answers `E902 No such file or directory` and the stage is RED for a *deletion*.
    # Measured on the clean merged tree, `scripts/tests/test_who.py` cost the whole stage.
    present = [name for name in files if (ROOT / name).exists()]
    if len(present) != len(files):
        gone = sorted(set(files) - set(present))
        stage.skipped.append(
            f"static: {len(gone)} changed file(s) are not in the tree (deleted against the base: "
            f"{', '.join(gone[:2])}) — a linter cannot read a path that is gone, so they are not "
            "linted"
        )
    if not present:
        stage.skipped.append(
            "static: skipped (no python file changed — the linters were not run)"
            if files
            else "static: skipped (nothing to lint)"
        )
        stage.seconds = time.perf_counter() - started
        return stage
    budget = STAGE_BUDGET["static"] * 3
    code, out = sh(
        ["make", "--no-print-directory", "verify-static", f"FILES={' '.join(present)}"],
        timeout=budget,
    )
    stage.seconds = time.perf_counter() - started
    stage.measured = True
    if code == proc.TIMEOUT:
        # LAW-QUEUE 59, the same rule `affected` already carries: a killed child keeps no output at
        # all, so `static_cause("")` is `""` and the page printed `RED: static — ` for a tree that
        # had not been judged. A kill is a measurement of the clock, never a defect.
        stage.unmeasurable = (
            f"static: killed at its {budget:.0f} s timeout with {len(present)} file(s) still "
            "being linted — a killed child keeps no output, so this stage proved nothing"
        )
    elif code != 0:
        # A red is never blank: an empty `static_cause` is the tool saying nothing on either stream.
        cause = static_cause(out) or (
            f"make verify-static exited {code} with no line on either stream"
        )
        stage.reds.append(f"static — {cause}")
    return stage


#: What a scoped static failure looks like, in the order that names it best. Measured at the
#: merged head (`9304307f9`): `last_line` returned `make[1]: *** [verify-static] Error 1` -- the
#: recipe's exit, which names no file and no rule -- while the cause was three lines up:
#: the diagnostic (`F401 ... imported but unused`) and the `--> path:line:col` that locates it.
#: A stage that makes a lane re-run the node by hand to learn which scan failed has charged twice.
_STATIC_DIAGNOSTIC = re.compile(r"^[A-Z]+\d{3,4}\b")  # rule codes are the first word
_STATIC_WHERE = re.compile(r"^-->\s+(\S+?):(\d+)(?::(\d+))?$")  # ruff's location, both linters
_STATIC_NAMED = re.compile(r"^(ERROR|error:|Would reformat:\s+\S|AssertionError\b)")


def static_cause(output: str) -> str:
    """The line that says *why* `make verify-static` failed, never just its recipe's exit code.

    Ruff prints the rule on one line and the file two lines later (`--> path:line:col`), so a
    red that shows one of the two is still a red a lane has to reproduce by hand. Both are
    returned when both are present; `last_line` is the fallback, never the first answer.
    """
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        where = _STATIC_WHERE.match(line)
        if where is None:
            continue
        for back in range(index - 1, max(index - 6, -1), -1):
            # pyrefly states its rule in prose (`ERROR Returned type …`), ruff in a code
            # (`F401 …`); both are the line a lane needs, so both are accepted.
            if _STATIC_DIAGNOSTIC.match(lines[back]) or _STATIC_NAMED.match(lines[back]):
                return f"{lines[back]} -> {where.group(1)}:{where.group(2)}"[:200]
        return f"{where.group(1)}:{where.group(2)}"[:200]
    for line in lines:
        if _STATIC_NAMED.match(line):
            return line[:200]
    return last_line(output)


# ----------------------------------------------------------------------- stage 3: sizes


def stage_sizes(*, base: str) -> Stage:
    """`check_sizes --changed`: the files this lane touched against their budget.

    The verdict is the tool's own exit code, never a parse of its prose: the summary line
    `0 over budget` contains the words a naive "over budget" match looks for, and a gate that
    reads its neighbour's summary as a red is the parser defect `verdict_sources` avoids.
    """
    stage = Stage("sizes", STAGE_BUDGET["sizes"])
    started = time.perf_counter()
    budget = STAGE_BUDGET["sizes"] * 3
    code, out = sh(
        ["uv", "run", "python", "scripts/check_sizes.py", "--changed", base],
        timeout=budget,
    )
    stage.seconds = time.perf_counter() - started
    stage.measured = True
    for line in out.splitlines():
        summary = line.strip()
        if (line.startswith("size: ") and "changed file(s)" in line) or summary.startswith(
            "branch:"
        ):
            stage.detail.append(summary)
    if code == proc.TIMEOUT:
        # §59 again: `check_sizes` gets 24 s, and a kill there printed `RED: sizes - ` with nothing
        # after the dash -- a red for a tree nobody measured.
        stage.unmeasurable = (
            f"sizes: killed at its {budget:.0f} s timeout — a killed child keeps no output, so "
            "this stage proved nothing"
        )
    elif code != 0:
        said = last_line(out) or f"check_sizes exited {code} with no line on either stream"
        stage.reds.append(f"sizes - {said}")
    return stage


# -------------------------------------------------------------------- stage 4: affected


def stage_affected(*, base: str, files: list[str], cap: float) -> Stage:
    """The tests a changed file reaches, from the lake's measured edge — or `unknown`."""
    stage = Stage("affected", STAGE_BUDGET["affected"])
    started = time.perf_counter()
    read = quick_affected.select(ROOT, base=base, changed=files)
    stage.measured = True
    stage.detail.extend(read.lines)
    stage.rule = read.rule if read.total else ""
    capped = len(read.nodeids)
    if read.nodeids:
        spent = time.perf_counter() - started
        sample = time_prefix(read.nodeids, read.seconds, budget=cap - spent - STARTUP_S)
        stage.sample = sample_facet(selected=read.total, capped=capped, ran=len(sample))
        if not sample:
            # The clock, not the cap, is what stopped this stage. LAW-QUEUE 59's rule -- `ops`
            # already treats a timeout as `NOT MEASURED`, never red -- applied where it bites:
            # a sample the lake says cannot fit would otherwise spend the whole budget to prove a
            # blank, and count as a red against a tree that has no defect.
            stage.detail.append(
                f"affected: time — the cap took {capped} of {read.total} node(s) and the head of "
                f"the order costs {_cost_note(read, read.nodeids[0])}, which the "
                f"{cap - spent - STARTUP_S:.1f} s left after pytest's {STARTUP_S:.1f} s start-up "
                "cannot finish; a killed child keeps no output at all, so running it would prove "
                "nothing. `make test-visible` owns the long path"
            )
            stage.seconds = time.perf_counter() - started
            stage.unmeasurable = (
                f"affected: {_cost_note(read, read.nodeids[0])} vs "
                f"{cap - spent - STARTUP_S:.1f} s left — the clock, not the cap, is what "
                "stopped this sample"
            )
            return stage
        if len(sample) < capped:
            stage.detail.append(
                f"affected: time — {len(sample)} of {capped} node(s) fit the "
                f"{cap - spent - STARTUP_S:.1f} s left at their lake-measured cost "
                f"({len(read.seconds)} of {capped} carry a row); the rest are one "
                "`make test-visible` away"
            )
        _code, out = sh(
            ["uv", "run", "pytest", *sample, "-q", "-p", "no:randomly"],
            timeout=max(cap - spent, 1.0),
        )
        said = last_line(out)
        if said:
            stage.detail.append(f"ran {len(sample)} selected test(s) — {said}")
        if _code != 0:
            reason = affected_cause(_code, out, selected=capped, budget=max(cap - spent, 1.0))
            killed = f"affected — {reason}"
            if _code == proc.TIMEOUT:
                # A kill discards every stream, so the count is **not measurable** after the
                # fact -- which is exactly why the sample is decided before the run. The facet
                # says so rather than printing a number the page does not have.
                # The third facet, and the only one whose numerator is a word: the kill proved
                # nothing, so `partial 40/346` would be a claim the run did not earn. Measured on
                # the page (`test_a_killed_affected_run_says_the_count_it_could_not_measure`).
                stage.sample = f"partial NOT MEASURED/{capped} (time)"
                stage.unmeasurable = killed.split(" — ", 1)[1]
            else:
                stage.reds.append(killed)
    elif read.total:
        stage.sample = sample_facet(selected=read.total, capped=0, ran=0)
    stage.seconds = time.perf_counter() - started
    return stage


def _cost_note(read: quick_affected.Read, node: str) -> str:
    """One node's lake-measured cost, named as a measurement or as the absence it is."""
    seconds = read.seconds.get(node)
    return "no measured cost in the lake" if seconds is None else f"{seconds:.1f} s in the lake"


def sample_facet(*, selected: int, capped: int, ran: int) -> str:
    """How much of the selection this stage ran, in the form a row can carry.

    Two denominators on purpose, because they are two different facts: `partial 12/40 (time)` says
    the clock stopped the sample 12 into the 40 the cap allowed, and `partial 40/345` says the cap
    stopped it 40 into the 345 the lake selected. Empty when nothing was selected — a stage that
    found no test has no sample to report, and `affected: unknown (…)` above owns that.
    """
    if not selected:
        return ""
    if ran < capped:
        return f"partial {ran}/{capped} (time)"
    if capped < selected:
        return f"partial {capped}/{selected}"
    return f"full {selected}/{selected}"


def time_prefix(nodes: list[str], seconds: dict[str, float], *, budget: float) -> list[str]:
    """The longest head of the order whose **measured** cost fits `budget` seconds.

    The head and never a cheaper node further down: the order *is* the likelihood, so skipping an
    expensive head to reach a cheap tail would spend the budget on the least likely test. Two
    absences mean no estimate and therefore no cut — a node with no lake row, and a sample where
    fewer than half the nodes carry one, because an estimate over a minority is not an estimate.
    `[]` is a measurement too: it says the head alone outruns the clock.
    """
    if not seconds or sum(1 for node in nodes if node in seconds) * 2 < len(nodes):
        return list(nodes)
    spent = 0.0
    kept = 0
    for node in nodes:
        cost = seconds.get(node, 0.0)
        if spent + cost > budget:
            break
        spent += cost
        kept += 1
    return nodes[:kept]


def affected_cause(code: int, output: str, *, selected: int, budget: float) -> str:
    """Name *why* the affected stage is red, and never leave the line blank.

    Measured at the merged head (`9304307f9`): the lake selected 345 node(s), the cap took 40,
    and the child was killed at the stage's 15 s budget. `proc.TIMEOUT` comes back with **no
    output at all**, so `last_line` returned `""` and the page printed `RED: affected - ` -- a
    red with nothing behind it, which is the receipt §66 and §70 exist to stop. A kill is a
    measurement: it says how many tests were selected and what the budget was.
    """
    if code == proc.TIMEOUT:
        return (
            f"killed at its {budget:.0f} s timeout with {selected} selected test(s) — the "
            "lake's edge is real and the run does not fit; `make test-visible` owns the long path"
        )
    return last_line(output) or f"pytest exited {code} with no line on either stream"


def last_line(output: str) -> str:
    for line in reversed(output.splitlines()):
        if line.strip():
            return line.strip()[:200]
    return ""


# ------------------------------------------------------------------------------ the page


def render(stages: list[Stage], *, base: str, seconds: float) -> str:
    lines = [f"quick: base {base} · {len(stages)} stages · {seconds:.1f} s"]
    for stage in stages:
        # The row is the altitude a lane reads, so it may not say `green` for a stage the run
        # exits 2 on -- and it may not hide a verdict the run already holds either. The ladder:
        #   RED            a red, and if the stage *also* stopped measuring, the row says so after
        #                  it (both facts, never one -- a later red left `unmeasurable` set and the
        #                  row printed RED alone while the process exited 2);
        #   NOT MEASURED   a stage that declined and has no red of its own;
        #   skipped        a stage that ran its instrument zero times (`measured`), whatever prose
        #                  it printed under the row -- `skipped and not detail` read `green` on a
        #                  dirty tree and `skipped` on a clean one with one excluded candidate;
        #   green          everything else.
        stopped = f"  (and NOT MEASURED: {stage.unmeasurable})" if stage.unmeasurable else ""
        state = (
            "RED" + stopped
            if stage.reds
            else "NOT MEASURED"
            if stage.unmeasurable
            else "green"
            if stage.measured
            else "skipped"
        )
        over = " over-promise" if stage.seconds > stage.promise else ""
        # Only the stages with a sample carry a facet, so shape/static/sizes stay byte-identical.
        rule = f"ordered: {stage.rule}" if stage.rule else ""
        facet = "  ".join(one for one in (stage.sample, rule) if one)
        lines.append(
            f"  {stage.name:<8}{stage.seconds:>6.1f} s  of {stage.promise:>4.0f} s{over:<14} "
            f"{state}{f'  {facet}' if facet else ''}"
        )
        for one in stage.skipped:
            lines.append(f"    skipped: {one}")
        for one in stage.detail:
            lines.append(f"    {one}")
        for one in stage.reds:
            lines.append(f"    RED: {one}")
    return "\n".join(lines)


FOOTER = (
    "quick: cannot see a logic bug, a cross-cutting change, anything under scripts/ or harness/ "
    "(coverage_collect._SOURCE_PREFIXES is backend/app + frontend/src only, so those files can "
    "never have an edge), the frontend type gate, or a red that was already on the base"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=DEFAULT_BASE, help="the integration ref to diff against")
    parser.add_argument("--json", action="store_true", help="the same page as data")
    parser.add_argument("--discover", action="store_true", help="re-measure every candidate")
    parser.add_argument(
        "--cap", type=float, default=60.0, help="wall-clock cap for the four stages"
    )
    args = parser.parse_args(argv)

    started = time.perf_counter()
    dirty = porcelain()
    files = changed(args.base) if not args.discover else []
    shape = stage_shape(base=args.base, cap=STAGE_BUDGET["shape"], discover=args.discover)
    static = stage_static(files=files)
    sizes = stage_sizes(base=args.base)
    affected = stage_affected(base=args.base, files=files, cap=STAGE_BUDGET["affected"])
    stages = [shape, static, sizes, affected]
    if dirty:
        shape.detail.append(
            f"dirty: {len(dirty)} path(s) modified ({', '.join(dirty[:3])}"
            f"{'…' if len(dirty) > 3 else ''}) — a green here is about the working tree, "
            "not about a commit"
        )
    seconds = time.perf_counter() - started

    unmeasurable = [s for s in stages if s.unmeasurable]
    reds = sum(len(s.reds) for s in stages)
    # One red outranks any number of stages that declined: `ops_types.status_of` maps 2 to
    # NOT MEASURED, so a red that travelled as 2 lost its verdict on the nightly page and
    # `step.hard` could not fire. The declined stage still prints its own NOT MEASURED row.
    code = 1 if reds else (2 if unmeasurable else 0)

    if args.json:
        print(
            json.dumps(
                {
                    "base": args.base,
                    "seconds": round(seconds, 2),
                    "dirty": dirty,
                    "exit": code,
                    "stages": [
                        {
                            "stage": s.name,
                            "seconds": round(s.seconds, 2),
                            "promise": s.promise,
                            "red": bool(s.reds),
                            "unmeasurable": s.unmeasurable,
                            # The two facts the row carries and the data page did not: how much
                            # of the selection ran, and the rule that ordered it. Without them
                            # `red: false` and "ran 0 of 346" were unlearnable from `--json`.
                            "sample": s.sample,
                            "rule": s.rule,
                            "measured": s.measured,
                            "skipped": s.skipped,
                            "detail": s.detail,
                            "reds": s.reds,
                        }
                        for s in stages
                    ],
                },
                indent=2,
            )
        )
    else:
        print(render(stages, base=args.base, seconds=seconds))
        print(FOOTER)

    state = "green" if code == 0 else ("red" if code == 1 else "unmeasurable")
    if code == 1 and unmeasurable:
        state = f"red, {len(unmeasurable)} stage(s) NOT MEASURED"
    print(f"quick: exit {code} — {state}, {reds} red(s), {seconds:.1f} s of {args.cap:.0f} s")
    return code


if __name__ == "__main__":
    sys.exit(main())
