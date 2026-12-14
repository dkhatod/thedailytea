"""Every `make` target, classified exactly once: a gate, an alias, or a decided non-gate.

`make explain` is the page a stranger reads to learn what turns red and what to do about it. It
held 27 entries and only 16 of the Makefile's 46 targets, so 28 targets a person can type were in
no document at all - `mttc`, `verdict`, `cost`, `lanes`, `mutation-score`, the whole `reel-*`
family - and nothing said whether each was a gate somebody forgot or a recipe that decides
nothing. That gap is the failure this module and its test exist to close:

- a **gate** (one thing that can turn red) has a `Gate` entry in `scripts/explain_gates.py`: what
  it proves, what it costs, the failure it prevents, the smallest honest fix;
- an **alias** composes gates and has no verdict of its own; its one line names the parts, and
  each part's own entry is the answer;
- a **non-gate** is a declared decision, not an omission: a dev server, a setup step, a render, a
  report, or an oracle whose exit code is not the answer. Its line says what it does instead and
  the fact that settled it, so the census can tell "classified" from "forgotten".

The census is data, never a red gate: `make explain` prints
`46 make targets · 23 with an entry · 1 alias · 22 declared non-gate · 0 unclassified` and the
number that must stay 0 is the last one. `scripts/tests/test_explain_targets.py` keeps it there,
in both directions: an unclassified target is red, and a classification for a target somebody
deleted is red too.

Where the line is drawn
-----------------------
A target is a gate when its **exit code is the answer** - green means a measurement was taken and
the answer is good (or the evidence is complete), so the call a person makes reads off the code.
It is an oracle, and therefore a declared non-gate, when the answer is in the table it prints and
the exit code only reports that the tool could measure. The four marginals were settled by running
them, and the fact is in each row below: `mutation-score` printed `score 50% (target 80%)` and
exited 0, and `defect-replay` exits 0 while it prints a GREEN row - a defect the suite would not
have caught. Those two are the reason the rule is written down instead of assumed: a target that
looks like a gate and never fails on a bad number is the most expensive kind of invisible.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import makefile_census  # pyrefly: ignore[missing-import]
from makefile_census import (  # pyrefly: ignore[missing-import]
    ALIAS,
    NON_GATE,
    Alias,
    Census,
    NonGate,
    makefile_targets,
)

MAKEFILE = Path(__file__).resolve().parents[1] / "Makefile"


def census(targets: Iterable[str], catalogued: Iterable[str]) -> Census:
    """`makefile_census.census` with this repository's table: the only thing this module adds."""
    return makefile_census.census(targets, catalogued, aliases=ALIASES, non_gates=NON_GATES)


def tree_census(catalogued: Iterable[str]) -> Census:
    """The census of this repository's Makefile, for the line `make explain` prints."""
    return census(makefile_targets(MAKEFILE.read_text()), catalogued)


def alias(target: str) -> Alias | None:
    """The alias row for a target, if it has one."""
    row = makefile_census.named(ALIASES, target)
    return row if isinstance(row, Alias) else None


def non_gate(target: str) -> NonGate | None:
    """The declared non-gate row for a target, if it has one."""
    row = makefile_census.named(NON_GATES, target)
    return row if isinstance(row, NonGate) else None


@dataclass(frozen=True)
class Provenance:
    """The bar's three facts about one target: what it records, who reads it, what runs it."""

    target: str
    record: str  # the file, ledger or run row a run leaves behind, or "none"
    readers: int  # code that consumes its record or answer; its own module and tests never count
    invoker: str  # "ci:<workflow>" | "gate:<target>" | "alias:<targets>" | "manual"


