# P4 — the projection layer: one read verb over the stores, named views as data

**TL;DR:** proposed, not built — one read verb over the stores as 13 named views; measured census in evidence/projection/; changes no contract today.

**Status: Proposed — not built.** This is a design lane (P4 of `recon/GAMEPLAN.md`, untracked under
`harness-local/agent-workflow/` in this checkout); a build lane follows only if the owner approves.
It lives at `docs/` rather than `recon/` because `recon/` is gitignored under `harness-local/` in
this checkout and a proposal that cannot be committed cannot be reviewed. The enumeration data and
the one-command re-derivation are in `evidence/projection/` (`census.py`, `census.json`). Nothing
in this document changes a contract today.

Measured at `cc73f6f5d` (lane `lane/projection-design` off `land/final5`; the census, the live
`explain` bytes, the recorded page baselines and the wall inputs were re-read from a clean
`cc73f6f5d` worktree).

## 1. The honest population, the criterion, and what the falsifier says

**The earlier draft's 61 % was a hand-narrowed population with hand labels.** It counted 36
page-orphans (29 by a renderer-name rule plus 7 declared by hand) and labelled 22 of them views —
but 11 of those 22 views had an empty `ir` column, and the labels were not tied to a rule. Two
corrections are applied here: the population is now **exhaustive over Makefile-named printers**,
and view vs one-off is decided by a **written criterion**.

**Population rule** (`evidence/projection/census.py`). A tracked, non-test module under `scripts/`,
`harness/` or `evidence/` is in the universe when it is either of:

- `renderer` — it defines a page renderer by name: a top-level `render`, `render_*` or `page`, or a
  `Page.render_md` / `render_html` method;
- `printer` — a Makefile recipe names it (path or `-m`) and it has no renderer. It is a make entry
  point that prints its report another way (`print`, `report_lines`, `evaluate`, `block`, …).
  **There is no `print(` call-site threshold**: the count is recorded in `census.json` (`prints`) as
  measured data, never a gate. `scripts/judge.py` and `scripts/page_end.py` — report pages with 4
  call sites each — are in the universe, not skipped. Nothing needs a declared `residual` leg any
  more: `scripts/lanes.py` and `scripts/reachable.py` (which print through `lanes_leases` /
  `report_lines`) are called by `make lanes` and `make reachable`, so the printer leg reaches both.

**One path is carved out, and this is why.** `harness/bin/tdt_test_visibility/` (70 modules) is the
vendored test-visibility tooling package — its own SQLite lake, runner binding and report specs —
not a set of pages: no Makefile recipe names it (the recipes reach it through `harness/bin/observe`:
`test-visible`, `visibility-report`, `visibility-ingest`, `mttc`), and its 6 renderer-named modules
(`render_markdown.py`, `summary.py`, `vtsummary.py`, `mttc.py`, `progress.py`, `resume.py`) are that
tool's own terminal/markdown formatters, not pages a reader opens over this repo's stores.

The four page tools are declared data (`PAGE_TOOLS`): explain, selftest, tip-audit, scorecard and
the 12 `.py` modules each declares it owns (the `-m` entry point included). A declared-owned module
is a tool module only when a leg finds it: **8 tool modules are what the legs found**, and the 4 it
does not reach are named in `census.json` (`owned_not_in_universe`: `harness/scorecard/capture.py`,
`facts.py`, `worktree.py`, `scripts/tip_inputs.py`) rather than silently assumed. Every other
universe module is a page-orphan; each carries an adjudicated class and reason in
`evidence/projection/census_classes.py::CLASSES` / `census.json`.

**The criterion** (in `evidence/projection/census.py::CRITERION`):

- **view** — the whole population of one stored IR/index, printed with **no required argument**
  (bare `make <x>`); every reader gets the same rows from the same store.
- **one-off** — either (a) an **argument-parameterised query over the same lake/index** (`TERM=`,
  `BASE=`, `FILE=`, `DAY=`, a commit sha, a brief path, a `--since`/`--until` window), or (b) a
  report of **one run/selection's measurement** (one stage list, one delta, one replay, one
  mutation run).
- **different** — not a reader's report of a data population: a gate's diagnostic (exit code is the
  verdict), a mutation or asset build, a doc generator, a driver/mechanism whose page lives in
  another module, or a CLI echo (a path).

**The universe today: 106 modules** = 8 tool modules (4 page tools) + **98 page-orphans** (36
renderer-name + 62 printer):

| Class | Orphans | Share |
|---|---:|---:|
| **view** | **24** | **24.5 %** |
| one-off | 28 | 28.6 % |
| different | 46 | 46.9 % |
| **page-orphans** | **98** | 100 % |
| tool modules (4 tools) | 8 | — |

**The falsifier is decided against the layer's original shape.** "If most of the page-orphans are
not views at all, the layer is wrong": over the exhaustive population **most are not views** —
24 of 98 = 24.5 %; and among the 50 that are reader reports at all, views are 24/52 = 46.2 %
(still not a majority). **The layer as "collapse the page-orphans into named views" is therefore
wrong.** What survives is narrower and measured: **the 23 views (13 named views over the stores)
are worth one read verb; the 65 other orphans are not views and must not be forced into it.** Of
the 65: 38 are not reader reports at all (gate diagnostics whose exit code is the verdict, drivers
whose page is another module, actions that write, doc/asset generators), and 27 are argument
queries or one run's report.

**Label sensitivity, stated plainly.** On the earlier 36-module set the view share was
22/36 = 61.1 %; **4 label flips of 36 move it to 18/36 = 50.0 %** — the falsifier fails on the
narrow set too. On the 88-orphan population each flip is 1.1 points and **0 flips** are needed to
be below half. The labels are judgements, not measurements; the criterion is the defence, and the
IR column now shows what each view reads (one pattern per store in `evidence/projection/census.py::IR`;
`views_without_ir: 0`). Two specific corrections from applying the criterion to the old 22:
`scripts/measure.py` and `scripts/owns.py` require an argument (`make measure TERM=`,
`make owns TERM=`) and are **one-offs**, not views; and 5 views (`reds`, `reviews`, `claims`, `lanes`, `reachable`) are found by the printer leg, not by the renderer-name rule —
which is why the name rule alone undercounted the page population.

