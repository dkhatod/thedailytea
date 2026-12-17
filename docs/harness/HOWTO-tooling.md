# HOWTO-tooling — the commands, the reds, the reads

**TL;DR:** four answers a lane actually needs — `make search TERM=<pattern>` (resolves a binary by running it and
refuses rather than answering empty), `make brief-check BRIEF=<path>` (exit 2 means *nothing was checkable*, not a pass),
`make verify-changed BASE=<sha>` (only the tests your diff owns), and the **material map** at the bottom: machine-readable
printed issues live in `harness-local/cache/compose/`, and everything under `corpus/` is a *pool*, not an issue.

Moved verbatim from `HEAD.md` on 2026-12-14 (the 8.8 KB split). `HEAD.md` is still the
law; this is the detail it points at.

**A throwaway worktree is `git coworktree add --detach`.** `AGENTS.md` mandates the wrapper for every
worktree; a brief that says plain `git worktree add` costs 200 MB of copy and contradicts the house rule.
The wrapper takes the same options.

**`check_sizes --changed HEAD` measures the working tree - never quote it as proof of a branch.**
It compares the tree to itself: with nothing changed, no claim and no `--base` it refuses (exit 2);
with nothing changed and a claim or `--base` it prints `green (vacuous: nothing changed)`, which
certifies nothing; with changed files it checks the working tree. Every git spelling of HEAD (`@`,
`HEAD~0`, `@{0}`) is that same form and refuses the same way, while a named ref that happens to point
at HEAD is a named base and stays a vacuous green. The meaningful form is
`--changed <integration-ref>` (e.g. `origin/main`); an empty diff against a named base is a
vacuous green too, and the line says so. The same trap in other tools: any check whose base
defaults to `HEAD`.

## `make quick` - the four stages a lane may run before a commit

`make verify-fast` is ~700 s and `make test-visible` ~284 s, so a lane that wanted to know "did *I*
break something" ran neither. Changelog 34 is the receipt: every scoped gate green and **two cheap
tree-shape gates red on the commit**. `make quick` is the seconds answer - 9.7 / 10.6 / 11.5 s warm on this tree, best of 3 - and it prints its own four lines with seconds, so an overrun is visible rather
than felt.

| stage | promise | what it runs |
|---|---|---|
| `shape` | 20 s | eight whole-tree scans: raw-runner ban, the `STATE.md`/doc scan, headings vs base, page currency, the concept ledger, doc citations, census drift, `UNREGISTERED` instruments |
| `static` | 15 s | `make verify-static FILES=<changed>` - ruff, format and pyrefly on your files only |
| `sizes` | 8 s | `check_sizes --changed <base>` - the base `--base` gave (default `1084f1eaa`); a clean tree against it is a vacuous green, and the row prints that line |
| `affected` | 15 s | the tests the lake says your change can reach |

**`verify-static-changed` runs the doc-citation sweep in both arms (+2.5 s).**
`scripts/check_doc_citations.py` joined `SCOPED_STATIC` and the 0-python arm on 17 Dec, after a review
measured `verify-static-changed BASE=0ddc4e9c1` green over 51 files while the sweep exited 1 on a root
page's citation (`STATE.md:31` pointed at the `trial-report` row, now
`scripts/explain_provenance_rows.py:565`; the sweep said `range past the file`). It takes
no file list: its floor (`FLOOR_CITATIONS`) is a whole-tree count per population, so a subset run is
NOT_MEASURED, not faster. Measured on this tree, warm: 2.72 / 2.36 / 2.78 s alone; the python-changed
arm 9.48 s -> 11.95 s median (3 runs each: 9.69/9.48/9.27 without, 11.84/11.95/12.49 with) and the
0-python arm 8.8 s -> 11.2 s median (8.21/8.76/9.02 without, 10.69/11.21/12.33 with).

**`--discover` re-measures the candidate table.** A shape candidate is in the daily set only because
a measured run of it was under 5 s; the excluded two are printed on every run with the seconds that
excluded them (`instrument-set` cannot answer on a host without `rg`; `docs-gate` costs 5.23 s). A
recorded measurement is evidence about the sha it was taken at and about nothing else, which is what
`--discover` is for.

**`affected` is a content join, not a filename.** `test_coverage` says a run *executed* a file,
`run_blobs` (or, for a file that was clean at run time, `git_snapshots.sha` -> `git ls-tree`) says
which content it saw, and `test_results.file` says which test owns the node. A run is an edge when it
measured **the bytes this change starts from** or **the bytes the file now has** - the two ways a run
can vouch for a diff. Three absences, three words, none of them a zero:

    affected: unknown (<file> - no run executed it)      nothing measured this file
    affected: stale (<file> - N run(s) covered an older blob)   measured, but not this content
    affected: from the manifest (N), not from the lake (0 covered)   no edge anywhere: the fast
                                                                   gate's own list, labelled