#: The bar, one row per target: `record` is what a run leaves behind, `readers` counts the code
#: that consumes that record or answer (its own module and its own tests never count), and
#: `invoker` names what runs it -- `ci:<workflow>`, `gate:<target>`, `manual`, or `alias:<target>`.
#: A row where `invoker` is `manual` and `readers` is 0 is the deletion queue: nothing runs it and
#: nothing reads it, so tomorrow's maintainer pays for it and no decision is improved. The numbers
#: are declared here and re-derived by `scripts/tests/test_explain_provenance.py`, because a
#: declared 6 that the tree cannot show is the same lie as a gate nobody runs.
PROVENANCE: tuple[Provenance, ...] = (
    Provenance("briefs-lint", "none", 0, "manual"),
    Provenance("capacity-report", "none", 0, "manual"),
    Provenance("check-sizes", "none", 3, "gate:verify-static"),
    Provenance("check-sizes-changed", "none", 2, "gate:verify-static"),
    Provenance("check-sizes-delta", "none", 1, "manual"),
    Provenance("concepts", "docs/concepts.md", 2, "manual"),
    Provenance("cost", "none", 2, "ci:nightly.yml"),
    Provenance("cover", "evidence/page-coverage", 1, "manual"),
    Provenance("defect-replay", "none", 0, "manual"),
    Provenance("dev-api", "none", 0, "manual"),
    Provenance("dev-web", "none", 0, "manual"),
    Provenance("dev-worker", "none", 0, "manual"),
    Provenance("docs", "openapi.json + frontend client", 0, "alias:docs-openapi,docs-validate"),
    Provenance("docs-drift", "none", 1, "ci:verify.yml"),
    Provenance("docs-openapi", "openapi.json, frontend client", 2, "gate:docs"),
    Provenance("docs-validate", "none", 1, "gate:docs"),
    Provenance("drills", "none", 0, "ci:nightly.yml"),
    Provenance("engine-ab", "evidence/engine-ab", 1, "manual"),
    Provenance("explain", "none", 0, "manual"),
    Provenance("faces", "frontend assets", 0, "manual"),
    Provenance("faces-check", "none", 1, "gate:verify-fast"),
    Provenance("find", "none", 1, "manual"),
    Provenance("flake-quarantine", "harness/quarantine.toml", 1, "manual"),
    Provenance("flake-test", "none", 1, "ci:nightly.yml"),
    Provenance("friction", "the shared inbox record", 0, "manual"),
    Provenance("instruments", "none", 1, "ci:nightly.yml"),
    Provenance("judge", "evidence/judge", 1, "ci:nightly.yml"),
    Provenance("lanes", "the lane ledger (git-common-dir/tea-lanes)", 3, "ci:nightly.yml"),
    Provenance("mttc", "none", 1, "manual"),
    Provenance("mutation-score", "evidence/mutation", 0, "manual"),
    Provenance("page-end", "none", 0, "manual"),
    Provenance("pr-stack", "the three review branches", 0, "manual"),
    Provenance("reel", "evidence/reel", 0, "manual"),
    Provenance("reel-serve", "none", 0, "manual"),
    Provenance("reel-tests", "none", 0, "gate:verify-fast"),
    Provenance("reel-warm", "none", 0, "manual"),
    Provenance("report", "evidence/report.md + receipts", 2, "ci:nightly.yml"),
    Provenance("sabotage", "none", 0, "ci:nightly.yml"),
    Provenance("setup", "none", 0, "ci:verify.yml"),
    Provenance("setup-browsers", "none", 0, "manual"),
    Provenance("setup-check", "none", 1, "gate:setup"),
    Provenance("test-env-stripped", "none", 1, "ci:verify.yml"),
    Provenance("test-health", "none", 0, "manual"),
    Provenance("test-value", "evidence/test-value", 1, "manual"),
    Provenance("test-visible", "none", 1, "manual"),
    Provenance("tests", "receipt + lake run row", 3, "ci:verify.yml"),
    Provenance("verdict", "none", 2, "ci:verify.yml"),
    Provenance("verify-commit", "none", 1, "gate:verify-full"),
    Provenance("verify-docs", "receipt", 1, "ci:verify.yml"),
    Provenance("verify-fast", "receipt + lake run row", 4, "ci:verify.yml"),
    Provenance("verify-full", "receipt + lake run row", 2, "ci:nightly.yml"),
    Provenance("verify-static", "receipt", 2, "gate:verify-fast"),
    Provenance("verify-static-changed", "none", 2, "manual"),
    Provenance("verify-static-delta", "none", 2, "manual"),
    Provenance("verify-tally", "none", 1, "manual"),
    Provenance("visibility-ingest", "the visibility lake", 1, "manual"),
    Provenance("visibility-report", "none", 0, "manual"),
    Provenance("warm-compose", "none", 2, "gate:verify-fast"),
)


