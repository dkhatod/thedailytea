"""The provenance table: every `make` target's three facts, in one place a lane can read.

`scripts/explain_targets.py` owns the *census* - which target is a gate, an alias or a declared
non-gate - and this module owns the **rows** that answer what each one records, who reads it, and
what runs it. The split is the 700-line ceiling, and it is the honest shape: the census is code
(one function per rule) and this is data (one row per target), and a reader looking for "who reads
`make card`" should not have to scroll past a census.

Nothing here decides anything. `scripts/explain_targets.py` re-exports both names, so a caller that
imported `explain_targets.Provenance` or `.PROVENANCE` before this file existed is unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass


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
    Provenance(
        "brief-check",
        "none",
        0,
        "manual",
        declared="`harness/selftest.toml` registers it under `[[registered]]`, not "
        "`[[instrument]]` - a row that ran it would prove the tool answers over one machine's "
        "private briefs - so nothing invokes it and no code reads the refusal; the reader is the "
        "lane that typed it as its second command",
    ),
    Provenance("briefs-lint", "none", 0, "manual"),
    Provenance(
        "bombadil-sources",
        "harness-local/scratch/bombadil-sources/run-<n>.trace",
        0,
        "ci:nightly.yml",
        declared="the nightly bombadil-sources job runs one to three 60 s Bombadil runs and "
        "uploads the traces; the reader is the human reviewing a violation into "
        "evidence/reds.jsonl and deciding the trial at its 2026-12-26 expiry "
        "(docs/bombadil-trial-design.md), so no code reads the trace",
    ),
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
        "adoption",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row, which runs "
        "`make adoption --path <fixture lake>` on three sessions and requires a line carrying "
        "the rate (valid) and an exit 2 when there is no lake (invalid), so `make selftest` is "
        "the invoker and its grading is the code reader. Every reader that matters is a lane "
        "reading the top line before its next command, which is not code this tree can count. "
        "No card row: the card is the day-one questions, and 'did I reach for the old form' is "
        "asked after the first grep, not before",
    ),
    Provenance(
        "card",
        "docs/harness/HEAD.md's TOOLBELT-CARD block",
        2,
        "gate:selftest",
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
    Provenance(
        "parameter-proofs",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row runs `make parameter-proofs` for "
        "its valid probe and reads a row of numbers (the party count), so that row is both "
        "invoker and reader; a refusal (`--only no-such-row`) is the invalid probe. The reader "
        "that matters is a lane about to quote one of its numbers, which is not code. No card "
        "row: the card answers the day-one questions, and 'has this number been moved' is not "
        "one a stranger asks before their first grep",
    ),
    Provenance("concepts", "docs/concepts.md", 2, "manual"),
    Provenance("config", "none", 1, "gate:selftest"),
    Provenance(
        "claims",
        "claims.jsonl",
        2,
        "gate:selftest",
        declared="`harness/selftest.toml:126` runs `make claims ARGS=--score` for its valid "
        "probe and reads a row back, so the row is invoker and reader. The second reader is code, "
        "not prose: "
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
        "escapes",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row, which runs "
        "`make escapes` and requires a line carrying the reading (valid) and an exit 2 on "
        "`ARGS=--since 2099-01-01` (invalid), so `make selftest` is the invoker and its grading "
        "is the code reader. It is no gate itself - it measures the ledgers and git rather than "
        "judging the product, and stays a declared non-gate in the census; exits 2 when nothing "
        "it read was decidable. No card row: the card is the day-one questions, and 'has a class "
        "of defect outrun its gate' is asked after the gates have landed, not before the first "
        "grep",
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
        "gate:selftest",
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
        2,
        "gate:selftest",
        question="does my change break anything?",
        call="FILE=scripts/explain_targets.py",
    ),
    Provenance(
        "impact-base",
        "none",
        1,
        "gate:selftest",
        declared="`impact-base` has its own recipe (Makefile::impact-base) and its own "
        "[[instrument]] row, so `make selftest` runs it; the ALIASES row says it *composes* "
        "impact's selection, which is what the answer shares, not what runs it",
    ),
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
    Provenance("land-check", "none", 0, "manual"),
    Provenance("land-suite", "the suite-green receipt it writes", 1, "manual"),
    Provenance(
        "lake",
        "none",
        0,
        "manual",
        declared="one printer, two names: the recipe is `adoption`'s verbatim, and the "
        "`[[instrument]]` row in harness/selftest.toml that invokes and grades it runs `make "
        "adoption` - `gate:selftest` is that row's cell, not this name's. Its reader is the "
        "audit's reviewer asking what the lake says, not code this tree can count",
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
    Provenance(
        "measure",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row runs `make measure TERM=spreads` "
        "and needs a line of the table (valid) plus the exit 2 that names the topics for a noun "
        "nothing measures (invalid), so that row is both invoker and reader. Nothing else consumes "
        "the table: `scripts/tests/test_measure.py` reads it, which its own module and its own "
        "tests never count. The reader that matters is a lane asking what prints a number about "
        "a noun -- two blind lanes paid 25 and 38 minutes apiece for that answer -- and that "
        "reader is not code this tree can count",
    ),
    Provenance(
        "owns",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row runs `make owns TERM=enlarge` and "
        "needs a line of the table (valid) plus the exit 2 that names the words it does hold when "
        "no TERM is given (invalid), so that row is both invoker and reader. Nothing else consumes "
        "the table: `scripts/tests/test_owns.py` reads it, which this row's convention never "
        "counts. The reader that matters is a lane in its first ten minutes -- four blind lanes "
        "paid 6, 8, 20 and 25 minutes for this answer -- and that reader is not code this tree "
        "can count",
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
        "reachable",
        "none",
        0,
        "gate:verify-static",
        declared="`make reachable` prints the page and no code consumes its answer - readers 0, "
        "and `scripts/reachable_pins.json` is an input, not a record it leaves. Its `--check` is "
        "the gate, and `make verify-static` runs that as a stage step directly rather than through "
        "`make reachable`, so `verify-static` is the invoker and no workflow names the target. "
        "`harness/selftest.toml` registers `scripts/reachable.py` rather than judging it: its one "
        "refusal is the committed pins disagreeing with the real tree, which no row `setup` can "
        "plant in a temp home",
    ),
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
        "search",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row is the invoker and the reader: it "
        "runs `TERM=single cost rule` for text and no `TERM` at all for the usage refusal. It "
        "records nothing - `scripts/repo_search.py` prints its hits and leaves no file behind - "
        "and it is deliberately **not** on `make card`: the card is capped at 15 lines and its 13 "
        "rows are other lanes', so the one line a lane needs lives in `AGENTS.md`'s search rule "
        "instead of evicting a row a second reader depends on",
    ),
    Provenance(
        "search-selftest",
        "none",
        0,
        "gate:selftest",
        declared="a gate a lane types by hand: its subject is the search tooling, and no "
        "workflow runs it because a runner's tree has no ignored material to be blind about",
    ),
    Provenance(
        "scenarios",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row, which runs `make "
        "scenarios` and requires a numbered row and a refusal; `make selftest` is the invoker, "
        "wired into the nightly guards job beside `make instruments`. No file is left behind: the "
        "corpus is a table and an exit code, and a `--keep` run writes a temp tree only when a "
        "person asks for one. Provisional: 2.4 s for 47 cases is fast enough for `verify-static`, "
        "and the reversal is a Gate entry in `scripts/explain_gates.py` (at its 948-line "
        "budget) plus one recipe line",
    ),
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
    Provenance(
        "trial-report",
        "none (an answer, not a file: the receipts lake is its input and one row per session is "
        "its output)",
        1,
        "gate:selftest",
        declared="the reader is `make selftest`: its `expect = row` grading reads a number out of "
        "the answer, so the row is an invoker and a reader the moment the instrument row landed. "
        "The reader that matters for the trial -- the manager who reads the two claim lines and "
        "dispatches the arm -- is a decision, not code, and `--json` exists for the consumer "
        "nobody has wired yet",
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
    Provenance(
        "test-taxonomy",
        "harness/report/test-taxonomy-queue.json",
        0,
        "manual",
        declared="`ARGS=--queue` is the only writer and the committed file is read by "
        "`scripts/tests/test_taxonomy.py`, its own test, which this row's convention never "
        "counts; no workflow or `[[instrument]]` row runs the target, so its reader is the "
        "person who asked for the taxonomy instead of the ratchet the suite runs",
    ),
    Provenance(
        "tip-audit",
        "none",
        1,
        "gate:selftest",
        question="are the four walls still describing this tree?",
        declared="its `[[instrument]]` row in harness/selftest.toml is the invoker, the same "
        "`gate:selftest` shape as `tier-census`: no workflow runs it yet, and the receipt it folds "
        "is the catalogue's, not its own. `make sabotage` and `make parameter-proofs` are the "
        "walls it watches; it reads their registries and runs none of their proofs",
    ),
    Provenance("test-value", "evidence/test-value", 1, "manual"),
    Provenance("test-visible", "none", 1, "manual"),
    Provenance("tests", "receipt + lake run row", 3, "ci:verify.yml"),
    Provenance("tests-fe", "receipt + lake run row", 3, "ci:verify.yml"),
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
    Provenance(
        "vocabulary",
        "none",
        1,
        "gate:selftest",
        declared="`make verify-static` runs the *script* (Makefile::verify-static) rather than the "
        "target; the [[instrument]] row runs `make vocabulary`, so selftest is its invoker",
    ),
    Provenance("view", "none", 1, "gate:selftest"),
    Provenance(
        "walls-refresh",
        "the certificate file `scripts/tip_stamps.json` and the measured seconds beside it",
        0,
        "manual",
        declared="the code that names this command is `scripts/tip_audit.py` (the refusal it "
        "prints) and `scripts/tip_stamps.py` (the verb itself); both are their own modules and so "
        "count zero readers by this table's rule -- the lane whose `STALE` red printed it is the "
        "reader, and the deletion queue is right to ask. It is not a candidate for retirement: "
        "deleting it leaves `certs()` pointing at a four-step recipe no lane retypes under "
        "pressure, and `--record` alone certifies walls nobody read",
    ),
    Provenance("warm-compose", "none", 2, "gate:verify-fast"),
    Provenance(
        "worktrees",
        "none",
        0,
        "manual",
        declared="a view and pruner for this machine's worktrees, not a product invariant: no "
        "gate and no workflow runs it, and its `--apply` arm removes directories and branches, "
        "so it is manual with 0 code readers and sits in the deletion queue like `upkeep` - the "
        "answer is the plan it prints, and `scripts/tests/test_worktree_prune.py` is its proof",
    ),
)
