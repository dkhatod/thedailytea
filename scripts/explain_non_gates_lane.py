"""The lane's own non-gates, spliced: look-ups, the premise check, and one report.

The measurement instruments a lane runs beside its editor (`grab-probe`) live here too,
for the reason this splice exists: the owner table is full. `explain_non_gates.py` owns the
declared non-gate table and the rule that draws its line; this is
the fourth splice of a shape that was already here three times (`explain_gate_shape.py` holds the
`Gate` dataclass, `explain_gate_audit.py` and `explain_gate_lane.py` hold two tables spliced into
one tuple). It exists for the reason those did: the owner table sat **1 line** under its recorded
700-line budget, so the next classified target could not be added without raising a ceiling or
compressing a row, and a wall that recurs is a missing seam, not bad luck.

The line between the tables is **what a lane reaches for beside its editor**: the verbs that
answer "does this already exist / where is it measured / where does this string appear / what
does this setting change / which doc governs this path" - `measure`, `search`, `config`,
`concepts` and `where` - the premise
check it arrives holding (`brief-check`), the reports over what the harness has measured
about itself - the test-value queue (`test-taxonomy`) and the second number (`escapes`) - and
the probes that answer with evidence on a seeded pool rather than a verdict (`pictures-probe`).
Every one's answer is a table or a measurement, and a non-zero
exit is a refusal or a red on its own artefact (a missing argument, a queue that would not be the
rule), not a verdict on the product. `lake`, the other report, is an `Alias` of `adoption`'s own
entry in `scripts/explain_targets.py`: its recipe is `adoption`'s verbatim, so it has no row of
its own here. The product's non-gates stay next door (`engine-ab` is there because it measures the
product's own compose cost). Ruling (lane/visuals-10x-2, 2026-12-18): a probe's row stays here and
this line names probes, because `explain_non_gates.py` sits at its 700-line budget; moving
`pictures-probe` beside `engine-ab` waits for that table's split.

Nothing in this file is code: it is the declaration that `explain_targets.census()` reads through
`explain_non_gates.NON_GATES`.
"""

from __future__ import annotations

from makefile_census import NonGate  # pyrefly: ignore[missing-import]