## 2. The four page tools — four different kinds of "a page"

| Tool | Entry (owned modules) | What it prints | What it reads | Shape today | Measured bytes |
|---|---|---|---|---|---|
| **explain** | `scripts/explain.py` + `explain_brief.py` | catalogue: 52 gates, 118 targets, 39 with an entry, 2 aliases, **77 declared non-gate**, 0 unclassified | `scripts/explain_*.py` tables (not a store; the tables *are* the data) | default brief, `--map` = old page, `--from-log`, `--list`; no `--json` | 378 B default / 21 836 B map / 1 337 B one gate (`sabotage`) (measured) |
| **selftest** | `harness/core/selftest.py` + `selftest_page.py` | every instrument registered in `harness/selftest.toml`: answer, refuse, invoker, registration | `harness/selftest.toml`, registry of files on tree | default brief, `--full` = old page, `--only`, `--allow-dirty`; no `--json` | brief 630–858 B / `--full` 4 702–5 067 B (observed range across clean worktrees at `cc73f6f5d`, exit 1, 5 reds: brief 743–858 B here and 636 B in a second clean worktree, `--full` 4 951–5 067 B here and 4 842 B there; red rows and timings move it, and the low bound 630/4 702 is the green-trial-report reading; `e201aa01f` recorded 5 108 B) |
| **tip-audit** | `scripts/tip_audit.py` (+ `tip_inputs.py`, `tip_stamps.py`) | one line per validation wall (`wall · number · sha · state`), 98 checks | `scripts/tip_stamps.json`, `harness/parameter_proofs.toml`, import closure of each wall's command | one page, `--require-tip`, `--record`; no brief/full/json | 413 B (measured) |
| **scorecard** | `harness/scorecard/__init__.py` (+ `facts.py`, `capture.py`; reuses `scripts/report_facts.py`) | what the harness costs and whether anyone uses it, from the receipts lake | `<runs>/receipts.jsonl`, `harness-local/.../worklogs`, committed sources | markdown + HTML + `--json`, `--check`, `--md` | `--json` 8 600–8 710 B, exit 2 (observed range across clean worktrees at `cc73f6f5d`: 8 704 B here, 8 673 B in a second; `harness-local/` worklogs move it, and the range assumes a coworktree-style clean worktree that carries `harness-local/` — a bare `git worktree add` without it gives 7 904 B, below the floor) |