**What it cannot see, and this is the whole point of the footer.** A logic bug no whole-tree scan
looks at; a cross-cutting change whose damage lands in a module the lake never covered; **anything
under `scripts/` or `harness/`** - `coverage_collect._SOURCE_PREFIXES` is `backend/app/` +
`frontend/src/`, so those files can never carry an edge and `unknown` is structural there, not a
testing gap you can close by waiting; the frontend type gate; and a red that was already on your base
(stage 1 names a red and never attributes it).

**Exit codes** are `0` green, `1` a stage red, `2` a stage that could not measure (the shape budget
ran out, or the lake and the manifest were both empty). **A dirty tree is reported, not fatal** - a
lane is dirty in the only state it ever asks this question, so `exit 2 on dirty` would make the fast
gate refuse exactly when it is needed; what dirt costs is the strength of the claim, and the page says
so. Check it with `make explain ARGS=quick`, and its own tests are
`uv run pytest scripts/tests/test_quick.py`.

**Price a run before you start it.** **will this run kill the machine?** `make cost CMD='pytest …' ARGS='--cap <MB>'` answers fits / “would be killed at N MB” / unknown, before you pay it. `make explain` prints this line first for
the same reason: a killed run is a lost run, and the peak memory of every file is already in the lake.

**A baseline capture is not a failure.** A command you *expect* to red must be run as
`cmd || echo "BASELINE_RED exit=$?"` so its exit code lands in the log as a datum. A background job that
reports "failed (exit 2)" for the red you are quoting costs a triage pass and looks like a lane failure.

**A red you meet is yours until you prove it is not.** Attribute it with a base worktree (one command),
and if it is pre-existing *and* cheap, fix it — a branch that leaves the base red is a branch the next
person pays for. Say which it was: introduced, pre-existing, or fixed.

**Every search excludes `.venv`, `node_modules`, `.git` and `.cache`.** One lane was killed by a
watchdog after a repo-wide command ran 45 minutes: a search that takes minutes is a harness defect,
not diligence. `git grep` first — tracked files only, and the fastest of them.

## `make brief-check BRIEF=<path>` - a premise row's command is a claim, so run it

A brief's `| premise | command |` table is prose until something runs it. `make brief-check`
reads that table and answers each row one of four ways, with the row number, the shape it proved,
the command and its exit code: `OK` (a printed number was compared), `RESOLVES` (a name resolves --
a success, and deliberately **not** the word a lane greps for a pass), `ABSENT`, `DRIFTED`; exit 1
on any refusal, exit 2 when nothing was verifiable (no table, or a table of prose: a green over an
empty set is the defect, not the pass). A row is verifiable when its command cell is one backticked span that is `make <target>`,
a `path`, a `path::symbol`, or a command whose output must print a backticked number from the
premise. The mark is the backtick pair plus the number; the owner of the detail and of its limits
(what it cannot express) is `scripts/brief_check.py`.

**Read the tool's last line, never `make`'s `$?`**: `make` reports 2 for any failed recipe, so
"refused" (1) and "nothing was verifiable" (2) are the same number at this surface, and the tool
prints `brief-check: exit <code> — <n> resolve on a name, <n> green on a printed number · <refused>,
<prose>` as its last line for exactly that reason. `RESOLVES` rows are counted apart and never in
the green slot: only a `count` row shows the command prints what the premise claims. Measured at
`870136f90`: 3 of 185 briefs exit 0 -- 3 on a name resolving only, **0 with a number compared**.

**A blind review's verdict is data.** The reviewer writes `harness-local/agent-workflow/reviews/<lane>.json` (shape and landing rule in `docs/harness/REVIEW.md`); `uv run python scripts/review_verdict.py --check <path>` exits 0 only for a landable verdict with `blockers: []`, 1 with the named refusal, 2 when absent, and prints the follow-up rows for `FOLLOWUPS.md`. The floor enforces it: `make land-check BASE=<sha> ARGS='--lane <lane>'` answers first with a `review` check and refuses a diff that touches code (not docs/config only) until that file passes `review_verdict.check` — exit 2 NOT MEASURED when the file is absent, 1 when the verdict is refused, and the six stages do not run on a refusal. Without `--lane` the floor is unchanged, and CI never passes it (the file is untracked and absent from a fresh checkout).

## `make scenarios` - is the instrument right, not only able to refuse