def deletion_queue(rows: Sequence[Provenance] = PROVENANCE) -> tuple[Provenance, ...]:
    """The rows the bar retires: nothing invokes it and nothing reads it (MANAGER.md, 14 Dec)."""
    return tuple(row for row in rows if row.invoker == "manual" and row.readers == 0)


def deletion_queue_lines(rows: Sequence[Provenance] = PROVENANCE) -> list[str]:
    """The queue as census lines: a list nobody prints is a list nobody retires."""
    queue = deletion_queue(rows)
    return [
        f"# DELETION QUEUE ({len(queue)}): manual + readers 0 — retire with a one-line "
        "replacement, or name the reader and the invoker that keep it:",
        "#   " + ", ".join(row.target for row in queue),
    ]


#: The surface stays one module: `makefile_census` supplies the mechanism (and is re-exported), so
#: every name a consumer already imports from here keeps its address.
__all__ = [
    "ALIAS",
    "NON_GATE",
    "PROVENANCE",
    "Alias",
    "Census",
    "NonGate",
    "Provenance",
    "alias",
    "census",
    "deletion_queue",
    "deletion_queue_lines",
    "makefile_targets",
    "non_gate",
    "tree_census",
]


# One line each: what it runs, in order, and each part's own entry is the answer to "what does a
# green prove". A composition with a verdict of its own is a gate and belongs in GATES instead.
ALIASES: tuple[Alias, ...] = (
    Alias(
        target="docs",
        composes=("docs-openapi", "docs-validate"),
        proves=(
            "nothing of its own: it regenerates openapi.json and the TypeScript client, then "
            "runs the two preset tests - each part's entry says what its green means"
        ),
        cost="the npx download of openapi-typescript on a cold cache, then about a second of tests",
        when=(
            "after a route or a paper preset changes; `make docs-drift` is the gate that checks "
            "the regenerated files were committed"
        ),
    ),
)