The shape "brief by default, `--full` for the long page, `--json` for rows" exists in **two**
places already — `scripts/explain_brief.py` (brief default, `--map` long) and
`harness/core/selftest_page.py` (brief default, `--full` long) — and `--json` exists in **29**
scripts/harness modules (`git grep -l 'add_argument("--json"'`). A `--brief` flag exists in **1**
module (`scripts/review_verdict.py`'s read-only lake evidence brief, not a page tool); for pages
brief is the default. The layer reuses that shape; it does not invent a third.

## 3. The 98 page-orphans — enumerated, classified, with IR

Full data (found-by leg, targets, importers, lines): `evidence/projection/census.json`. Every
view's IR is non-empty; a `—` in IR is `different` or `one-off` whose store is not one of the
named patterns.

### named views (24)

| Module | Lines | Found by | Targets | IR read | Why |
|---|---:|---|---|---|---|
| `harness/bin/claims.py` | 626 | printer | claims, denominator, view | claims | claims.jsonl -> the claims page |
| `harness/core/capacity_report.py` | 546 | renderer | capacity-report | receipts | receipts lake -> per-command-class p50/p95 |
| `harness/session/report.py` | 398 | renderer | land-train, report, session-report | receipts | session lake -> aggregate |
| `scripts/adoption.py` | 588 | renderer | adoption | receipts | receipts lake -> per-session adoption rate |
| `scripts/concepts.py` | 640 | renderer | concepts, upkeep | concepts | scripts/concepts.json ledger -> one row per concept |
| `scripts/config_explain.py` | 216 | renderer | config | settings_model | backend/app/config.py Settings -> one row per key |
| `scripts/denominator.py` | 619 | renderer | denominator | claims, receipts, report_sources, reviews, visibility_lake | instrument registry -> rate/population census |
| `scripts/escape_rate.py` | 148 | renderer | escape-rate | visibility_lake | selection_runs + land-suite truth runs -> the landing's escape rate |
| `scripts/escapes.py` | 700 | renderer | escapes, view | explain_tables, reds, reviews | reds + reviews ledgers and git -> the escapes-per-landed-gate reading |
| `scripts/facts.py` | 367 | renderer | fact, facts | facts, report_sources | evidence/facts.jsonl -> one row per fact |
| `scripts/lanes.py` | 147 | printer | lanes | lanes_ledger | the shared lane ledger (tea-lanes) -> lanes page (0 print calls) |
| `scripts/life.py` | 444 | renderer | life | events | claims + receipts + events.jsonl -> lifecycle numbers |
| `scripts/parameter_proofs.py` | 486 | renderer | parameter-proofs, tip-audit | parameter_proofs, registry | proofs registry + selftest -> per-number proof |
| `scripts/reachable.py` | 329 | printer | reachable, tip-audit, verify-static | pins | module graph + reachable_pins.json -> reachability table (rows via report_lines) |
| `scripts/reds.py` | 700 | printer | escapes, reds | reds, reviews | evidence/reds.jsonl -> the failures page |
| `scripts/report.py` | 507 | renderer | report | report_sources | seven facts from harness/report/sources -> the report page |
| `scripts/reviews.py` | 615 | printer | crit, escapes, reviews | reds, reviews | evidence/reviews.jsonl -> the reviews page |
| `scripts/test_health.py` | 342 | renderer | test-health, test-taxonomy | collected | taxonomy queue + collected.json -> test health |
| `scripts/test_taxonomy_report.py` | 568 | renderer | test-taxonomy | collected, taxonomy | taxonomy queue -> the deletion-queue page |
| `scripts/trial_report.py` | 699 | renderer | trial-report | receipts, registry, taxonomy | receipts lake -> per-session trial rows |
| `scripts/upkeep.py` | 580 | renderer | upkeep | budgets | git log + import graph + budgets -> maintainability ranking |
| `scripts/verdict_answer.py` | 502 | renderer | verdict | escalation, explain_tables | verdict rows -> the verdict page (split page module) |
| `scripts/view.py` | 436 | renderer | view | claims, explain_tables, parameter_proofs, reds, registry, reviews, tip_stamps | the one read verb: views as data (explain/Makefile -> census, claims.jsonl -> claims, tip_stamps/parameter_proofs/selftest -> walls, reds/reviews -> failures) |
| `scripts/worktree_prune.py` | 690 | renderer | land-train, worktrees | lanes_ledger, worktrees | git worktree list + refs -> one row per worktree and its prune decision |

### one-offs (28)

| Module | Lines | Found by | Targets | IR read | Why |
|---|---:|---|---|---|---|
| `harness/scenarios/run.py` | 328 | renderer | scenarios | — | one scenarios wall run's case table |
| `scripts/arm_trace.py` | 540 | renderer | — | receipts | argument (--lanes): scores the blind arm from git traces (branches, commits, records) |
| `scripts/brief_check.py` | 390 | printer | brief-check | facts | argument (BRIEF=): one brief's premise rows |
| `scripts/check_examples.py` | 678 | renderer | — | explain_tables, receipts, visibility_lake | gate: every documented command runs once; row list |
| `scripts/check_sizes_delta.py` | 198 | printer | check-sizes-delta | — | argument (BASE=, changed files) over check_sizes |
| `scripts/context_map.py` | 538 | printer | where | collected, concepts | argument (REL=): context form for one repository path |
| `scripts/cost.py` | 659 | renderer | cost | explain_tables, visibility_lake | argument query: prices one pytest command from the lake |
| `scripts/cover.py` | 205 | printer | cover | — | argument (DAY, FRAME): one front's bands and rung |
| `scripts/defect_replay.py` | 690 | printer | defect-replay | — | one replay run over git history's fix: commits |
| `scripts/flake_hunt.py` | 592 | printer | flake-test | — | one repeat-run measurement of a test-file selection |
| `scripts/impact.py` | 697 | printer | impact, impact-base, verify-changed | — | argument (FILE/branch): reverse import closure query |
| `scripts/judge.py` | 145 | printer | judge | — | argument (PLAN=): the critic's numbers for one stored plan |
| `scripts/land_gate.py` | 192 | printer | land-gate | escalation, events | one static-gate run at a merge sha, recorded to the lake |
| `scripts/measure.py` | 654 | renderer | measure, owns | index_doc | argument (TERM=) over the measure index (INDEX_DOC) |
| `scripts/mem_profile.py` | 455 | renderer | cost | — | argument query: prices one selection's memory |
| `scripts/mutation_probe.py` | 548 | printer | mutation-score | — | one mutation run's detection report |
| `scripts/ops_page.py` | 274 | renderer | ops | — | the five sections of one `make ops` run (page half) |
| `scripts/owns.py` | 389 | renderer | owns | styles | argument (TERM=) over the ownership index |
| `scripts/page_end.py` | 373 | printer | page-end | — | argument (PLAN=): the page-end funnel for one stored plan |
| `scripts/piped.py` | 699 | renderer | — | receipts | argument (--since/--until/--path) query over the receipts lake -> the piped fraction; no make target |
| `scripts/quick_page.py` | 92 | renderer | quick | — | one row per stage of one `make quick` run (page half) |
| `scripts/reap.py` | 449 | printer | reap | lanes_ledger | live query of the process table; kills only on request |
| `scripts/sabotage.py` | 681 | printer | sabotage, tip-audit, verify-changed, walls-refresh | parameter_proofs, registry | one mutation wall run's guard table |
| `scripts/static_changed.py` | 146 | printer | verify-static-changed | — | argument (base) -> the changed-file query |
| `scripts/static_delta_page.py` | 75 | renderer | verify-static-delta | — | one static-delta run's per-check rows |
| `scripts/value_report.py` | 320 | renderer | test-value | taxonomy | one test-value run's rows (page half) |
| `scripts/verify_commit.py` | 564 | renderer | verify-commit | escalation | argument (commit): one line per proof for one commit |
| `scripts/verify_tally.py` | 572 | printer | verdict, verify-commit, verify-tally | — | one fast-suite run: one line per test file |

### different things (46)

| Module | Lines | Found by | Targets | IR read | Why |
|---|---:|---|---|---|---|
| `evidence/tier/counts.py` | 85 | printer | tier-census | registry | gate: re-derives the tier counts and refuses a mismatch |
| `harness/bin/harness.py` | 51 | printer | friction, verify-docs | — | CLI router for the harness recipes (check, friction, replay); prints only errors |
| `harness/core/capacity.py` | 608 | printer | bench, capacity-report | receipts | capacity mechanism; the page is capacity_report.py |
| `harness/devx/lane_finish.py` | 345 | printer | lane-finish | — | gate: lane finish order (worklog blocks, derived pins/map last, scoped checks) |
| `harness/devx/worklog_lint.py` | 638 | printer | lane-finish, log-lint | — | gate: worklog §10 block rules |
| `scripts/adr_index.py` | 243 | printer | verify-docs | — | gate: ADR index proof; exit is verdict |
| `scripts/check_comments.py` | 691 | printer | check-comments, verify-static, verify-static-changed | — | gate: unmarked comments; exit is verdict |
| `scripts/check_doc_citations.py` | 409 | printer | verify-docs, verify-static-changed | explain_tables | gate: dead citations; exit is verdict |
| `scripts/check_doc_freshness.py` | 457 | printer | verify-static-changed, where | concepts | gate: stale-doc list; exit is the verdict |
| `scripts/check_doc_headings.py` | 415 | printer | verify-static-changed | — | gate: doc lost heading; exit is verdict |
| `scripts/check_perf.py` | 389 | printer | check-perf, verify-static | — | gate: perf pin vs snapshot; exit is the verdict |
| `scripts/check_search_truth.py` | 300 | printer | search, search-selftest | — | gate: search truth halves; exit is verdict |
| `scripts/check_sizes.py` | 431 | printer | check-sizes, check-sizes-changed, check-sizes-delta, upkeep, verdict, verify-static, verify-static-changed | budgets, escalation | gate: over-budget rows; exit is the verdict |
| `scripts/edition_reel/loop.py` | 1073 | renderer | reel-loop | styles | renders the edition reel (browser pages) |
| `scripts/edition_reel/reel.py` | 503 | printer | reel, reel-loop | — | builds, serves and warms the edition reel |
| `scripts/evidence.py` | 298 | printer | evidence, lane-finish, lane-start | receipts | resolves and prints an evidence path (CLI echo) |
| `scripts/export_faces.py` | 145 | printer | faces-check | styles | writes @font-face blocks and face vars |
| `scripts/gen_schema_doc.py` | 399 | renderer | schema-doc | — | regenerates the DDL block of docs/schema.md |
| `scripts/harness_docs.py` | 316 | printer | harness-docs, law-check, verify-docs | — | gate: docs/harness/ has no second home; exit is the verdict |
| `scripts/instance_curated_fonts.py` | 260 | printer | faces-check | styles | builds font assets and the width table |
| `scripts/instruments.py` | 199 | printer | instruments | receipts | gate: every declared instrument must refuse a malformed input |
| `scripts/land_check.py` | 694 | printer | land-check, land-corpus, land-suite, land-train, tests, tip-audit | escalation, receipts, tip_stamps | gate runner: land-check sequences the existing verbs |
| `scripts/land_train.py` | 675 | printer | land-train | budgets, concepts, escalation, tip_stamps | batch lander: land-train merges k reviewed-clean branches with one land-suite at the tip |
| `scripts/law_check.py` | 680 | printer | law-check | — | gate: law-rule statuses; exit is the verdict |
| `scripts/obligations_check.py` | 496 | printer | obligations | — | gate runner: frozen obligations; pass/VIOLATED/NOT MEASURED, exit is the verdict |
| `scripts/ops.py` | 623 | printer | ops | reds | driver of the morning page; the page is ops_page.py |
| `scripts/pr_stack.py` | 467 | printer | pr-stack | — | cuts three review branches and proves lossless (action) |
| `scripts/probes/compose_bench.py` | 684 | printer | bench | — | compose bench: median compose ms over a frozen pool on a throwaway DB |
| `scripts/probes/engine_ab.py` | 675 | renderer | engine-ab | — | composition A/B rig: shoots both editions |
| `scripts/probes/eval.py` | 197 | printer | eval | — | eval loop: scorecard, leaderboard, 10x ladder |
| `scripts/probes/grab_probe.py` | 694 | printer | grab-probe | — | source-grab probe timing, worker path |
| `scripts/probes/pictures_probe.py` | 666 | printer | pictures-probe | — | picture-pipeline probe rig: one issue through the worker, worst-first leaderboard |
| `scripts/quarantine.py` | 316 | renderer | flake-quarantine, verdict | collected | writes a flaky test into quarantine.toml |
| `scripts/quick.py` | 697 | printer | quick | escalation, explain_tables | driver of the quick page; the page is quick_page.py |
| `scripts/repo_search.py` | 299 | printer | search | — | wraps an external search binary; not a store projection |
| `scripts/run_drills.py` | 876 | printer | drills | — | fault-injection drill runner (test rig) |
| `scripts/showcase_png.py` | 376 | printer | showcase-png | — | composes and shoots one showcase page (render rig) |
| `scripts/static_delta.py` | 332 | printer | explain, verify-static-delta | escalation | runs the four checks; the page is static_delta_page.py |
| `scripts/test_taxonomy.py` | 653 | printer | test-taxonomy | collected, receipts, taxonomy | measures the taxonomy; the page is test_taxonomy_report.py |
| `scripts/test_value.py` | 674 | printer | test-health, test-taxonomy, test-value | collected | measures test worth; the page is value_report.py |
| `scripts/tests_cmd.py` | 276 | printer | tests | — | runs one pytest selection under memguard; summary echo |
| `scripts/verdict.py` | 517 | printer | verdict | escalation, explain_tables | driver of the verdict page; page is verdict_answer.py |
| `scripts/verify_changed.py` | 628 | printer | verify-changed | — | gate runner: scoped gate composed of three pieces |
| `scripts/verify_stages.py` | 147 | printer | verify-commit, verify-fast | — | gate runner: runs a gate's stages |
| `scripts/vocab.py` | 524 | printer | verify-docs, verify-static, vocabulary | — | gate: make targets named by pages exist |
| `scripts/vulture_ratchet.py` | 173 | printer | verify-static | — | gate: vulture @60 dead-code ratchet vs baseline; exit is the verdict |

## 4. The named views they really are (15)

The 24 view-orphans and 4 tools fall into **15 named views**; each is a query over one store (or
one index the tree already owns). The grouping is unchanged; module counts reflect the criterion
(`measure`, `owns` are argument queries and live in §3 as one-offs).

| View | Reads | Modules (orphans + tool) | Folded |
|---|---|---|---:|
| `walls` | `tip_stamps.json`, `parameter_proofs.toml`, `selftest.toml` | `parameter_proofs` + **tip-audit** | 2 |
| `escape-rate` | `visibility.duckdb` | `escape_rate` | 1 |
| `worktrees` | `git worktree list`, `refs/heads` | `worktree_prune` | 1 |
| `config` | `backend/app/config.py` | `config_explain` | 1 |
| `census` | `Makefile`, `selftest.toml`, `explain_*` tables | `denominator` + **explain**, `view`, **selftest** | 4 |
| `failures` | `evidence/reds.jsonl`, `evidence/reviews.jsonl` | `reds`, `escapes` | 2 |
| `reviews` | `evidence/reviews.jsonl` | `reviews` | 1 |
| `claims` | `claims.jsonl` (the lane ledger `tea-lanes` is not read: `make lanes` stays that page) | `claims`, `lanes` | 2 |
| `adoption` | `<runs>/receipts.jsonl` | `adoption`, `trial_report`, `capacity_report`, `session/report`, `life` | 5 |
| `taxonomy` | `harness/report/test-taxonomy-queue.json` | `test_taxonomy_report`, `test_health` | 2 |
| `index` | `scripts/concepts.json`, `reachable_pins.json` | `concepts`, `reachable` | 2 |
| `upkeep` | git log + import graph + `size_budgets.json` | `upkeep` | 1 |
| `facts` | `evidence/facts.jsonl` | `facts` | 1 |
| `verdict` | `escalation_paths.json` + verdict facts | `verdict_answer` | 1 |
| `report` | `harness/report/sources` | `report` + **scorecard** | 2 |

`adoption` is the clearest case for *views, not tools*: five modules read the same receipts lake
and print five different cuts of it. `census` is the clearest case for *data, not prose*: explain
and selftest both print the same registry from two tables.

## 5. The smallest read verb

One entry point, not a framework. A **view is a row of data**; the renderer is one function.

```
make view ARGS="<view>"              # brief: one screen, ≤ 512 B
make view ARGS="<view> --full"       # today's long page, byte-identical while it exists
make view ARGS="<view> --json"       # the rows as data, one object per row
```

- **Data:** `VIEWS: tuple[View, ...]` in one module (`scripts/view.py`), one row per view: `name`,
  `reads` (store paths), `query` (callable → rows), `brief` (≤ 512 B text), `full` (the existing
  renderer, unchanged), `json` (rows), and a pinned `full_budget_bytes` baseline.
- **Shape reuse, no second contract:** default brief, `--full` long page, `--json` rows — the
  shape `scripts/explain_brief.py` and `harness/core/selftest_page.py` already implement.
  explain's `--map` stays accepted as an alias of `--full` while its full page stays byte-identical;
  `--brief` is accepted as a no-op for callers that spell it.
- **One renderer:** `report_facts.Cell` / `Row` already is the tree's page vocabulary (scorecard
  reuses it). Views that are row-shaped render through it; the tool pages that are not
  (tip-audit's one-line-per-wall, selftest's table) keep their `--full` renderer behind the same
  verb.