`make instruments` proves an instrument can refuse a malformed input; it says nothing about whether
the answer is right. `make scenarios` judges a **labelled, adversarial corpus** (49 cases, 6.4 s warm
at `c0ca5ef29`) and prints `instrument · cases · recall · precision · fallback-correct`, exiting 1
below a floor declared with its reason in `harness/scenarios/run.py`. It is fast enough (6 s warm)
to be a PR gate, and it is not one yet: the reversal is a Gate entry in `scripts/explain_gates.py`
(at its 935-line budget) plus one line in `verify-static`. Today `make selftest` runs it in the
nightly guards job; the number is printed, not pretended.
The owner of the detail is `harness/scenarios/README.md`; the three numbers it exists for are from
15 December: `impact` attributed 0 of 15 real commits, a spawn counter counted
`subprocess.CompletedProcess` as a spawn, and a doc sweep never opened the repository root's pages.

## Searching without hanging the machine — the invariant, not the tool

**The invariant, whatever your harness is:** never walk the machine's bulk to answer a code question, never depend on a
search that silently skips ignored paths, and never wait more than a few seconds on a query without telling someone. The
*how* is yours — a fuzzy search, an agentic search, `rg`, `git grep`, an LSP, or a language model over the tree are all
legitimate answers to the same problem. Be considerate of the next reader, not loyal to a command.

**Why the rule exists** (measured 14 Dec, so you can recognise the accident): a `grep -ril` across six lane worktrees hung
a lane for minutes — each worktree carries `harness-local/` (32 GB of evidence), `.venv` (806 MB) and `node_modules`
(478 MB). Meanwhile `harness-local/` is gitignored, so a *root-level* `rg` returned **nothing in 0.2 s** for a phrase that
lives in `docs/harness/HEAD.md`: a silent miss, which is worse than a slow hit. The repo now ships a `.ignore` that re-includes
`briefs/`, `recon/` and the workflow's own `*.md` while excluding `evidence/`, `scratch/`, `runs/`, `*.jsonl`,
`node_modules`, `.venv`, `.svelte-kit` and binaries; measured after: **0.42 s, law found, evidence untouched.**

# HOWTO-tooling — the commands, the reds, the reads

**TL;DR:** four answers a lane actually needs — `make search TERM=<pattern>` (resolves a binary by running it and
refuses rather than answering empty), `make brief-check BRIEF=<path>` (exit 2 means *nothing was checkable*, not a pass),
`make verify-changed BASE=<sha>` (only the tests your diff owns), and the **material map** at the bottom: machine-readable
printed issues live in `harness-local/cache/compose/`, and everything under `corpus/` is a *pool*, not an issue.

Moved verbatim from `HEAD.md` on 2026-12-14 (the 8.8 KB split). `HEAD.md` is still the
law; this is the detail it points at.

**A throwaway worktree is `git coworktree add --detach`.** `AGENTS.md` mandates the wrapper for every
worktree; a brief that says plain `git worktree add` costs 200 MB of copy and contradicts the house rule.
The wrapper takes the same options.

**`check_sizes --changed HEAD` is vacuously green - never quote it as proof.** It compares the tree to
itself, prints `green (vacuous: nothing changed)`, and certifies nothing. The meaningful form is
`--changed <integration-ref>` (e.g. `origin/main`). The same trap in other tools: any check whose base
defaults to `HEAD`.

## `make quick` - the four stages a lane may run before a commit

`make verify-fast` is ~700 s and `make test-visible` ~284 s, so a lane that wanted to know "did *I*
break something" ran neither. Changelog 34 is the receipt: every scoped gate green and **two cheap
tree-shape gates red on the commit**. `make quick` is the seconds answer - 9.7 / 10.6 / 11.5 s warm on this tree, best of 3 - and it prints its own four lines with seconds, so an overrun is visible rather
than felt.

| stage | promise | what it runs |
|---|---|---|
| `shape` | 20 s | eight whole-tree scans: raw-runner ban, the `STATE.md`/doc scan, headings vs base, page currency, the concept ledger, doc citations, census drift, `UNREGISTERED` instruments |
| `static` | 15 s | `make verify-static FILES=<changed>` - ruff, format and pyrefly on your files only |
| `sizes` | 8 s | `check_sizes --changed <your claim's sha>` |
| `affected` | 15 s | the tests the lake says your change can reach |

**`verify-static-changed` runs the doc-citation sweep in both arms (+2.5 s).**
`scripts/check_doc_citations.py` joined `SCOPED_STATIC` and the 0-python arm on 17 Dec, after a review
measured `verify-static-changed BASE=0ddc4e9c1` green over 51 files while the sweep exited 1 on a root
page's citation (`STATE.md:31` pointed at the `trial-report` row, now
`scripts/explain_provenance_rows.py:565`; the sweep said `range past the file`). It takes
no file list: its floor (`FLOOR_CITATIONS`) is a whole-tree count per population, so a subset run is
NOT_MEASURED, not faster. Measured on this tree, warm: 2.72 / 2.36 / 2.78 s alone; the python-changed
arm 9.48 s -> 11.95 s median (3 runs each: 9.69/9.48/9.27 without, 11.84/11.95/12.49 with) and the
0-python arm 8.8 s -> 11.2 s median (8.21/8.76/9.02 without, 10.69/11.21/12.33 with).

