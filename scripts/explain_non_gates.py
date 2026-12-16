"""The declared non-gate table: every recipe whose answer is the page, not the exit code.

`scripts/explain_targets.py` classifies every `make` target exactly once - a gate, an alias, or a
decided non-gate - and owns the rule that draws the line between them. The rows live here for the
same reason the gates catalogue does: the rule is a paragraph and the evidence is forty rows with
the fact that settled each one, so a module holding both is a module that cannot grow without a
split it did not choose. Nothing in this file is code; it is the declaration, and the census reads
it through `explain_targets.census()`.

A row is a decision, not an omission. `does` is what the recipe runs and `because` is the fact
that keeps it out of `scripts/explain_gates.py` - usually an exit code that reports only that the
tool could measure, sometimes a process that never returns. The table is alphabetical, because
nobody hunts for a recipe here; people arrive from the census line, or from a red they blamed on
the wrong thing.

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

from makefile_census import NonGate  # pyrefly: ignore[missing-import]

# Why each of these is not a gate. The rule is in the module docstring: the answer must be in
# this line, not in the exit code. Alphabetical, because nobody hunts for a recipe here; they
# arrive from the census or from a red somebody blamed on the wrong thing.
NON_GATES: tuple[NonGate, ...] = (
    NonGate(
        target="adoption",
        does=(
            "folds <runs>/receipts.jsonl into one row per lane/session - commands, scoped runs, "
            "corroborated receipts, which old forms it reached for, its first command - under a "
            "printed denominator (sessions in the lake / with any command / with a receipt); "
            "`ADOPTION_ARGS=--path FILE` reads another lake"
        ),
        because=(
            "the answer is the rate, not the exit code: a night where every lane bypassed still "
            "exits 0, and exit 2 means only that there was no lake to measure a rate in - the "
            "same shape `capacity-report` has, and calling it a gate would promise a red on a "
            "number nobody has agreed a floor for. No CI workflow runs it: a runner has no lake"
        ),
    ),
    NonGate(
        target="claims",
        does=(
            "lists the open predictions soonest-expiry first; `--score` is the calibration (hit "
            "rate + Brier per lane), `--judge` appends an outcome as a new row, `--check`"
            " refuses a "
            "claim with no falsifier, no expiry or a `written` later than its own commit, and "
            "`--check|--score --lane <name>` answers one lane's close as a tally a report can "
            "paste instead of describing"
        ),
        because=(
            "a register, not a verdict on the tree: exit 1 from `--expired` or `--check` says a "
            "prediction nobody measured, and the answer is the ledger (`claims.jsonl`) and the "
            "number in it - no CI workflow and no `verify-*` gate runs it, so a green here would"
            " be "
            "claiming a review nobody did"
        ),
    ),
    NonGate(
        target="upkeep",
        does=(
            "ranks every module by risk = churn/10 x lines/ceiling x (1 + fan-in/10) x contact, "
            "with a weeks-to-ceiling forecast and an orphan list; `ARGS=--json` is the same page"
        ),
        because=(
            "an oracle: the answer is in the sorted table and the exit code only reports that the "
            "tool could measure (0 ranked, 2 no git history to rank from) - no number in it is a "
            "pass or a fail, and two of its six inputs (contact, fan-in) can read NOT MEASURED "
            "without the page going red"
        ),
    ),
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
        target="card",
        does=(
            "prints the toolbelt in ≤ 15 lines, or with `--check` / `CARD_WRITE=1` compares and "
            "rewrites the generated block in `docs/harness/HEAD.md`"
        ),
        because=(
            "the answer is the page it prints, not the exit code: `--check` exits 1 for a page "
            "that drifted from `scripts/explain_targets.py`, which is a fact about the docs, "
            "never about the tree - and the bare form writes nothing"
        ),
    ),
    NonGate(
        target="help",
        does=(
            "prints the card plus one line pointing at `make explain`, where every target and the "
            "decision it changes lives"
        ),
        because=(
            "the answer is the page it prints and nothing else: it takes no argument and its exit "
            "code reports only that the card rendered. The door is the thing this target is, and "
            "`scripts/tests/test_tool_inventory.py::test_first_minute` holds the rc 0, the single "
            "pointer and the rows that resolve"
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
        target="search",
        does=(
            "resolves a working search binary by *running* it (`rg` on `PATH`, the absolute "
            "`/Users/dkat/.pi/agent/bin/rg`, `git grep`, `grep -rn`), prints which one it used and "
            "what that one hides, then prints the hit lines; a miss is only reported after the "
            "same binary in the same tree finds the known-present control phrase"
        ),
        because=(
            "the answer is the hit lines, not the exit code: exit 0 covers both `4 hits` and `a "
            "proved miss`, and the one number a caller could gate on - exit 2 - means the search "
            "did not run, which is a fact about this host's `PATH` and not about the code under "
            "review. Bare `rg` returned 127 in three lanes in one night while `command -v rg` "
            "succeeded, and empty stdout read exactly like `no matches`; that is why the "
            "refusal lives in the command instead of in a gate a lane must remember to type"
        ),
    ),
    NonGate(
        target="selftest",
        does=(
            "runs every instrument registered in `harness/selftest.toml` with a valid input (it "
            "must answer), an invalid one (it must refuse: `NOT MEASURED`, exit 2, or a line "
            "naming the absence), times each, checks its invoker and prints one page in 90 s"
        ),
        because=(
            "its subject is the instruments, not the product: a red row names a tool that stopped "
            "answering or stopped refusing, and every gate it guards has its own entry here, so "
            "this is the loop's own report. Exit 1 says an instrument failed to answer, which is "
            "not a fact about the code under review. Provisional: if the owner rules that its "
            "exit code is the answer, it needs a Gate entry in `scripts/explain_gates.py`, which "
            "was at its 948-line budget when this landed and must be split first"
        ),
    ),
    NonGate(
        target="scenarios",
        does=(
            "builds a labelled, adversarial case tree per instrument (15 impact, 18 doc-gate, 14 "
            "counter), writes a labels file per instrument, and prints `instrument · cases · "
            "recall · precision · fallback-correct`; `--instrument NAME` narrows the run and "
            "`--keep DIR` leaves the trees and labels for a reader"
        ),
        because=(
            "its subject is the instruments' judgement, not the product: exit 1 names an "
            "instrument whose recall fell below its declared floor, which is a fact about a tool "
            "and not about the code under review -- the same class as `selftest` beside it. It is "
            "fast enough (47 cases, 2.4 s) to be the one reversal: a Gate entry in "
            "`scripts/explain_gates.py` would put it in `verify-static`, and that file is at its "
            "948-line budget, so a split comes first"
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
        target="trial-report",
        does=(
            "folds the receipts lake into sessions per lane (split on a silence longer than "
            '"GAP"), prints one row per session -- first legal command, the scoped tool it '
            "discovered, time to it, bypasses, rows -- then the arm aggregate and the two "
            "pre-registered claims (`C2`, `C3`) with their denominators"
        ),
        because=(
            "it measures the harness's adoption, not the product: exit 2 means it measured nothing "
            "(no lake, an unreadable one, or an empty selection) and an empty blind arm prints "
            "`0 of 0 measured` rather than `0 of 12`, so its exit code is never a fact about the "
            "code under review and no gate can own it"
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
        target="dead-names",
        does=(
            "prints the composition tree's names that nothing calls, with the register row for "
            "each, and exits 1 on one with none (scripts/check_dead_names.py, ADR-0077)"
        ),
        because=(
            "the verdict is the table, not the code: the same sweep already gates inside "
            "`verify-fast` as backend/tests/test_composition_dead_names.py, and this target is "
            "the reader a lane opens when that test is red in a file it does not own"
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
        target="reviews",
        does="reads `evidence/reviews.jsonl`; `ARGS=--due` and `--check` judge it",
        because="as `reds` does, it guards a record: 1 is a row it cannot honour (MANAGER.md)",
    ),
    NonGate(
        target="crit",
        does='prints the five questions and records one `grid: "crit"` row, no shot, no model',
        because="an unanswered critique reads `not yet worth reading` -- a state of the record",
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
        target="fact",
        does="prints one `evidence/facts.jsonl` row: claim, source, and the command proving it",
        because=(
            "a reader for a brief to paste from, not a measurement: exit 1 is 'no such id', and "
            "the verdict on the tree belongs to `make facts ARGS=--check`"
        ),
    ),
    NonGate(
        target="facts",
        does="regenerates evidence/facts.jsonl from the tree, or re-runs every row's verify",
        because=(
            "both modes can exit 1, but neither is wired into a verify target on purpose: a fact "
            "that moves when another lane lands is a pre-write check for the lane that cites it, "
            "not a repo-wide red, and that wiring is the owner's call to make"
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
        target="impact",
        does=(
            "reads one path and prints what imports it, what it imports, and the tests its "
            "reverse import closure reaches (`make impact FILE=<path>`) - the selection "
            "`make verify-changed` runs, shown as a command instead of run"
        ),
        because=(
            "a map, not a verdict on the tree: the answer is the command it prints and its exit "
            "1 only says the path could not be read, so `make verify-changed` is the gate that "
            "runs what this shows - and the graph's blind spots are that gate's fallback to name"
        ),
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
        target="land-gate",
        does="re-runs the static gate at a merge sha and records the lake row `make life` counts",
        because="exit 1 is an already-merged landing's health, not a call on the tree you hold",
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
        target="lane-start",
        does=(
            "a lane's first command: writes the work log's `## LOG` header with an opening row "
            "stamped `observed`, opens the sidecar through the same resolver as `evidence`, "
            "prints both paths and the three rungs the trial scores"
        ),
        because=(
            "it opens two files and judges nothing, and its exit code answers only whether it "
            "could write: the red for a missing `## LOG` is the work-log lint's, not this one's"
        ),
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
        target="life",
        does=(
            "derives the four lifecycle events from the claim ledger, the lake and"
            " `git log --merges`, then prints lead time, change-failure, wip age and the gap"
        ),
        because=(
            "an oracle, not a verdict: it exits 2 only when it could measure nothing, and the "
            "answer is in the page (`NOT MEASURED (n 0 · no claim 16)` is a reading, not a "
            "failure). Making a missing end red would teach a lane to hide the lane it lost"
        ),
    ),
    NonGate(
        target="log-lint",
        does=(
            "two rules over lane work logs from one tracked home (`harness/devx/`): the §10 block "
            "(one row per kit verb, seven values) and the `## LOG` block the trial's strict rung "
            "reads, each naming the file and the fix; `ARGS='--summary'` is the per-verb roll-up "
            "the beta report reads, `--verbose` prints every log"
        ),
        because=(
            "it reports on the lane corpus, not on the product: enforced means the **tracked** "
            "`evidence/worklogs/lanes/*.md`, and the gitignored `harness-local/` copy is counted "
            "report-only, so exit 1 says a lane's log is thin - a lane commits the fix. No CI "
            "workflow and no `verify-*` chain calls it, so a green here would be claiming a review "
            "nobody did (LAW-QUEUE 71)"
        ),
    ),
    NonGate(
        target="measure",
        does="what states a number about a noun, with `file:line` and one runnable command",
        because=(
            "the answer is the table, not the code: exit 2 means the noun matched none of the four "
            "derived sources, the shape `find` has; a gate would promise a red on a noun nothing "
            "measures"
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
        target="ops",
        does=(
            "runs the unattended loop in order — `reap` first (the test trees whose lane is gone), "
            "`selftest`, the ordered landing queue (measured, "
            "never merged), `report`/`scorecard`/`life` and their `--check`, `reds`/`claims`/"
            "`flakes` — then writes `evidence/ops/<date>.md`: what ran, what is green, three "
            "numbers, the queue, and what needs the owner with a reversible default and a date"
        ),
        because=(
            "the answer is the page and the ordered list on it, not the exit code: exit 1 is kept "
            "for the two hard stops (`selftest` red, or no page at all) and exit 2 says a row is "
            "red or NOT MEASURED — which is normal overnight (an open red, a dirty `scorecard "
            "--check`) and must not stop a landing. Provisional: the day a person types it in CI "
            "and its exit code decides a merge, it becomes a Gate and needs a row in "
            "`scripts/explain_gates.py`"
        ),
    ),
    NonGate(
        target="reap",
        does=(
            "lists every pytest/python process whose parent is gone (`ppid` 1) or whose checkout "
            "has no live claim and no commit in 30 minutes, with RSS and age; kills nothing "
            "without `--execute`, which ends with `reaped N process(es), M MB`"
        ),
        because=(
            "the answer is the list, not the exit code: `0` means nothing was found OR everything "
            "named was ended, so a green here is `the leak is not mine to report` and a red would "
            "be indistinguishable from a reaper that found and fixed the leak. A process under a "
            "live claim is never touched, and `make ops` reads its receipt line as a fact on the "
            "page rather than as a pass/fail"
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
        target="reel-loop",
        does=(
            "watches `styles/magazine/*.json` and, on each save, recomposes the named corpus "
            "days, shoots them through the reel's own shooter and rewrites one served page "
            "(scripts/edition_reel/loop.py, docs/style-authoring.md)"
        ),
        because=(
            "it never returns until the designer stops it, and its answer is the page a human "
            "looks at: a style error prints a typed card beside the spread it broke instead of "
            "an exit code, and the gate over this code is `make reel-tests`"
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
        target="schema-doc",
        does=(
            "regenerates the DDL block of docs/schema.md from the live database, or compares it "
            "with `ARGS=--check` (scripts/gen_schema_doc.py, ADR-0004)"
        ),
        because=(
            "it needs a migrated database, and its answer is a fact about the machine's "
            "migration head as much as about the tree: on 2026-12-15 a shared dev database at "
            "another branch's head reported drift this branch does not have. A verdict that "
            "depends on which lane migrated last cannot be a gate"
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
        target="showcase-png",
        does=(
            "pours one showcase definition through the composer's own functions and shoots it "
            "through the real reader, one PNG per frame (scripts/showcase_png.py, "
            "docs/drawing-vocabulary.md step 3)"
        ),
        because=(
            "a drawing: a plate is judged by a human at 100 % beside a reference, so nothing "
            "reads the exit code for a look, and a missing picture is drawn as a named absence "
            "rather than a red"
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