- **Byte budget per view:** brief ≤ **512 B** (explain's today is 378 B, selftest's is 630–858 B —
  selftest is already over 512 B and would need a line cut or a 600 B budget), full pinned at its
  first measured size per view, json unbounded rows. The budget is a check in the view's test: a
  brief over budget reds.
- **What does not enter the verb (consistent with §1 and §6):** the **28 one-offs** keep their own
  command and their own rows — their page halves are *not* deleted by this layer (see §6); at most
  they call the shared header/footer/row renderer. The **46 different** modules are untouched.
  `measure`/`owns` stay argument queries; a future `make view ARGS="measure TERM=x"` is a separate
  decision, not part of this layer.

**What the build lane must register** (the harness refuses an unregistered module): the `view`
Makefile target is a non-gate row in `scripts/explain_non_gates.py` (an unregistered target reds
with `1 unclassified`); `scripts/view.py` needs a `harness/selftest.toml` row or a
`scripts/reachable_pins.json` row; `scripts/size_budgets.json` needs its ceiling if it grows; and a
test per view pins `--brief` bytes, `--full` byte-identity, and `--json` rows.

## 6. What it replaces, what breaks, what it buys

### Output consumers per tool (`git grep -l`, patterns recorded in `census.json`)

Counts exclude `evidence/projection/*` and this document (not consumers); patterns:
`evidence/projection/census.py::tool_caps`.