**`--discover` re-measures the candidate table.** A shape candidate is in the daily set only because
a measured run of it was under 5 s; the excluded two are printed on every run with the seconds that
excluded them (`instrument-set` cannot answer on a host without `rg`; `docs-gate` costs 5.23 s). A
recorded measurement is evidence about the sha it was taken at and about nothing else, which is what
`--discover` is for.

**`affected` is a content join, not a filename.** `test_coverage` says a run *executed* a file,
`run_blobs` (or, for a file that was clean at run time, `git_snapshots.sha` -> `git ls-tree`) says
which content it saw, and `test_results.file` says which test owns the node. A run is an edge when it
measured **the bytes this change starts from** or **the bytes the file now has** - the two ways a run
can vouch for a diff. Three absences, three words, none of them a zero:

    affected: unknown (<file> - no run executed it)      nothing measured this file
    affected: stale (<file> - N run(s) covered an older blob)   measured, but not this content
    affected: from the manifest (N), not from the lake (0 covered)   no edge anywhere: the fast
                                                                   gate's own list, labelled

**What it cannot see, and this is the whole point of the footer.** A logic bug no whole-tree scan
looks at; a cross-cutting change whose damage lands in a module the lake never covered; **anything
under `scripts/` or `harness/`** - `coverage_collect._SOURCE_PREFIXES` is `backend/app/` +
`frontend/src/`, so those files can never carry an edge and `unknown` is structural there, not a
testing gap you can close by waiting; the frontend type gate; and a red that was already on your base
(stage 1 names a red and never attributes it).

**Exit codes** are `0` green, `1` a stage red, `2` a stage that could not measure (the shape budget
ran out, or the lake and the manifest were both empty). **A dirty tree is reported, not fatal** - a
lane is dirty in the only state it ever asks this question, so `exit 2 on dirty` would make the fast
gate refuse exactly when it is needed; what dirt costs is the strength of the claim, and the page says
so. Check it with `make explain ARGS=quick`, and its own tests are
`uv run pytest scripts/tests/test_quick.py`.

**Price a run before you start it.** **will this run kill the machine?** `make cost CMD='pytest …' ARGS='--cap <MB>'` answers fits / “would be killed at N MB” / unknown, before you pay it. `make explain` prints this line first for
the same reason: a killed run is a lost run, and the peak memory of every file is already in the lake.

**A baseline capture is not a failure.** A command you *expect* to red must be run as
`cmd || echo "BASELINE_RED exit=$?"` so its exit code lands in the log as a datum. A background job that
reports "failed (exit 2)" for the red you are quoting costs a triage pass and looks like a lane failure.

**A red you meet is yours until you prove it is not.** Attribute it with a base worktree (one command),
and if it is pre-existing *and* cheap, fix it — a branch that leaves the base red is a branch the next
person pays for. Say which it was: introduced, pre-existing, or fixed.

**Every search excludes `.venv`, `node_modules`, `.git` and `.cache`.** One lane was killed by a
watchdog after a repo-wide command ran 45 minutes: a search that takes minutes is a harness defect,
not diligence. `git grep` first — tracked files only, and the fastest of them.

## `make brief-check BRIEF=<path>` - a premise row's command is a claim, so run it

A brief's `| premise | command |` table is prose until something runs it. `make brief-check`
reads that table and answers each row one of four ways, with the row number, the shape it proved,
the command and its exit code: `OK` (a printed number was compared), `RESOLVES` (a name resolves --
a success, and deliberately **not** the word a lane greps for a pass), `ABSENT`, `DRIFTED`; exit 1
on any refusal, exit 2 when nothing was verifiable (no table, or a table of prose: a green over an
empty set is the defect, not the pass). A row is verifiable when its command cell is one backticked span that is `make <target>`,
a `path`, a `path::symbol`, or a command whose output must print a backticked number from the
premise. The mark is the backtick pair plus the number; the owner of the detail and of its limits
(what it cannot express) is `scripts/brief_check.py`.