#: The lane's own non-gates: the look-up verbs moved here verbatim from the owner table, plus
#: the premise check and the report over the harness's own test measurements.
LANE_NON_GATES: tuple[NonGate, ...] = (
    NonGate(
        target="grab-probe",
        does=(
            "runs one paper's source grab through the worker path with telemetry on and prints "
            "per source and per stage what the grab cost (HTTP, parse, picture header reads, "
            "store_batch, DB, wait) with the network floor / local / tail decomposition"
        ),
        because=(
            "a measurement, not a verdict: it needs a seeded scratch DB and the live origins, "
            "and the answer is the table it prints, never the exit code"
        ),
    ),
    NonGate(
        target="pictures-probe",
        does=(
            "drives one issue through the worker path on a scratch pool and prints the picture "
            "pipeline's worst-first leaderboard: stage ms, per-model ms, decoded vs placed"
        ),
        because=(
            "an evidence run on a seeded pool, not a verdict: the answer is the leaderboard and "
            "its raw JSON, and the exit only says whether the worker job raised"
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
        target="config",
        does=(
            "prints every Settings key from backend/app/config.py's pydantic model as "
            "key · default · type · what it changes · source, plus a MISSING list; "
            "`KEY=<name>` explains one key with its env vars"
        ),
        because=(
            "a lookup over the model, not a verdict on the tree: exit 2 means the model could "
            "not be imported or read (NOT MEASURED), and MISSING exits 0 as a report for the "
            "owner; no CI workflow or verify gate runs it"
        ),
    ),
    NonGate(
        target="where",
        does=(
            "routes one repository path to its context record "
            "(`make where REL=backend/app/main.py`)"
        ),
        because=(
            "a lookup: it prints the map record and exits 2 on a missing REL= path, not on the tree"
        ),
    ),
    NonGate(
        target="land-check",
        does=(
            "runs the landing floor: the owner tests by the diff, the parity trio, `check_sizes "
            "--changed`, the static delta, the whole-tree unmarked-comment pins, the pins "
            "re-derived and `tip-audit --require-tip`, "
            "one line per step with its exit code (exit 2 NOT MEASURED if BASE is missing or "
            "is not a sha)"
        ),
        because=(
            "an alias of the existing verbs whose answer is their own exit codes printed one line "
            "per step; it adds no measurement of its own and no suite receipt is required. CI "
            "invokes it (verify.yml's `Landing floor` step): the floor is one verb there, not a "
            "gate of its own; the landing gate is verify-changed BASE=<sha>"
        ),
    ),
    NonGate(
        target="land-suite",
        does=(
            "runs the whole Python suite (`scripts/tests backend/tests harness/tests`, "
            "`land_suite_config.SUITE_PATHS`) on a clean tree through `observe run land-suite` "
            "(parallel xdist argv; the truth run's `runs`/`test_results` rows land in the lake) "
            "and writes `evidence/suite_green.json` from that run row (digest over `git "
            "ls-files -s` minus the receipt; `scope` = SUITE_PATHS, and `suite_green` refuses a "
            "narrower scope); with `BASE=<tip>` it first records the landing's shadow selection "
            "at the tree's head sha (`observe affected --record`)"
        ),
        because=(
            "its exit code is pytest's own and the answer is an optional truth receipt, not a "
            "landing gate: a dirty tree is refused (exit 2) and a failing suite writes no receipt. "
            "verify.yml's land-suite job is manual workflow_dispatch only, never pull request or "
            "push, so no landing is blocked on it"
        ),
    ),
    NonGate(
        target="land-corpus",
        does=(
            "runs every corpus-referencing test file "
            "(`land_suite_config.CORPUS_QUALITY_FILES`) where `harness-local/corpus/real` "
            "exists, refuses exit 2 NOT MEASURED without the private corpus, refuses any"
            " non-xfail skip, reds on any red test and writes `evidence/corpus_quality.json`"
            " only when green; `land-check`'s "
            "corpus-quality step is exit 0 NOT MEASURED where the corpus is absent (CI)"
        ),
        because=(
            "its exit code is pytest's own and the answer is the receipt it writes on a tree "
            "that carries the untracked private corpus CI cannot provide; not a verify gate"
        ),
    ),
    NonGate(
        target="land-train",
        does=(
            "merges k reviewed-clean branches into a fresh `origin/land/final5` in its own "
            "worktree, refuses the whole train on a missing or blocked verdict, resolves "
            "derived-only conflicts mechanically and re-derives, stops on any other conflict, "
            "runs `land-check`'s diff-scoped half per branch and the suite once at the tip, "
            "commits the receipt alone, then pushes fast-forward"
        ),
        because=(
            "it composes the existing floor verbs (`review_verdict`, `rederive`, `land_check`'s "
            "suite and floor checks) and its exit names the lane and stage in its own output; "
            "its suite run is an optional local truth run, not a landing gate"
        ),
    ),
    NonGate(
        target="escape-rate",
        does=(
            "prints the landing's escape rate over the last recorded shadow selections: "
            "`NOT MEASURED` / `judged — 0 not-selected failure pairs` / `K of N not-selected "
            "failure pairs`, with the excused / pre-existing split and the over-selection "
            "(selected nodeids that passed over selected nodeids the truth run contained) — one "
            "line per landing from `impact_numbers.escape_report` over `compute_escapes`"
        ),
        because=(
            "a reading, not a gate: thresholds stay reported until ≥12 judged landings "
            "(records/studies/escape-evaluation-2026-12-16.md), so exit 0 covers both `K of N` "
            "and NOT MEASURED; exit 2 only refuses an argument the tool cannot honour"
        ),
    ),
    NonGate(
        target="measure",
        does="what states a number about a noun, with `file:line` and one runnable command",
        because=(
            "the answer is the table, not the code: exit 2 means the noun matched none of the four "
            "derived sources; a gate would promise a red on a noun nothing measures"
        ),
    ),
    NonGate(
        target="brief-check",
        does=(
            "runs every premise a brief made checkable, refusing ABSENT and DRIFTED; a "
            "target row yields RESOLVES (a name resolving, never what it prints) and only a "
            "count row yields OK"
        ),
        because=(
            "the answer is a refusal over a corpus the manager owns, not an exit code a gate "
            "can read: the briefs live in the gitignored brief directory, so a gate here "
            "would measure one machine and call that coverage"
        ),
    ),
    NonGate(
        target="search",
        does=(
            "resolves a working search binary by *running* it (`rg` on `PATH`, the absolute "
            "`~/.pi/agent/bin/rg`, `git grep`, `grep -rn`), prints which one it used and "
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
        target="escapes",
        does=(
            "prints escapes per landed gate per week — the defects in `evidence/reds.jsonl` "
            "whose reporting gate already existed at the sha they entered, with the rows the "
            "ledgers and git cannot decide counted and printed beside the number"
        ),
        because=(
            "the answer is a reading over two ledgers and git, not a red on the tree: exit 2 "
            "says it measured nothing (an unreadable ledger, an empty window, or a window whose "
            "every row is undecidable), and `0 of 0` is not `0 escapes`. `harness/selftest.toml` "
            "registers `make escapes` as an `[[instrument]]` row, so `make selftest` runs and "
            "grades it - an invoker and a reader, still not a gate on the tree"
        ),
    ),
    NonGate(
        target="obligations",
        does=(
            "runs the frozen plain-English obligations in `harness/obligations.toml` whose "
            "`applies_to` matches the diff (or `--all`/no base), printing pass / VIOLATED / "
            "NOT MEASURED + cost per rule; `ARGS=--verify-witnesses` checks every witness "
            "exists, `ARGS='--freeze --version <N>'` is the owner action that bumps the version "
            "and recomputes the digest"
        ),
        because=(
            "a declared non-gate spike until a review decides whether it joins verify-static: "
            "its exit 0 accept / 1 reject naming the broken rule ids / 2 NOT MEASURED or refused "
            "is a verdict on the rule set, not yet a gate on the product tree; no CI workflow "
            "runs it and its checkers are the existing owned gates, never a second copy of a rule"
        ),
    ),
    NonGate(
        target="view",
        does=(
            "one read verb over the named views: brief by default (≤ 512 B), "
            'ARGS="<view> --full" today\'s long page byte for byte, '
            'ARGS="<view> --json" one JSON object per row; `census` and `walls` are the '
            "views built so far"
        ),
        because=(
            "the answer is the page, not the exit code: the census view carries `explain`'s code"
            " (3 when a gate cannot name its decision) and the walls view carries `tip-audit`'s"
            " (1 on a red or unchecked staleness), and an unknown view or an empty store exits 2"
            " - a refusal about the question, never a verdict of its own. Its falsifier is"
            " `scripts/tests/test_view.py`"
        ),
    ),
    NonGate(
        target="test-taxonomy",
        does=(
            "prints the taxonomy over `test_value`'s classes, the deletion queue at its own "
            "denominator and the controls; `ARGS=--check` is the ratchet over the committed "
            "queue (plus map drift) typed by hand, exit 1 on red, `ARGS=--queue` the only "
            "writer, `ARGS=--propose` ranks modules to map"
        ),
        because=(
            "the answer is the page, not the exit code: with no nodeid collection it printed "
            "`THE HEADLINE: unknown` and exited 0, because absence is a printed state and not a "
            "red. The ratchet that turns red on a grown committed queue is "
            "`scripts/tests/test_taxonomy.py` in the suite, not this target; report mode's exit "
            "2 is `queue_of`'s fresh measurement finding a class and its arithmetic disagreeing "
            "- the queue would not be the rule - and it never reads the committed file"
        ),
    ),
    NonGate(
        target="worktrees",
        does=(
            "prints the worktree table (branch, HEAD, merged into origin/land/final5, "
            "ahead/behind, last commit, dirty) and its prune decision; `ARGS=--dry-run` prints "
            "the plan, `ARGS=--apply` removes merged, clean, unprotected worktrees and their "
            "branches, `ARGS=--json` is the rows as JSONL"
        ),
        because=(
            "the answer is the plan it prints and the worktrees are this machine's ambient state, "
            "not a product invariant; its `--apply` arm removes directories and branches, which "
            "no gate may do, and its refusals are the named KEEP lines. The tests are "
            "`scripts/tests/test_worktree_prune.py`"
        ),
    ),
)