| Tool | Files naming it | code | docs | tests | records | Sites that parse the **printed page** |
|---|---:|---:|---:|---:|---:|---|
| explain | 84 | 48 | 12 | 20 | 4 | **2**: `scripts/verify_commit.py:316-322` runs `make explain` (default brief) and parses `(\d+) make targets … (\d+) unclassified`; `scripts/report_facts.py:287` runs `explain.py --map` and parses the named census line — **no edit under the `--map`-alias guarantee**. Runners `scripts/land_gate.py:56`; data importer `scripts/explain_targets.py:1`; 2 seeds `scripts/fact_seeds.py:178,197` |
| selftest | 74 | 32 | 9 | 25 | 8 | **2 sites + regexes**: `scripts/ops_page.py:25-26` (`SELFTEST_REDS = (\d+)\s+red`, `SELFTEST_INSTRUMENTS = (\d+)\s+instruments`, used by `selftest_facts`) over `make selftest`'s default brief, driven by `scripts/ops.py:227,367` (`make selftest ARGS=--allow-dirty`); `scripts/ops_types.py:22-28` is a **comment only** (not a parser). Runner `.github/workflows/nightly.yml`; data API `scripts/parameter_inputs.py:52,317`; registry `harness/core/registry.py` |
| tip-audit | 75 | 40 | 7 | 27 | 1 | **0** stdout parsers; exit-code consumers `.github/workflows/verify.yml:112` (`--require-tip`) and the `Makefile` merge step; catalogue rows `scripts/explain_gate_instruments.py:50`, `scripts/explain_provenance_rows.py:592`, `scripts/explain_shape_steps.py:41`; witness strings `scripts/parameter_proofs.py:27,213,218`; 27 test files (10 more than the named five: `test_tip_audit.py`, `test_tip_stamps.py`, `test_view.py`, `test_tip_inputs.py`, `test_land_check.py` plus ten smaller files) |
| scorecard | 44 | 21 | 11 | 3 | 9 | **0** external parsers; own `--check` compares committed md/html; runner `scripts/ops.py:254-259`; vocabulary consumer `scripts/report.py:92,169`; command-form regex `harness/session/utilization.py:43`; 3 test files (7 matching lines: `test_scorecard.py` 4, `test_ops_verdicts.py` 3) |