**Read the tool's last line, never `make`'s `$?`**: `make` reports 2 for any failed recipe, so
"refused" (1) and "nothing was verifiable" (2) are the same number at this surface, and the tool
prints `brief-check: exit <code> — <n> resolve on a name, <n> green on a printed number · <refused>,
<prose>` as its last line for exactly that reason. `RESOLVES` rows are counted apart and never in
the green slot: only a `count` row shows the command prints what the premise claims. Measured at
`870136f90`: 3 of 185 briefs exit 0 -- 3 on a name resolving only, **0 with a number compared**.

**A blind review's verdict is data.** The reviewer writes `harness-local/agent-workflow/reviews/<lane>.json` (shape and landing rule in `docs/harness/REVIEW.md`); `uv run python scripts/review_verdict.py --check <path>` exits 0 only for a landable verdict with `blockers: []`, 1 with the named refusal, 2 when absent, and prints the follow-up rows for `FOLLOWUPS.md`. The floor enforces it: `make land-check BASE=<sha> ARGS='--lane <lane>'` answers first with a `review` check and refuses a diff that touches code (not docs/config only) until that file passes `review_verdict.check` — exit 2 NOT MEASURED when the file is absent, 1 when the verdict is refused, and the six stages do not run on a refusal. Without `--lane` the floor is unchanged, and CI never passes it (the file is untracked and absent from a fresh checkout).

## `make scenarios` - is the instrument right, not only able to refuse

`make instruments` proves an instrument can refuse a malformed input; it says nothing about whether
the answer is right. `make scenarios` judges a **labelled, adversarial corpus** (47 cases, 2.1 s warm)
and prints `instrument · cases · recall · precision · fallback-correct`, exiting 1 below a floor
declared with its reason in `harness/scenarios/run.py`. It is fast enough (47 cases, 2.4 s) to be
a PR gate, and it is not one yet: the reversal is a Gate entry in `scripts/explain_gates.py` (at its
948-line budget) plus one line in `verify-static`. Today `make selftest` runs it in the nightly
guards job; the number is printed, not pretended.
The owner of the detail is `harness/scenarios/README.md`; the three numbers it exists for are from
15 December: `impact` attributed 0 of 15 real commits, a spawn counter counted
`subprocess.CompletedProcess` as a spawn, and a doc sweep never opened the repository root's pages.

## Searching without hanging the machine — the invariant, not the tool

**The invariant, whatever your harness is:** never walk the machine's bulk to answer a code question, never depend on a
search that silently skips ignored paths, and never wait more than a few seconds on a query without telling someone. The
*how* is yours — a fuzzy search, an agentic search, `rg`, `git grep`, an LSP, or a language model over the tree are all
legitimate answers to the same problem. Be considerate of the next reader, not loyal to a command.

**Why the rule exists** (measured 14 Dec, so you can recognise the accident): a `grep -ril` across six lane worktrees hung
a lane for minutes — each worktree carries `harness-local/` (32 GB of evidence), `.venv` (806 MB) and `node_modules`
(478 MB). Meanwhile `harness-local/` is gitignored, so a *root-level* `rg` returned **nothing in 0.2 s** for a phrase that
lives in `docs/harness/HEAD.md`: a silent miss, which is worse than a slow hit. The repo now ships a `.ignore` that re-includes
`briefs/`, `recon/` and the workflow's own `*.md` while excluding `evidence/`, `scratch/`, `runs/`, `*.jsonl`,
`node_modules`, `.venv`, `.svelte-kit` and binaries; measured after: **0.42 s, law found, evidence untouched.**

