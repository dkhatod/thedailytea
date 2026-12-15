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

The rule that draws that line, and every row that keeps a recipe out of `GATES`, are in
`scripts/explain_non_gates.py`; this module owns the mechanism and the aliases.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import makefile_census  # pyrefly: ignore[missing-import]
from explain_non_gates import NON_GATES  # pyrefly: ignore[missing-import]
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
    """The bar's three facts about one target: what it records, who reads it, what runs it.

    `record` is what a run leaves behind, `readers` counts the code that consumes that record or
    answer (its own module and its own tests never count), and `invoker` names what runs it --
    `ci:<workflow>`, `gate:<target>`, `alias:<targets>`, or `manual`. A row where `invoker` is
    `manual` and `readers` is 0 is the deletion queue: nothing runs it and nothing reads it, so
    tomorrow's maintainer pays for it and no decision is improved. The numbers are declared here
    and re-derived by `scripts/tests/test_explain_provenance.py`, because a declared 6 that the
    tree cannot show is the same lie as a gate nobody runs.

    **What counts as an invoker, and as a reader: one convention, and it is this.** An
    `[[instrument]]` row in `harness/selftest.toml` is **both**, and that row's own
    `invoker = "manual: ..."` does not overrule it. That field says nobody is *claimed* as an
    invoker to grep for (`harness/core/selftest.py:189-191`; the registry's header says it cannot
    see whether an invoker matters). It never says nothing executes the command: `make selftest`
    runs every registered row unconditionally (`harness/core/selftest.py:540`), and the row's
    `valid`/`invalid` grading reads a value out of the answer. So an instrument row makes the
    target `gate:selftest` with `readers` at least 1. `gate:<target>` means "another make target
    runs it", gate or not: `capacity-report` and `explain` are `gate:selftest` and `reap` is
    `gate:ops`, though `selftest` and `ops` are declared non-gates. A non-comment `run:` line in
    `.github/workflows/` makes it `ci:<workflow>`. Five rows predate this convention and still
    disagree with it -- `impact-base`, `card`, `find`, `impact`, `vocabulary` -- listed rather than
    rewritten, because they belong to other lanes. The queue does not trust any of this alone: it
    re-derives the two mechanical halves (`derived_invokers`) and refuses to print a row the tree
    runs, so a stale declaration cannot offer to delete something a gate executes.
    """

    target: str
    record: str  # the file, ledger or run row a run leaves behind, or "none"
    readers: int  # code that consumes its record or answer; its own module and tests never count
    invoker: str  # "ci:<workflow>" | "gate:<target>" | "alias:<targets>" | "manual"
    declared: str = ""  # why a cell here is declared and not re-derivable from the tree
    unaudited: str = ""  # why nobody has filled this row in yet; empty means the row was audited
    question: str = ""  # the row's line on `make card`; empty = not on the card
    call: str = ""  # the words after `make <target>` on the card, placeholders in <angle>s