**How many consumers need editing:** because `--full` stays byte-identical and `--map` stays an
alias, the **default-page parsers** are **2 sites in 2 files** — `scripts/verify_commit.py:316-322`
(explain brief) and `scripts/ops_page.py:25-26` (selftest brief, driven by `scripts/ops.py:227` and `scripts/ops.py:367`), plus
the regexes inside `ops_page.py`. `report_facts.py:287` reads `--map` and needs no edit while the
alias holds. If `--full` were *not* kept byte-identical the blast radius is the whole table:
84 + 74 + 75 + 44 = 277 file mentions.

### The `report_facts.py` precedent — why `--full` byte-identity is not optional

At `e201aa01f` a fix-forward recorded the class: `report_facts.CENSUS` ran `scripts/explain.py`
bare and read an empty `Cell` (`measured=False`) after explain's default became the brief; the
named census line only prints under `--map`. The same class was swept across **16 call sites**
read, 5 changed. That is the measured cost of changing a default page without keeping the long
page — the view verb must keep every existing `--full` byte-identical, and every existing parser
moves to `--full`/`--json` in the same commit.

### Deletion list the layer buys — with the line split (and the §5 contradiction fixed)

The earlier draft called the 8 page-half modules "1 774 lines deleted" and 4 of them are classed
**one-off** in this very census (`ops_page`, `quick_page`, `static_delta_page`, `value_report`) —
which §5 says stay outside the layer. That was wrong in both directions. Line split by AST
(renderer function lines / other top-level logic / module overhead):

| Module | Total | render | logic | overhead | Class | What the layer buys |
|---|---:|---:|---:|---:|---|---|
| `scripts/explain_brief.py` | 62 | 19 | 15 (`print_default`) | 28 | tool (census) | **whole file** (render + dispatch): the view verb owns the dispatch |
| `harness/core/selftest_page.py` | 168 | 110 | 29 (`Report`) | 29 | tool (census) | **render 110**; `Report` (state + exit code) stays |
| `scripts/test_taxonomy_report.py` | 568 | 89 | 387 (page formatting: `document`, `headline`, `signal_states`, …) | 92 | **view** (taxonomy) | **whole file** — all page-building, no imported logic |
| `scripts/verdict_answer.py` | 502 | 111 | 292 (`decide` 75 + dataclasses/rules) | 99 | **view** (verdict) | **render 111**; `decide` + rules stay (imported by 4 modules + 4 tests) |
| `scripts/ops_page.py` | 274 | 70 | 161 (`selftest_facts` 21, `reds_facts` 4, `claims_facts` 9, `three_numbers` 31, `escalations` 80, `what_ran` 16) | 43 | **one-off** | **not deleted** (§5): render 70 only if the one-off calls the shared renderer. **34 of the 161 logic lines** (`selftest_facts`, `reds_facts`, `claims_facts`) are what `scripts/ops.py:84` imports and stay; the other **127** (`three_numbers`, `escalations`, `what_ran`) are called only inside `render` here and once from `harness/tests/test_ops.py:382` — they stay because the page needs them, not because a driver imports them |
| `scripts/quick_page.py` | 92 | 38 | 14 (`crash_line`) | 40 | **one-off** | **not deleted**: render 38 only if adopted; `crash_line` stays |
| `scripts/static_delta_page.py` | 75 | 15 | 27 (`exit_note`, `note_for`, `summary`) | 33 | **one-off** | **not deleted**: render 15 only if adopted; helpers stay |
| `scripts/value_report.py` | 320 | 75 (`render` 21 + `render_candidates` 20 + `render_deletion_queue` 34) | 182 (`header`, `finding`, `as_json`, `_flake_summary`, `_replacement_line` + map-reach helpers) | 63 | **one-off** | **not deleted**: render 75 (+ `as_json` 27 if `--json` replaces it) only if adopted |
| **sum of the 8** | 2061 | 527 | 1107 | 427 | — | **only 527 render lines fold cleanly; 1 093 are logic** |

**What the layer actually buys, counted by class (consistent with §5):**

| Fold item | Modules | Lines |
|---|---:|---:|
| View `render` functions of the 19 renderer-name views (incl. `test_taxonomy_report` 89, `verdict_answer` 111, `escapes` 45); the 5 printer-leg views have no `render` | 19 | **879** |
| `test_taxonomy_report.py` non-render page formatting (whole-file fold, minus its 89 render lines already counted) | (same 1) | **479** |
| `explain_brief.py` whole file (render 19 + dispatch 15 + overhead 28) | 1 | **62** |
| `selftest_page.py` render (`Report` 29 + overhead stay) | 1 | **110** |
| Tool renderers `explain.py` 214, `tip_audit.py` 19, `scorecard/__init__.py` 85 | 3 | **318** |
| **total foldable if every `--full` is byte-identical first** | **24 distinct** | **1 848** |