**Below the line: `make land-check BASE=<sha>` and `make land-suite`.** `land-check` sequences the existing verbs (owner tests by the diff, parity trio, `check_sizes --changed`, static delta, pins re-derived, `tip-audit --require-tip`) with one line per step and exit 2 NOT MEASURED when BASE is missing or not a sha; `land-suite` runs `scripts/tests` on a clean tree in parallel (`-n auto --dist loadfile -p no:randomly`, one `suite_argv` owner in `land_check.py` that nightly `scripts/known_reds.py` also uses) and writes `evidence/suite_green.json` `{digest, sha, passed, failed, skipped, seconds, workers, junit, when}` (digest over `git ls-files -s` minus the receipt, so committing only the receipt keeps the digest) that tip-audit's suite check reads. `LAND_SUITE_WORKERS` caps the width (`auto` default, `logical`, or a positive whole number; an invalid value refuses exit 2), and `-n auto` still obeys the root `conftest.py` capacity-profile clamp (2 on `laptop-shared`, none on `ci`). Measured at `0aab0be8e`: serial 844.9 s -> parallel 416 s (`pytest scripts/tests -q -n auto --dist loadfile -p no:randomly`, 2-worker laptop rung under load; land-suite's receipt `seconds` records each run), same 1843 passed / 4 skipped / 0 failed and pass set. The owner of both is `scripts/land_check.py`. The selected path (`make tests FILES=…`, the child of `verify-changed`) shares the same flags and clamp through `land_check.worker_flags`/`clamped_workers`: two or more files run in parallel at `-n 2` (laptop-shared), `-n 4` (laptop-solo) or `-n auto` (`ci`, which names no width), and a single file stays serial (`scripts/tests_cmd.py`'s `PARALLEL_FROM = 2`). **CI calls them** (`.github/workflows/verify.yml`): the backend job runs `make land-check BASE="$COMPARE_BASE"` on every pull request and push (`COMPARE_BASE` is the seam gate's expression — the PR base sha for `pull_request`, the push's `before` sha for pushes), and the `land-suite` job runs `make land-suite` on pushes to `land/**` only (the merge candidate) and uploads the receipt. The static commands the workflow used to spell out (ruff, pyrefly, `check_sizes`, `tip_audit --require-tip`) are gone from it: the floor is their one owner, and `uv run lint-imports` stays a CI-only step because the floor does not run it. Local cost of `land-check` on this lane at the rebased tip (base c0ca5ef29, `LANE=ci-calls-floor-pass2`): 296 s over a 40-test-file selection (249 s owner tests; static delta 7.3 s, parity trio 9.7 s, tip-audit 6.3 s); `verify-changed` alone was 11.9 s on a doc-only diff. CI adds setup-uv + `uv sync`, and the `static delta` stage syncs the base tree's venv on a cold cache — not measured here.

**What to do in practice, in order of preference:** (1) a named path — anything you name is searched, ignore rules or not;
(2) fuzzy/semantic search if your harness has one, because for "where is this idea handled" it beats exact matching and
costs one call; (3) `rg` with the repo's `.ignore`, adding `--max-filesize 2M -j 8` for exploratory queries; (4) `git grep`
when you only want tracked content. **If a search runs long, kill it and record it** in your work log §5 — a slow query is
a fact about the tree, and "the tool I wanted did not exist" is exactly the input the next brief needs.

## Where the material is — five lines, because three blind lanes each paid to rediscover them

Machine-readable **printed issues** are *not* in `corpus/`. They are the compose cache:
`harness-local/cache/compose/<hash>/<day>-a4.json` and `-phone.json` (~12 GB, ~600 issues; each holds the solved page the
renderer drew, and it is the only machine-readable edition on this machine). `harness-local/review/edition-*` holds **PNGs
only** — a screenshot, not data.

| directory | what it holds |
|---|---|
`harness-local/corpus/nightly/` | **candidate pools**, five consecutive mornings for one reader — items offered, *not* printed |
`harness-local/corpus/measured/`, `real/` | the same days after fetch/repair — still pools, with typed shapes filled |
`harness-local/corpus/grab/` | raw plugin output, per-plugin shaped |
`harness-local/cache/compose/` | **printed issues** (the only machine-readable editions) |

`harness-local/corpus/INVENTORY.md` counts items per file, so it answers *"how big is this pool"* and **not** *"which
directory is a pool"* — it is hand-maintained and untracked (gitignored with all of `harness-local/`), so it is a map of
*this* machine. Measured 16 Dec: three blind lanes spent 10–20 minutes each finding the table above.

## `uv run python scripts/rederive.py` - the generated pins, one command in one order

Ten pins move when a script or a scope moves, and each already had its own writer: the projection census
(`evidence/projection/census.json`), the generated docs and size pins (`scripts/rederive_docs.py` owns the
ADR index `docs/adr/README.md`, the concepts ledger `docs/concepts.md`, `scripts/projection_quotes.py`
re-quoting `docs/projection-layer-design.md` plus `scripts/view.py`'s census baselines, and
`scripts/size_pins.py` lowering stale rows of `scripts/size_budgets.json` and re-pinning both `>= 50` name
hashes in `scripts/tests/test_check_sizes_write_tree.py`), the script-population `EXPECTED` in
`scripts/tests/test_script_cli_imports.py`, the reachable pin (`scripts/reachable_pins.json`), the report
page (`harness/report/report.{md,html}`) and the four wall stamps (`scripts/tip_stamps.json`).
`rederive.py` runs those writers in the order that keeps them true: size pins first (it refuses a raise
before anything else rewrites a file; `size_budgets.json` does not feed the census), ADR index and concepts
ledger (the census counts those docs as consumers), census, `EXPECTED`, reachable counts, projection quotes
from the fresh census, report page, stamps. It refuses rather than blanks: a writer that exits non-zero
fails the run (2), an unclassified census orphan or a reachable row with no hand `why`/`expires` is named
(1), never invented. On a dirty tree it derives the worktree pins and skips the two commit-pinned artefacts
(report page, stamps) with a line saying why: commit, then run it again. The table of what each pin
derives, what it cannot, and the order is the docstring of `scripts/rederive.py`.

`land_train.DERIVED` adds the four generated-doc paths and the budget cluster (`rederive.DOC_PINS`:
`scripts/size_budgets.json` + `scripts/tests/test_check_sizes_write_tree.py`): a train conflict whose every
path is derived resolves to `--ours`, commits, and `scripts/rederive.py` rewrites it; a conflict on any
hand-written doc, `harness/harness.toml`, `evidence/projection/census*.py` or code still stops the train
naming the lane and the path. `scripts/size_pins.py` never raises a budget: the merged table is `--ours`,
the filtered `check_sizes.py --write <paths>` lowers a stale row to the merged actual when lower (never the
whole-tree form, which would drop the 247 recorded sub-50 rows), and a merged actual above the recorded
budget refuses (exit 2 naming the file) so the train stops for a single lander or pass-2 lane. The edge:
because `test_check_sizes_write_tree.py` is derived, `--ours` discards hand edits a lane made inside it
(new test functions, comments) and only its two pin hashes are re-derived.
 **CI calls them** (`.github/workflows/verify.yml`): the backend job runs `make land-check BASE="$COMPARE_BASE"` on every pull request and push (`COMPARE_BASE` is the seam gate's expression — the PR base sha for `pull_request`, the push's `before` sha for pushes), and the `land-suite` job runs `make land-suite` on pushes to `land/**` only (the merge candidate) and uploads the receipt. The static commands the workflow used to spell out (ruff, pyrefly, `check_sizes`, `tip_audit --require-tip`) are gone from it: the floor is their one owner, and `uv run lint-imports` stays a CI-only step because the floor does not run it. Local cost of `land-check` on this lane at the rebased tip (base c0ca5ef29, `LANE=ci-calls-floor-pass2`): 296 s over a 40-test-file selection (249 s owner tests; static delta 7.3 s, parity trio 9.7 s, tip-audit 6.3 s); `verify-changed` alone was 11.9 s on a doc-only diff. CI adds setup-uv + `uv sync`, and the `static delta` stage syncs the base tree's venv on a cold cache — not measured here.

**A queue of reviewed-clean branches lands as one train: `make land-train LANES="lane/a lane/b"` (or `BRANCHES=`).** `scripts/land_train.py` merges the ordered list into a fresh `origin/land/final5` (fetched first) in its own detached worktree, opened through `scripts/worktree_provision.py` (`git coworktree add` when the wrapper is installed, else `git worktree add --detach` plus a copy of `.worktreeinclude`'s entries so `.env`, `frontend/node_modules/` and `harness-local/` travel; a tree still missing an entry refuses with exit 2 before any merge), so one `land-suite` at the train tip covers k landing commits instead of k suites. Before any merge it checks every lane's `harness-local/agent-workflow/reviews/<lane>.json` with `review_verdict.check`; a missing verdict (exit 2 NOT MEASURED) or a non-empty `blockers` list (exit 1, naming the lane and the count) refuses the whole train, and a branch already an ancestor of the floor is skipped and named. Each merge is `--no-ff`; a conflict whose every path is a derived output (`rederive.py`'s pins, `rederive.DOC_PINS`' generated docs and budget cluster, the report page, `tip_stamps.json`, the suite receipt) or the lander's own state page (`STATE.md`, which every lane writes at its tip - so the train keeps it and writes its own at the tip) resolves to `--ours` and re-derives (the budget cluster lowers a stale row and re-pins both hashes, and refuses exit 2 naming the file when the merged actual exceeds the recorded budget - the train stops for a single lander or pass-2 lane), while any other path - `harness/harness.toml`, `evidence/projection/census*.py`, code - stops the train naming the lane and the files at the last good merge; a pass-2 lane resolves that. After each merge the diff-scoped half of `land-check` runs at the train tree (`verify_changed --base <floor>` + `check_sizes --changed <floor>`) so a branch is named at its own merge. At the tip: `rederive.py` -> `land_check.run_suite` once -> the receipt committed alone (a stray file beside it refuses) -> `land-check BASE=<floor>` -> `tip-audit --require-tip` -> the remote must still be at the floor sha (moved: stop, never force) -> fast-forward push to `land/final5` -> `git ls-remote` equals the pushed sha -> tip-audit and `scripts/tests/test_land_train.py` again at the pushed sha. `ARGS=--dry-run` prints each lane's verdict, skip state and predicted conflicts and changes nothing (no fetch, no worktree, no merge; `git merge-tree` writes objects only). A train of 1 is the single lander; a train of 0 refuses.

**The train's bisect caveat.** Only the train **tip** carries a green suite receipt: the intermediate merge commits have no receipt matching their tree, and `tip-audit`/the suite check read `HEAD` only. Bisecting onto an intermediate merge lands on a tree you can test (`make land-suite` at that merge writes its own receipt), but `make tip-audit` there is red on `suite green at this tree` until the suite has run at that tree — the receipt is a statement about one tree, never inherited by its parents.

**What to do in practice, in order of preference:** (1) a named path — anything you name is searched, ignore rules or not;
(2) fuzzy/semantic search if your harness has one, because for "where is this idea handled" it beats exact matching and
costs one call; (3) `rg` with the repo's `.ignore`, adding `--max-filesize 2M -j 8` for exploratory queries; (4) `git grep`
when you only want tracked content. **If a search runs long, kill it and record it** in your work log §5 — a slow query is
a fact about the tree, and "the tool I wanted did not exist" is exactly the input the next brief needs.

## Where the material is — five lines, because three blind lanes each paid to rediscover them

Machine-readable **printed issues** are *not* in `corpus/`. They are the compose cache:
`harness-local/cache/compose/<hash>/<day>-a4.json` and `-phone.json` (~12 GB, ~600 issues; each holds the solved page the
renderer drew, and it is the only machine-readable edition on this machine). `harness-local/review/edition-*` holds **PNGs
only** — a screenshot, not data.

| directory | what it holds |
|---|---|
`harness-local/corpus/nightly/` | **candidate pools**, five consecutive mornings for one reader — items offered, *not* printed |
`harness-local/corpus/measured/`, `real/` | the same days after fetch/repair — still pools, with typed shapes filled |
`harness-local/corpus/grab/` | raw plugin output, per-plugin shaped |
`harness-local/cache/compose/` | **printed issues** (the only machine-readable editions) |

`harness-local/corpus/INVENTORY.md` counts items per file, so it answers *"how big is this pool"* and **not** *"which
directory is a pool"* — it is hand-maintained and untracked (gitignored with all of `harness-local/`), so it is a map of
*this* machine. Measured 16 Dec: three blind lanes spent 10–20 minutes each finding the table above.

## `uv run python scripts/rederive.py` - the generated pins, one command in one order

Ten pins move when a script or a scope moves, and each already had its own writer: the projection census
(`evidence/projection/census.json`), the generated docs and size pins (`scripts/rederive_docs.py` owns the
ADR index `docs/adr/README.md`, the concepts ledger `docs/concepts.md`, `scripts/projection_quotes.py`
re-quoting `docs/projection-layer-design.md` plus `scripts/view.py`'s census baselines, and
`scripts/size_pins.py` lowering stale rows of `scripts/size_budgets.json` and re-pinning both `>= 50` name
hashes in `scripts/tests/test_check_sizes_write_tree.py`), the script-population `EXPECTED` in
`scripts/tests/test_script_cli_imports.py`, the reachable pin (`scripts/reachable_pins.json`), the report
page (`harness/report/report.{md,html}`) and the four wall stamps (`scripts/tip_stamps.json`).
`rederive.py` runs those writers in the order that keeps them true: size pins first (it refuses a raise
before anything else rewrites a file; `size_budgets.json` does not feed the census), ADR index and concepts
ledger (the census counts those docs as consumers), census, `EXPECTED`, reachable counts, projection quotes
from the fresh census, report page, stamps. It refuses rather than blanks: a writer that exits non-zero
fails the run (2), an unclassified census orphan or a reachable row with no hand `why`/`expires` is named
(1), never invented. On a dirty tree it derives the worktree pins and skips the two commit-pinned artefacts
(report page, stamps) with a line saying why: commit, then run it again. The table of what each pin
derives, what it cannot, and the order is the docstring of `scripts/rederive.py`.

`land_train.DERIVED` adds the four generated-doc paths and the budget cluster (`rederive.DOC_PINS`:
`scripts/size_budgets.json` + `scripts/tests/test_check_sizes_write_tree.py`): a train conflict whose every
path is derived resolves to `--ours`, commits, and `scripts/rederive.py` rewrites it; a conflict on any
hand-written doc, `harness/harness.toml`, `evidence/projection/census*.py` or code still stops the train
naming the lane and the path. `scripts/size_pins.py` never raises a budget: the merged table is `--ours`,
the filtered `check_sizes.py --write <paths>` lowers a stale row to the merged actual when lower (never the
whole-tree form, which would drop the 247 recorded sub-50 rows), and a merged actual above the recorded
budget refuses (exit 2 naming the file) so the train stops for a single lander or pass-2 lane. The edge:
because `test_check_sizes_write_tree.py` is derived, `--ours` discards hand edits a lane made inside it
(new test functions, comments) and only its two pin hashes are re-derived.