# Why each of these is not a gate. The rule is in the module docstring: the answer must be in
# this line, not in the exit code. Alphabetical, because nobody hunts for a recipe here; they
# arrive from the census or from a red somebody blamed on the wrong thing.
NON_GATES: tuple[NonGate, ...] = (
    NonGate(
        target="briefs-lint",
        does="the six markers on every active brief, and the size of every read-first doc",
        because=(
            "it exits 1 on a real defect, but its subject is not versioned: harness-local/ is in "
            ".gitignore, so no CI can run it and a clone without the private tree exits 2 rather "
            "than green - a Gate entry would need a harness.toml seam_checks row nothing runs"
        ),
    ),
    NonGate(
        target="check-sizes-delta",
        does=(
            "prints one `now / budget / ceiling` row per changed file, with its growth since BASE"
        ),
        because=(
            "a reader over `check_sizes.py`'s rules, not a verdict of its own: exit 0 also covers "
            "a file still over budget, which its row names `debt, unchanged`, and no gate runs it"
        ),
    ),
    NonGate(
        target="concepts",
        does=(
            "checks the ledger against the tree it renders (`--check` is the default); "
            "`ARGS=--write` is the only form that writes"
        ),
        because=(
            "the writing form is explicit because a no-argument write regenerated a tracked "
            "file and destroyed another lane's uncommitted ledger - twice; the bare form checks, "
            "exits 1 when the ledger is stale, and never writes"
        ),
    ),
    NonGate(
        target="capacity-report",
        does=(
            "prices `<runs>/receipts.jsonl` per command class -- n, peak p50/p95, cpu_s p50/p95, "
            "seconds p50/p95, kills -- then prints the CPU weight the queue would book for each"
        ),
        because=(
            "its subject is the measurement lake, not the tree: exit 2 means it measured nothing "
            "(no receipt row yet), which is missing bookkeeping and not a fact about the code, and "
            "`ARGS=--json` hands the same table to a consumer rather than judging anything"
        ),
    ),
    NonGate(
        target="cost",
        does=(
            "prices a pytest command before you run it, from the memory lake and the duration lake"
        ),
        because=(
            "its subject is a command you have not run: exit 1 says the lake cannot price some "
            "file, which is missing bookkeeping, not a fact about the tree"
        ),
    ),
    NonGate(
        target="cover",
        does=(
            "prints one front — band count and depth, the display step and the rung of the "
            "style's own ladder it took, the `layout.cover.type_led` row — then foot, air and the "
            "largest mid-column hole for every page, from a plan already on disk"
        ),
        because=(
            "it reads a record instead of measuring the tree: the plan this tree's compose wrote "
            "(or the newest stored one, said STALE on the line), and exit 2 says a field the plan "
            "does not carry was asked for, never that the paper is wrong"
        ),
    ),
    NonGate(
        target="report",
        does=(
            "writes harness/report/report.{html,md} and prints the markdown: one row per fact, "
            "each read from the artefact that owns it"
        ),
        because=(
            "a reader over facts other tools produced, not a verdict of its own: exit 2 means a "
            "fact on the page had no artefact to read, which is a gap in its sources and says "
            "nothing about whether this change is fit to merge; `ARGS=--check` guards its own "
            "committed output, and no gate runs it"
        ),
    ),
    NonGate(
        target="scorecard",
        does=(
            "writes harness/scorecard/scorecard.{html,md} and prints the markdown: what the "
            "harness costs and whether anyone uses it, from the guarded runs' receipts, git, "
            "the study table and the lanes' own logs"
        ),
        because=(
            "a reader over facts other tools produced, not a verdict of its own: exit 2 means a "
            "row had no artefact to read (`lane attribution` says so until #170 lands, and "
            "`landing latency` until a lane stamps its end), which says nothing about whether "
            "this change is fit to merge; `ARGS=--check` guards its own committed output, and no "
            "gate runs it — a CI runner's receipts are empty, so the page there would be all "
            "NOT MEASURED and would teach people to ignore it"
        ),
    ),
    NonGate(
        target="session-report",
        does=(
            "prints what this repository can say about agent turns, with no harness of its own: "
            "the row contract's sources, the guarded runs' receipts and the lanes' own work "
            "logs; `ARGS=--json` prints the same aggregate, `ARGS=--check` its committed pin"
        ),
        because=(
            "a reader over sources it does not produce, not a verdict of its own: exit 0 either "
            "way, because a source nobody installed is a state of the world and the page prints "
            "NOT MEASURED rather than a zero that reads like a measurement; no gate runs it"
        ),
    ),
    NonGate(
        target="reds",
        does=(
            "runs the two suites that can report reds, then reads `evidence/reds.jsonl`: one row "
            "per red, `fixed` or `accepted` with a reason, an owner and an expiry"
        ),
        because=(
            "it guards a record, not the tree: exit 1 says a red is untracked, open, expired or "
            "marked fixed while still failing, and exit 2 says it could not vouch for itself (a "
            "dirty tree, or a run that wrote no report). A landing is refused on a non-zero exit, "
            "which is the manager's rule (MANAGER.md), not this target's"
        ),
    ),
    NonGate(
        target="defect-replay",
        does=(
            "replays `fix:` commits' tests backwards at the fix's parent: RED caught, GREEN missed"
        ),
        because=(
            "a GREEN row - a shipped defect the suite would not have caught - is the finding and "
            "still exits 0; the count is the answer and the exit code only says it replayed"
        ),
    ),
    NonGate(
        target="dev-api",
        does="starts the FastAPI dev server with --reload on API_PORT",
        because="a server runs until you stop it: it serves requests and decides nothing",
    ),
    NonGate(
        target="dev-web",
        does="starts the SvelteKit dev server on WEB_PORT",
        because="a server: nothing about the tree is decided by it still running",
    ),
    NonGate(
        target="dev-worker",
        does="runs the ingest worker loop with RUN_WORKER=1",
        because="a loop that never returns: there is no exit code to read as an answer",
    ),
    NonGate(
        target="engine-ab",
        does=(
            "composes one day two ways, shoots every page of both, and writes the A/B row "
            '(costs, pages differ, foot · air · hole) beside the sheets; `ARGS="--render-only"` '
            "re-renders the row from costs.json and changes.json without composing"
        ),
        because=(
            "an evidence run, not a verdict: `--expect none` exits 0 with pages that differ, and "
            "the answer is the table it prints and the sheets beside it, never the exit code"
        ),
    ),
    NonGate(
        target="explain",
        does="prints this catalogue: one line per gate, or one gate's full answer",
        because=(
            "it is the page about the gates; its red means the catalogue itself is broken, "
            "which the tests in scripts/tests own"
        ),
    ),
    NonGate(
        target="faces",
        does="instances the curated font files and exports the face assets",
        because=(
            "the bare target writes generated assets; `make faces-check` is the gate that "
            "compares them with the tree"
        ),
    ),
    NonGate(
        target="harness-docs",
        does=(
            "the standard's one-copy proof: every old path under "
            "harness-local/agent-workflow/ is a pointer of five lines or fewer, no promoted page "
            "cites its own old path, no shipping file links to a redirect, and a page over the "
            "8 KB read cut opens with a five-line TL;DR"
        ),
        because=(
            "half its subject is not versioned - the pointers live in gitignored "
            "harness-local/, so a clone measures the pages and names the missing redirects "
            "instead of failing - and it runs inside `make verify-docs`, which carries its code"
        ),
    ),
    NonGate(
        target="find",
        does="searches the concept index for one term (`make find TERM=card`)",
        because=("a lookup: its exit 2 is a missing TERM= argument, not a verdict on the tree"),
    ),
    NonGate(
        target="flake-quarantine",
        does=(
            "writes a flaky test into harness/quarantine.toml with an expiry date (`--list` reads)"
        ),
        because=(
            "a ledger you write: the day an entry lapses the test runs again and the suite is "
            "the gate - this target sets the deadline, it does not judge"
        ),
    ),
    NonGate(
        target="friction",
        does="appends one line to the shared friction inbox the manager reads",
        because="it records a complaint; a person reads the record and nothing fails on it",
    ),
    NonGate(
        target="judge",
        does=(
            "prints a stored plan's badness, every decision row the composer recorded as "
            "`{kind, code, params}`, and each page's foot, air and largest mid-column hole — in "
            "about a second, with no compose and no shot"
        ),
        because=(
            "the answer is the table it prints and not its exit code: 0 means every asked fact "
            "was in the plan, 1 that the file is not a plan, 2 that a fact the plan does not "
            "carry was asked for — and a plan with a large badness is one the critic already judged"
        ),
    ),
    NonGate(
        target="page-end",
        does=(
            "prints, one line per page and frame of a stored plan, why the page ended where it "
            "did: its desk, whether its run ended and the page that carries it on, its end "
            "mark, interior air, the material its desk left unprinted, the share the ladder "
            "measured, the outcome it chose and the foot it left — in about a second, with no "
            "compose"
        ),
        because=(
            "the answer is the lines it prints and not its exit code: 0 means every asked fact "
            "was in the plan, 1 that the file is not a plan, 2 that a fact the plan does not "
            "carry was asked for — and a page that keeps its air is a page the composer already "
            "decided, which a reader can report and never judge"
        ),
    ),
    NonGate(
        target="evidence",
        does="resolves a lane's evidence path under the source checkout, creating the parents",
        because="it prints a path and judges nothing: exit 2 is a usage question about REL",
    ),
    NonGate(
        target="lanes",
        does="claims, lists or releases the advisory path ledger shared by every worktree",
        because=(
            "`--check` exits 1 as a fact to read - another lane holds this file - and never as a "
            "veto; it is a ledger, not a lock, and it judges no path"
        ),
    ),
    NonGate(
        target="mutation-score",
        does="breaks one line at a time and prints the share of breaks the covering tests noticed",
        because=(
            "measured on this tree: `score 50% (target 80%)` and exit 0 - the 80% target is a "
            "line on the page, not a threshold, so a bad score never turns this red"
        ),
    ),
    NonGate(
        target="pr-stack",
        does=(
            "splits the branch into three review branches by the reviewer's question, and proves "
            "the split lost nothing (`--apply` writes them, `--paths` lists each file's stack)"
        ),
        because=(
            "it writes refs, it does not judge the tree: exit 0 says the last stack equals this "
            "tip file for file, exit 3 says a path no rule names needs a rule and not a code "
            "change, and the bare target writes nothing at all"
        ),
    ),
    NonGate(
        target="test-health",
        does=(
            "joins worth with validity and freshness: stale goldens, orphaned symbols/routes, "
            "never-killed tests and dated fixtures past their lifetime, ranked into must-update "
            "and delete candidates"
        ),
        because=(
            "a report: nothing is deleted and no threshold turns it red. Its exit 2 says no test "
            "file was parsed - an empty scan is not a clean tree - and that is the only verdict"
        ),
    ),
    NonGate(
        target="tests",
        does=(
            "runs one pytest selection under scripts/memguard.sh and prints one summary line"
            " (passed/failed/error/deselected/skipped · seconds · peak · exit), then folds a"
            " receipt row into the lake"
        ),
        because=(
            "the runner, not the gate over the tree: it exits with the child's own code, so its"
            " green says the selection you chose passed and nothing about the files you did not"
            " select — `verify-fast` is that gate, and a receipt carries no per-test rows, so no"
            " merge answer can read it as executed evidence"
        ),
    ),
    NonGate(
        target="reel",
        does="runs the edition reel: renders issue days into a bundle",
        because=(
            "a renderer: it produces bundles, and `make reel-tests` is the gate over the code "
            "that does it"
        ),
    ),
    NonGate(
        target="reel-serve",
        does="serves the reel's verdict server",
        because="a server: it answers requests until you stop it",
    ),
    NonGate(
        target="reel-warm",
        does="warms the reel's caches for the next render",
        because="cache preparation: it makes a later render cheaper and decides nothing",
    ),
    NonGate(
        target="setup",
        does="installs uv and node, writes .env and prepares the database (scripts/setup.sh)",
        because=(
            "provisioning: a red here is a broken machine or a missing tool, and the fix is the "
            "same command, not a change to the tree"
        ),
    ),
    NonGate(
        target="setup-browsers",
        does="installs the Playwright browsers the browser layer drives",
        because="provisioning for `make verify-full` and ci-e2e: it downloads, it decides nothing",
    ),
    NonGate(
        target="setup-check",
        does="reports whether the environment scripts/setup.sh would create is present",
        because=(
            "it checks the machine, not the repository: its red names a missing tool and "
            "`make setup` is the fix"
        ),
    ),
    NonGate(
        target="verify-commit",
        does=(
            "prints one line per proof for a commit — static delta, the touched tests, the "
            "linters, sizes, the census, the doc guards, and a frontend row when it has "
            "material — each with its exit code and its cost, measured in a detached tree at "
            "that sha"
        ),
        because=(
            "it exits 0 whenever the table is produced, whatever the verdict, because the answer "
            "is the text — GREEN or RED with the first failing line quoted verbatim — and a lane "
            "reads it to decide; only a tool failure (an unknown sha, a base this repository does "
            "not have, no tree) exits non-zero"
        ),
    ),
    NonGate(
        target="visibility-ingest",
        does="ingests observed runs into the visibility lake",
        because=(
            "lake housekeeping; CI's step rules declare the same family setup, because a report "
            "never judges"
        ),
    ),
    NonGate(
        target="visibility-report",
        does="prints one lake report (`REPORT=<name>`, default slow)",
        because=(
            "a page: the verdict forms over the same lake are `make mttc` and `make test-visible`"
        ),
    ),
)