Not bought: the **4 one-off page halves** (761 lines total; 198 render lines — they stay with their
one-offs), the **4 different-things' renderers** (226 lines), and the **1107 logic lines** inside the
8 page-half modules (815 of them page formatting, not separately counted as fold; `ops_page`
161 — of which only 34 are imported by `scripts/ops.py:84`, the other 127 called only by `render`
and one test — and `verdict_answer` 292 are measured logic that stays).

**Byte baselines — recorded where cheap, stated where not.** `--full` byte-identity has no
recorded baseline for `ops_page` or `static_delta_page`; the rest are measured at `cc73f6f5d`
(page bytes in coworktree-style clean worktrees that carry `harness-local/`; where a page prints
its own timings or reads `harness-local/`, the baseline is a range observed across clean
worktrees of the same sha; where it prints the repo path, the baseline is normalized to the
fixed bytes `+ factor × repo path` so it holds in any clean worktree regardless of where it
sits, and expected bytes are `fixed + factor × len(your resolved repo path)` — each row says
which; a bare `git worktree add` without `harness-local/` gives scorecard 7 904 B, below its
floor):

| Page | Baseline | Note |
|---|---:|---|
| explain brief / `--map` | 378 B / 21 836 B | measured and re-measured live by `census.py`; one gate (`sabotage`) 1 337 B |
| selftest brief / `--full` | 630–858 B / 4 702–5 067 B | observed range across clean worktrees (exit 1, 5 reds): brief 743–858 B here and 636 B in a second clean worktree, `--full` 4 951–5 067 B here and 4 842 B there; red rows and timings move it, and the low bound is the green-trial-report reading 630/4 702; `e201aa01f` recorded 5 108 B |
| tip-audit | 413 B | measured on the `4aee42709` tree (70/70 checks, exit 0, all four wall readings green — exact across clean worktrees in that certificate state; 411 B when a certificate reads `red read`, 409 B when parity is red too) |
| scorecard `--json` | 8 600–8 710 B | observed range across clean worktrees at the header sha (exit 2; `harness-local/` worklogs move it: 8 704 B here, 8 673 B in a second; assumes a coworktree-style clean worktree — a bare `git worktree add` without `harness-local/` gives 7 904 B) |
| test-taxonomy `--report` | 2 197 B + 2 × repo path | normalized across clean worktrees (5 s, exit 0, collection UNMEASURED): the report prints the repo path twice, so bytes minus 2 × the path length are constant — 2 235 B at a 19-char path, 2 243 B at 23 chars; a few bytes move run to run |
| quick | 35 900–36 400 B | observed range (`make quick` output, exit 1; timings and red rows move it: 36 336 B here, 35 935 B in a second clean worktree) |
| value_report | 442 B + 1 × repo path refusal | **no page baseline**: `scripts/test_value.py --report` refuses without a kill map / `collected.json`, and the refusal prints the repo path once (exit 2); bytes minus the path length are constant — 461 B at a 19-char path, 465 B at 23 chars |
| ops_page | **not recorded** | runs the night's instruments (300 s budget) |
| static_delta_page | **not recorded** | checks out the base and runs four toolchains |

### Which walls' inputs a change would stale (measured from `tip_inputs.wall_inputs`)

The four validation walls and their derived+declared input sets at `cc73f6f5d`: sabotage 52,
parameter-proofs 60, scenarios 204, parity 39 paths. A change to any file in a wall's set makes that
wall's certificate `STALE`; the lane that moves it re-reads and signs that wall (`walls-refresh`).

| File a P4 change would touch | sab | parameter | scen | parity |
|---|:-:|:-:|:-:|:-:|
| `harness/selftest.toml` (rows for every tool) | ● | ● | ● | ● |
| `Makefile` (the new `view` target) | ● | ● | ● | ● |
| `scripts/explain_provenance.py` | | | ● | ● |
| `scripts/explain_non_gates.py` | | | ● | ● |
| `scripts/explain_gates.py` | ● | | | ● |
| `scripts/explain_targets.py`, `explain_queue.py` | | | ● | |
| `harness/core/selftest.py`, `selftest_page.py` | | ● | | ● |
| `scripts/parameter_proofs.py` | | ● | | |
| `harness/parameter_proofs.toml` | ● | ● | | |
| `scripts/explain.py`, `explain_brief.py`, `explain_shapes.py` | | | | |
| `scripts/tip_audit.py`, `tip_inputs.py`, `tip_stamps.py`, `tip_stamps.json` | | | | |
| `harness/scorecard/*`, `scripts/report_facts.py`, `scripts/report.py` | | | | |
| `scripts/reds.py`, `reviews.py`, `reachable.py`, `harness/session/report.py` | | | | |
| `harness/bin/claims.py` | | ● | | |
| `scripts/lanes.py` | | ● | ● | |

Also in wall inputs (not in the table above): `scripts/adoption.py`, `scripts/denominator.py`,
`scripts/owns.py`, `scripts/trial_report.py`, `harness/core/capacity_report.py` → parameter-proofs;
`scripts/ops.py` → scenarios + parity; `harness/scenarios/run.py` → scenarios;
`scripts/edition_reel/loop.py` → scenarios + parity.

**The trap, corrected against the live tree:** `tip-audit`'s *page definition* that the walls
watch is its `harness/selftest.toml` row (lines 115, 674; all four walls) and its catalogue rows in
the `explain_*` tables (parity / parameter-proofs / scenarios) — **not** `scripts/tip_audit.py`,
`tip_inputs.py`, `tip_stamps.py` or `tip_stamps.json`, which are in **none** of the four input
sets today. `parity` is the wall that watches it because `parity`'s command includes
`harness/tests/test_selftest.py` (the registry agreement) and its declared inputs include
`explain_gates.py`, `explain_provenance.py`, `explain_non_gates.py`. So: adding the `view` target
to the Makefile stales **all four** walls before a single view exists; adding the selftest row
stales all four again; changing `report_facts.py` stales none of them and is exactly the silent
break class (`e201aa01f`). Plan the wall re-reads into the build lane, not after it.