#: The bar, one row per target. The three cells and the invoker/reader convention are in
#: `Provenance`'s docstring - one owner for that rule, so a lane cannot have to choose between two.
#:
#: Two renderings read this one table, so the short one cannot disagree with the long one: `make
#: explain` prints every row, and `make card` prints the rows whose `question` is filled in - one
#: line per row, the lane's own words and the command that answers it, generated into
#: `docs/harness/HEAD.md` and kept current by `scripts/tests/test_toolbelt_card.py`. An empty
#: `question` means "not on the card", which is the default: the card is a selection, never a copy.
#:
#: A row that nobody has audited yet carries `unaudited="<why>"` and is legal: a target other lanes
#: land after this table was cut is "not audited yet", not "the tree is wrong" (STANDARD-CHANGELOG
#: 19), and `make explain` prints the count. What is never legal is a target with no row at all -
#: that is a target nobody decided about, which is the defect this table exists to name.
PROVENANCE: tuple[Provenance, ...] = (
    Provenance("briefs-lint", "none", 0, "manual"),
    Provenance(
        "capacity-report",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row, which runs "
        "`make capacity-report` and requires a line carrying a number (valid) and a refusal "
        "(invalid); `make selftest` is the invoker, wired into `nightly.yml`'s guards job. "
        "Before that row was counted this read 0/manual and the report was only ever read by "
        "the owner",
    ),
    Provenance(
        "card",
        "docs/harness/HEAD.md's TOOLBELT-CARD block",
        1,
        "manual",
        declared="read by `scripts/toolbelt_card.py --write`, the only writer of the block, and "
        "by the currency test that fails when the committed block differs from a fresh render; "
        "the reader that matters is a lane before its first grep, which is not code",
    ),
    Provenance("check-sizes", "none", 3, "gate:verify-static"),
    Provenance(
        "check-sizes-changed",
        "none",
        2,
        "gate:verify-static",
        question="is my change small enough?",
        call="BASE=HEAD~3",
    ),
    Provenance("check-sizes-delta", "none", 1, "manual"),
    Provenance("concepts", "docs/concepts.md", 2, "manual"),
    Provenance(
        "claims",
        "claims.jsonl",
        2,
        "gate:selftest",
        declared="`harness/selftest.toml:126` runs `make claims ARGS=--score` for its valid probe and "
        "reads a row back, so the row is invoker and reader. The second reader is code, not prose: "
        "`scripts/ops_page.py:60` (`claims_facts`) takes the Brier number and the open-claim count "
        "off the page into the night's rows. A second invoker, `make ops` (`scripts/ops.py:282`), "
        "is named `gate:selftest`'s shadow - `selftest` is what nightly.yml:713 runs, `ops` is "
        "nobody's. The earlier cell read 0/manual, on the true-but-irrelevant ground that the "
        "register's only in-code reader used to be its own writer",
    ),
    Provenance(
        "cost",
        "none",
        2,
        "ci:nightly.yml",
        question="will this run kill the machine?",
        call="CMD='pytest -q' ARGS='--cap 2048'",
    ),
    Provenance("cover", "evidence/page-coverage", 1, "manual"),
    Provenance(
        "crit",
        "evidence/reviews.jsonl, one row with grid: crit",
        1,
        "manual",
        declared="read by `scripts/denominator.py`, which counts the ledger's rows; the `--due` "
        "reader is `scripts/reviews.py`, the module that wrote the row, so it is not a second one",
    ),
    Provenance(
        "dead-names",
        "the triage table on stdout (exit 1 on a dead name)",
        0,
        "manual",
        declared="ADR-0077 names this sweep *the gate* and nothing invoked it until the target "
        "landed (2026-12-15). readers stays 0 because the same sweep already gates inside "
        "`verify-fast` as backend/tests/test_composition_dead_names.py, and a target's own test is "
        "not a reader: this target is the table a lane reads when that test is red in someone "
        "else's file",
    ),
    Provenance("defect-replay", "none", 0, "manual"),
    Provenance(
        "denominator",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml:139` is its `[[instrument]]` row: `make selftest` runs "
        "`make denominator`, requires a line carrying a number (valid) and a refusal on an unknown "
        "name (invalid), so the row is invoker and reader - `capacity-report`'s shape exactly. "
        "The earlier cell read 0/manual on the ground that 'no recipe runs it yet', which mistook "
        "the registry's `invoker = manual:` (nobody is *claimed*, so nothing is grepped) for "
        "nobody executing it",
    ),
    Provenance("dev-api", "none", 0, "manual"),
    Provenance("dev-web", "none", 0, "manual"),
    Provenance("dev-worker", "none", 0, "manual"),
    Provenance("docs", "openapi.json + frontend client", 0, "alias:docs-openapi,docs-validate"),
    Provenance("docs-drift", "none", 1, "ci:verify.yml"),
    Provenance("docs-openapi", "openapi.json, frontend client", 2, "gate:docs"),
    Provenance("docs-validate", "none", 1, "gate:docs"),
    Provenance("drills", "none", 0, "ci:nightly.yml"),
    Provenance("engine-ab", "evidence/engine-ab", 1, "manual"),
    Provenance(
        "evidence",
        "none",
        0,
        "manual",
        declared="it prints a path for a lane to paste, and nothing reads that path: the parents "
        "it creates are the record, and no code consumes them",
    ),
    Provenance(
        "explain",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row: `make selftest` runs "
        "`make explain` and requires a catalogue page carrying a count and a refusal on an unknown "
        "id. The same row's own `invoker` still says no recipe runs it, which was true until that "
        "row became a reader - the census counts the consumer, not the prose about the consumer",
        question="what does this red gate prove, and how do I fix it?",
        call="ARGS=verify-fast",
    ),
    Provenance("faces", "frontend assets", 0, "manual"),
    Provenance("faces-check", "none", 1, "gate:verify-fast"),
    Provenance(
        "fact",
        "none",
        0,
        "manual",
        declared="it prints one `evidence/facts.jsonl` row and writes nothing; `scripts/facts.py` "
        "owns that file, so it is no reader of it, and the reader that matters is a lane pasting "
        "the line into a brief - not code, so it shows in the deletion queue",
    ),
    Provenance(
        "facts",
        "evidence/facts.jsonl",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row runs `ARGS=--list` for its text "
        "and `ARGS=--id no-such-fact` for its refusal; `make fact` reads the file through the same "
        "module, so it is not a second reader",
    ),
    Provenance(
        "find",
        "none",
        1,
        "manual",
        question="does this already exist?",
        call="TERM=capacity",
    ),
    Provenance("flake-quarantine", "harness/quarantine.toml", 1, "manual"),
    Provenance("flake-test", "none", 1, "ci:nightly.yml"),
    Provenance("friction", "the shared inbox record", 0, "manual"),
    Provenance(
        "harness-docs",
        "none",
        0,
        "gate:verify-docs",
        declared="no `make` call names the target: the fifth stage of `make verify-docs` runs the "
        "same script, and that gate's exit code is the answer",
    ),
    Provenance(
        "help",
        "none",
        0,
        "manual",
        declared="it prints the card and one pointer to `make explain`; `scripts/toolbelt_card.py` "
        "renders it, so the tool is not a reader of its own output, and no gate or workflow "
        "invokes `make help` - the row shows in the deletion queue",
    ),
    Provenance(
        "impact",
        "none",
        1,
        "manual",
        unaudited="landed after this table was cut, and the row exists because `make card` "
        "names it: the audit is the impact-lane owner's",
        question="does my change break anything?",
        call="FILE=scripts/explain_targets.py",
    ),
    Provenance("impact-base", "none", 0, "alias:impact"),
    Provenance("instruments", "none", 1, "ci:nightly.yml"),
    Provenance("judge", "evidence/judge", 1, "ci:nightly.yml"),
    Provenance(
        "land-gate",
        "the lake row `make life` counts",
        1,
        "manual",
        declared="read by `scripts/life.py`, where `covered_by_gate` rises on that row "
        "(docs/harness/LIFECYCLE.md); `harness/selftest.toml` registers it rather than running it, "
        "so the lander types it after a merge",
    ),
    Provenance(
        "lane-start",
        "the work log's `## LOG` header and the lane's sidecar",
        1,
        "manual",
        declared="read by `harness/devx/worklog_lint.py`, which imports the block rule from "
        "`harness/devx/worklog_log.py` and reds a tracked log with no `## LOG`; a lane runs it "
        "first and nothing else does",
    ),
    Provenance(
        "lanes",
        "the lane ledger (git-common-dir/tea-lanes)",
        3,
        "ci:nightly.yml",
        question="is someone else editing this file?",
        call='CLAIM="scripts/toolbelt_card.py" LANE=belt-card',
    ),
    Provenance(
        "law-check",
        "none",
        1,
        "gate:verify-fast",
        unaudited="landed by the law-gate lanes after this table was cut; the row is a row so "
        "the target is decided about, and the audit is the law-gate owner's",
        question="are my claims true?",
        call="",
    ),
    Provenance(
        "life",
        "<shared checkout>/.cache/tdt-visibility/events.jsonl",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml:166` is its `[[instrument]]` row: `make selftest` runs "
        "`ARGS=--json` for text and a bad `--events=` path for the refusal, so it is invoker and "
        "reader; `make ops` (`scripts/ops.py:272`) is the second invoker, and `with_check` renders "
        "the page twice to compare. The earlier cell read 0/manual and said 'no gate and no "
        "workflow runs `make life`', which was true of neither the registry nor the night loop. "
        "Landed by queue4's lane/lifecycle after this table was cut",
    ),
    Provenance(
        "log-lint",
        "none",
        0,
        "manual",
        declared="a report over the lane corpus and nothing consumes it: "
        "`harness/devx/worklog_lint.py` prints it, `harness/selftest.toml` registers the entry "
        "point instead of running it, and no workflow or `verify-*` calls it (LAW-QUEUE 71) - "
        "manual with 0, so it enters the deletion queue",
    ),
    Provenance("mttc", "none", 1, "manual"),
    Provenance("mutation-score", "evidence/mutation", 0, "manual"),
    Provenance(
        "ops",
        "evidence/ops/<date>.md",
        0,
        "manual",
        declared="no gate, no workflow and no target runs `make ops`; `harness/selftest.toml` "
        "registers `scripts/ops.py` rather than judging it (a row that ran it would run the whole "
        "night), and no code reads the page it writes - manual with 0, so it enters the deletion "
        "queue. Retiring it is not the one-line replacement this queue promises: `scripts/ops.py` "
        "is the only invoker of `quick`, `reds`, `scorecard`, `life`, `claims`, `report`, `flakes` "
        "and `reap`, so deleting this target orphans five queue rows in one edit - the root has to "
        "be decided before any of its children are",
    ),
    Provenance("page-end", "none", 0, "manual"),
    Provenance(
        "quick",
        "none",
        0,
        "gate:ops",
        declared="`scripts/ops.py:207` runs `make quick` as the tree-shape step that has to come "
        "before the expensive ruler, so a lane is not its only invoker - this cell said it was. "
        "Readers stay 0 and the reason is a different one: the loop takes the exit code and the "
        "named stage, and a lane reading the page is not code. Its one invoker is `make ops`, "
        "which is itself in this queue with no reader, so retiring `ops` orphans this row rather "
        "than deleting this target",
    ),
    Provenance("pr-stack", "the three review branches", 0, "manual"),
    Provenance(
        "reap",
        "the `reap:` line on evidence/ops/<date>.md",
        1,
        "gate:ops",
        declared="`scripts/ops.py` runs `make reap ARGS=--execute` as its first step and reads the "
        "receipt line into the page; `harness/selftest.toml` registers it rather than running it, "
        "so that step is the only invoker",
    ),
    Provenance(
        "reds",
        "evidence/reds.jsonl",
        1,
        "gate:ops",
        declared="`scripts/ops.py:247` runs `make reds` and `scripts/ops_page.py:54` "
        "(`reds_facts`) reads the open count off its page into the night's rows - the code reader "
        "this cell denied. 'The landing pass's rule is a decision, not a reader' is true of the "
        "ledger's rows and false of the answer the loop folds",
        question="what is red, and where?",
        call="",
    ),
    Provenance("reel", "evidence/reel", 0, "manual"),
    Provenance(
        "reel-loop",
        "harness-local/evidence/house-frame/loop/index.html",
        0,
        "manual",
        declared="the reader is a designer editing styles/magazine/*.json and watching the served "
        "page; no code consumes it. docs/style-authoring.md instructed `loop.py` with no `--days` "
        "and argparse refused it, so the page and the target landed together (2026-12-15)",
    ),
    Provenance("reel-serve", "none", 0, "manual"),
    Provenance("reel-tests", "none", 0, "gate:verify-fast"),
    Provenance("reel-warm", "none", 0, "manual"),
    Provenance("report", "evidence/report.md + receipts", 2, "ci:nightly.yml"),
    Provenance(
        "reviews",
        "evidence/reviews.jsonl",
        2,
        "gate:selftest",
        declared="two readers: `harness/selftest.toml`'s `[[instrument]]` row runs `ARGS=--due` "
        "for its text and a bad `crit` page for its refusal, and `scripts/denominator.py` counts "
        "the ledger's rows and quarantines the backfilled ones",
    ),
    Provenance("sabotage", "none", 0, "ci:nightly.yml"),
    Provenance(
        "scorecard",
        "harness/scorecard/scorecard.md + .html",
        0,
        "gate:ops",
        declared="`scripts/ops.py:256` runs `make scorecard` and re-runs it with `--check` to "
        "compare the committed page with a fresh render, so 'nothing installed reads the page' was "
        "true while 'nothing runs it' was not. A whole-page comparison is not a field read, so 0 "
        "readers stands",
    ),
    Provenance("setup", "none", 0, "ci:verify.yml"),
    Provenance(
        "schema-doc",
        "docs/schema.md §3, between the GENERATED-DDL markers",
        0,
        "manual",
        declared="three pages (ADR-0004 step 1, docs/KNOWN-ISSUES.md, "
        "docs/onboarding/db-overview.md) claimed a CI step ran `--check`; none did, and all three "
        "now say the target is manual (2026-12-15). Never in `verify-fast`: its answer depends on "
        "the database being at *this* branch's head, and a shared dev database at another "
        "branch's head reports drift that is not in the tree",
    ),
    Provenance(
        "selftest",
        "none",
        0,
        "ci:nightly.yml",
        declared="wired into `nightly.yml`'s guards job beside `make instruments`: the gate that "
        "proves every instrument answers, refuses and is registered was itself run by nobody, so "
        "its own `UNREGISTERED (new)` and its stale `who` row went red for four days unnoticed. "
        "readers stays 0: it consumes other instruments' answers and prints its own page, and no "
        "code reads that page - its invoker is what keeps it, not a reader",
        question="is the tree sound at all?",
        call="",
    ),
    Provenance(
        "session-report",
        "evidence/session/aggregate.json",
        0,
        "manual",
        declared="the committed aggregate is compared only by its own `--check`; the "
        "deleted scripts/gen_utilization.py cited the same cut in prose and read no field of it "
        "(harness/session/utilization.py is the rule now)",
    ),
    Provenance("setup-browsers", "none", 0, "manual"),
    Provenance("setup-check", "none", 1, "gate:setup"),
    Provenance(
        "showcase-png",
        "harness-local/review/fd1-showcases/<name>/<frame>/page-NN.png",
        0,
        "manual",
        declared="docs/drawing-vocabulary.md step 3 is the instruction: a showcase is judged by a "
        "human at 100 % beside a reference, so no code reads the plates (target landed 2026-12-15)",
    ),
    Provenance("test-env-stripped", "none", 1, "ci:verify.yml"),
    Provenance("test-health", "none", 0, "manual"),
    Provenance("test-value", "evidence/test-value", 1, "manual"),
    Provenance("test-visible", "none", 1, "manual"),
    Provenance("tests", "receipt + lake run row", 3, "ci:verify.yml"),
    Provenance(
        "tier-census",
        "none",
        1,
        "gate:selftest",
        declared="its `[[instrument]]` row in harness/selftest.toml is both invoker and reader "
        "(`make selftest`, nightly); `make verify-docs` reads the same PROPOSAL.md line, so a "
        "stale pin is one red in two places and the number a person checks is the line it prints",
    ),
    Provenance(
        "upkeep",
        "none",
        0,
        "manual",
        declared="a page and nothing else: `--json` is the same table for a caller nobody has "
        "written, no gate and no workflow runs it, and the receipt it folds is the lake's, not its "
        "own - so it is manual with 0 readers and enters the deletion queue, which is the honest "
        "answer for a ranker read only by a person (measured on the tree that landed it)",
    ),
    Provenance("verdict", "none", 2, "ci:verify.yml"),
    Provenance("verify-commit", "none", 1, "gate:verify-full"),
    Provenance(
        "verify-changed",
        "receipt (the lake run row `make tests` lands)",
        1,
        "manual",
        declared="the receipt is read back by `make verdict` at the sha that produced it - the "
        "same record shape the `tests` row counts - so the run is visible to the merge gate "
        "while nothing invokes this target but the lane that typed it; the selection is read by "
        "that lane and by no code",
    ),
    Provenance(
        "verify-docs",
        "receipt",
        1,
        "ci:verify.yml",
        question="are my docs and links true?",
        call="BASE=HEAD~3",
    ),
    Provenance("verify-fast", "receipt + lake run row", 4, "ci:verify.yml"),
    Provenance("verify-full", "receipt + lake run row", 2, "ci:nightly.yml"),
    Provenance("verify-static", "receipt", 2, "gate:verify-fast"),
    Provenance("verify-static-changed", "none", 2, "manual"),
    Provenance(
        "verify-static-delta",
        "none",
        2,
        "manual",
        question="which lint and type findings did I add?",
        call="BASE=HEAD~3",
    ),
    Provenance("verify-tally", "none", 1, "manual"),
    Provenance("visibility-ingest", "the visibility lake", 1, "manual"),
    Provenance("visibility-report", "none", 0, "manual"),
    Provenance("vocabulary", "none", 0, "gate:verify-static"),
    Provenance("warm-compose", "none", 2, "gate:verify-fast"),
)


def derived_invokers(root: Path | None = None) -> frozenset[str]:
    """The make targets the tree itself runs, read from the two files that say so.

    `harness/selftest.toml`'s `[[instrument]]` rows (`make selftest` executes every one of them,
    `harness/core/selftest.py:540`) and a non-comment `run:` line in `.github/workflows/`. This is
    the mechanical half of `Provenance`'s convention, and it is what keeps the deletion queue
    honest: a declaration can be stale, the tree cannot.
    """
    base = root if root is not None else MAKEFILE.parent
    targets: set[str] = set()
    registry = base / "harness/selftest.toml"
    if registry.is_file():
        for row in tomllib.loads(registry.read_text()).get("instrument", []):
            targets |= _make_target(str(row.get("command", "")))
    workflows = base / ".github/workflows"
    for path in sorted(workflows.glob("*.y*ml")) if workflows.is_dir() else ():
        for line in path.read_text().splitlines():
            # A comment is prose about a command, never a command: nightly.yml says "`make
            # verify-full` is the proof" five lines above the step that runs something else.
            if not line.lstrip().startswith("#"):
                targets |= _make_target(line)
    return frozenset(targets)


def _make_target(text: str) -> set[str]:
    """The target of a `make <target>` in one line or command string; links and paths dropped."""
    found: set[str] = set()
    for match in re.finditer(r"(?i)\bmake\s+([a-z][a-z0-9-]*)", text):
        word = match.group(1)
        if word.isascii() and word.replace("-", "").isalnum():
            found.add(word)
    return found


def deletion_queue(
    rows: Sequence[Provenance] = PROVENANCE, derived: frozenset[str] | None = None
) -> tuple[Provenance, ...]:
    """The rows the bar retires: nothing invokes it and nothing reads it (MANAGER.md, 14 Dec).

    Membership is **derived, not declared**. A row declares `manual`/0 and the tree may still run
    the target - through an `[[instrument]]` row or a workflow - and a queue that offers to retire
    what a gate executes is worse than no queue. So the two mechanical facts are re-read here and
    any target they name is kept out; `kept_by_tree` reports the disagreement instead of burying
    it.
    """
    tree = derived_invokers() if derived is None else derived
    return tuple(
        row for row in rows if row.invoker == "manual" and row.readers == 0 and row.target not in tree
    )


def kept_by_tree(
    rows: Sequence[Provenance] = PROVENANCE, derived: frozenset[str] | None = None
) -> tuple[Provenance, ...]:
    """Rows whose declaration queues them while the tree runs them: a stale cell, printed."""
    tree = derived_invokers() if derived is None else derived
    return tuple(
        row for row in rows if row.invoker == "manual" and row.readers == 0 and row.target in tree
    )


def census_tail_lines(rows: Sequence[Provenance] = PROVENANCE) -> list[str]:
    """What the census prints after its counts: the queue, the stale cells, the unaudited rows."""
    return deletion_queue_lines(rows) + kept_by_tree_lines(rows) + unaudited_lines(rows)


def kept_by_tree_lines(rows: Sequence[Provenance] = PROVENANCE) -> list[str]:
    """The rows a declaration queues and the tree runs: 0 is the only quiet value."""
    kept = kept_by_tree(rows)
    if not kept:
        return []
    return [
        f"# KEPT BY THE TREE ({len(kept)}): declared manual + readers 0, and the tree runs it - "
        "correct the row, never the derivation:",
        "#   " + ", ".join(row.target for row in kept),
    ]


def unaudited_lines(rows: Sequence[Provenance] = PROVENANCE) -> list[str]:
    """The rows nobody has audited yet, as a counted census line: a state, not a failure."""
    pending = [row for row in rows if row.unaudited]
    return [
        f"# NOT YET AUDITED ({len(pending)}): a row exists and its audit does not - not a red, "
        "not a silence:",
        "#   " + (", ".join(row.target for row in pending) or "none"),
    ]


def deletion_queue_lines(rows: Sequence[Provenance] = PROVENANCE) -> list[str]:
    """The queue as census lines: a list nobody prints is a list nobody retires."""
    queue = deletion_queue(rows)
    return [
        f"# DELETION QUEUE ({len(queue)}): manual + readers 0 — retire with a one-line "
        "replacement, or name the reader and the invoker that keep it:",
        "#   " + ", ".join(row.target for row in queue),
    ]


__all__ = [
    "ALIAS",
    "NON_GATE",
    "NON_GATES",
    "PROVENANCE",
    "Alias",
    "Census",
    "NonGate",
    "Provenance",
    "alias",
    "census",
    "census_tail_lines",
    "deletion_queue",
    "deletion_queue_lines",
    "derived_invokers",
    "kept_by_tree",
    "kept_by_tree_lines",
    "makefile_targets",
    "non_gate",
    "tree_census",
    "unaudited_lines",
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
    Alias(
        target="impact-base",
        composes=("impact",),
        proves=(
            "nothing of its own: the same `scripts/impact.py` selection as `impact`, taken over "
            "the python files the branch changes against `BASE` instead of one `FILE`, printed "
            "as the command that would run them - its answer is `impact`'s, over a diff"
        ),
        cost="a second or two: one `git diff` and the same import graph `impact` reads",
        when=(
            "when the question is about the branch rather than one file - what does this commit "
            "reach; `make verify-changed BASE=<ref>` runs that same selection"
        ),
    ),
)