## 7. Proofs and limits

- **Re-derivable by one command:** `uv run python evidence/projection/census.py` rewrites
  `evidence/projection/census.json` and prints the counts, every orphan with class/found-by/line
  count/targets, and the four consumer splits; it also re-measures `explain` and records the AST
  line split, each wall's input-set size, the flag count and the remaining page baselines. It is
  deterministic and its `unclassified` count moves when a module is added.
  `uv run python scripts/projection_quotes.py --write` (also called by `scripts/rederive.py` after
  the census) re-quotes this document's census rows/sums and `scripts/view.py`'s census baselines,
  or refuses naming a row it cannot parse.
- **Counts without a count:** the buckets above are printed by that one command; the consumer
  splits come from `git grep -l -E <pattern>` (patterns in `evidence/projection/census.py::tool_caps`);
  wall inputs from `tip_inputs.wall_inputs` at `cc73f6f5d`.
- **Proved here:** population 106 = 8 tool modules + 98 orphans (36 renderer + 62 printer);
  classes 24 view / 28 one-off / 46 different, `unclassified: 0`, `views_without_ir: 0`;
  the 15-view grouping; four tools' shapes and measured page bytes; 29 `--json` flags, 1
  `--brief` flag (review evidence brief, not a page); 2 default-page parser sites in 2 files; the line split of the 8 page halves (527 render / 1107 logic / 427 overhead); 1 848 foldable lines before byte-identity; live wall-input
  membership (36 of the 106 universe modules are in a wall input set; `Makefile` and
  `harness/selftest.toml` are in all four).
- **Not proved:** the labels are adjudicated under a stated criterion, not measured — 4 flips of
  the old 36 cross 50 %, and on 88 each flip is 1.1 points; no view's `--brief` was written or
  measured against 512 B (selftest's current brief is 630–858 B, already over); `--full` baselines for
  `ops_page` and `static_delta_page` are not recorded; that any deletion keeps `--full`
  byte-identical (no implementation yet); that the 13 views cover every row a consumer reads.
- **Pinned and not pinned:** `scripts/tests/test_projection_census.py` pins the header sha (it must
  exist and equal `merge-base(lane/projection-design, land/final5)`), the §1 population/classes/
  falsifier shares and printer-leg view list, every §3 row's class/targets/IR/lines/leg, the §4
  13-view grouping and labels, the §2 explain catalogue, flags and byte baselines (selftest as its
  observed range), the §6 consumer counts and sum, the 8-row AST line split and `ops_page`'s
  34/127 import split, the fold table, the §6 wall-input matrix and trap membership, and the
  restated numbers in §5 and §8 (`explain` and `tip-audit` bytes, the one-off/different counts).
  **Left unpinned by design:** §1's label-sensitivity arithmetic and the rest of its narrative (4
  flips of 36, 1.1 points per flip); §2's shape prose; §5's 512 B budget prose; §6's per-file
  parsing-site line citations and matching-line breakdowns; §7's limits narrative; §8's build
  sketch prose. **Recorded, not live-measured:** the `scorecard`, `test-taxonomy`, `quick`,
  `test_value --report` refusal and `tip-audit` baselines are pinned to `census.py`'s recorded
  constants (`RECORDED_BASELINES`), not re-run on every census. **Four** are stored as **observed
  ranges across clean worktrees of the same sha** rather than one number: `scorecard` (8 600–8 710 B;
  `harness-local/` worklogs move it — the range assumes a coworktree-style clean worktree that
  carries `harness-local/`, and a bare `git worktree add` without it gives 7 904 B, below the
  floor), `quick` (35 900–36 400 B; timings and red rows), `selftest` brief 630–858 B and `--full`
  4 702–5 067 B (red rows and timings). **Two** path-printing baselines store a constant plus a
  factor instead of a range: `test-taxonomy --report` 2 197 B + 2 × repo path (2 235 B at a 19-char
  path, 2 243 B at 23) and `test_value --report` refusal 442 B + 1 × repo path (461 B at 19 chars,
  465 B at 23) — subtract the printed repo path and the bytes are constant, so compute the expected
  bytes from your checkout's resolved path length. **Only `tip-audit` 413 B / 98 checks reproduces
  exactly in any clean worktree**, because it prints only shas and certificate states: on the
  `4aee42709` tree all four certificates read green, so all four rows say
  `green read` and the page is 413 B (a `red read` is 2 B shorter: 411 B, 409 B
  when parity is red too). All six were re-read by hand in two clean worktrees at the header sha
  (`cc73f6f5d`) and `tip-audit` again on `4aee42709`.
  Caveat: worklogs, host timings and red rows move the ranged ones
  between clean worktrees, so compare against the range, not a remembered byte count.

## 8. Build sketch (if approved — not this lane)

1. `scripts/view.py` with `VIEWS` as data and the brief/`--full`/`--json` shape; `make view` target;
   its catalogue row, selftest row and reachable row (the three registrations).
2. First two views with byte-identity proof: `census` (explain brief 378 B + `--map` 21 836 B) and
   `walls` (tip-audit 413 B) — both already have a brief or full page to diff against.
3. Move the 2 default-page parser sites (`verify_commit.py:316-322`, `ops_page.py:25-26` via
   `scripts/ops.py:227` / `367`) to `--full`/`--json` and prove them red before / green after on the same input.
4. Add views one store at a time (`failures`, `reviews`, `claims`, `adoption`, `taxonomy`, …);
   delete a page-half module only when its view's `--full` diffs byte-identical against the
   recorded baseline above. Leave the 27 one-offs and 38 different things alone.
5. Re-read the walls the change staled (`make tip-audit`, then `walls-refresh`) in the same lane.
