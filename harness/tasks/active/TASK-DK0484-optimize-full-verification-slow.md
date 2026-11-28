---
id: TASK-DK0484
title: "Optimize full verification slow and frontend stages"
owner: "Dhruv Khatod"
branch: ""
base: "41ff7e38652661d61e1497afe7713a7d57b0298c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

Make `verify-full` fast and observable without weakening coverage. Done means the slow backend stage and frontend unit/e2e stages have retained native baselines, one or more root-caused optimizations with falsifiers, a decision on observing the slow stage, and a green `verify-full` gate on final bytes.

## Non-goals

- No product behavior, API, UI interaction, browser fixture, orassertion weakening.
- No skip, xfail promotion, cap/threshold raise, dependency, CI, config, or Docker change without a separate owner decision.
- No row A, selector, ledger, explain renderer, DB benchmark, `T_trust`, or performance claim.
- No commit or PR until the owner approves the optimized full suite.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked to focus on the unoptimized parts of `verify-full`: slow backend pytest and frontend `npm test`. I treat speed and visibility as joint goals, with native reports still authoritative.
- **Questions asked:** Owner confirmed the `verify-fast` optimization direction and asked for the same ambitious workflow here. No new decision was needed to start measurement.
- **Beyond the ask:** Establish reusable observed baselines for slow and frontend stages so later optimizations can be compared without re-deriving the test contract.
- **Raw material:** `Makefile`, slow test files and fixtures, `frontend/package.json`, unit and Playwright specs, CI verification config, and retained observer artifacts.
- **Method and tools:** Run bounded native/observed profiling, identify root causes, add red-first falsifiers, optimize one area at a time, and compare with retained artifacts.
- **Independent proof:** Native JUnit/Vitest/Playwright reports, observer summaries where applicable, named review, and a final `verify-full` gate on accepted bytes.
- **Rewritten ask:** Optimize the slow and frontend stages of `verify-full` with evidence-first workflow, preserving every assertion and adding visibility where it helps diagnosis.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Developers and agents get a full verification command that is fast enough to run before merge and gives referenceable evidence on failure.
- **Plausible failure:** A slow or browser test is skipped, shortened, made flaky by shared state, or passes because its fixture/assertion was weakened.
- **Falsifier:** Mutation or targeted failure must still be caught; native reports and counts must remain comparable; repeated runs must show stable behavior.

## Plan
1. Capture bounded native/observed baselines for slow backend and frontend stages.
2. Profile root causes and implement scoped optimizations with red-first falsifiers.
3. Decide slow-stage observation, re-run scoped baselines, obtain review, and run one final `verify-full` gate.

## Progress
- 2026-11-28: Task opened after owner asked for the same ambitious optimization workflow on `verify-full`. No baseline or edit yet.
- 2026-11-28: First slow baseline timed out at 600s with partial failures and no artifact. Collection found 620 slow tests, mostly DB tests; no source edit. Four audit lanes launching.
- 2026-11-28: Frontend unit baseline retained: 1524/1529 pass in ~3s; all five failures from another lane's untracked PhoneSizeSheet.svelte missing export. Optimization baseline must use clean HEAD.
- 2026-11-28: Playwright scope audit: 514 local tests/60 files, 440 CI/55 files, 11 smoke; no safe assertion cut; curated-review prep and setup-helper reuse are bounded candidates.
- 2026-11-28: Clean-HEAD Vitest baseline green: 153 files, 1520 tests, 0 failures, 2.62s, 654MB peak; earlier 1529 tests included a foreign untracked component.
- 2026-11-28: Slow-suite structure audit: 620 cases; 476 per-test DB builds, 12 migration tests with 24 Alembic calls, 20 poll-sleep tests; high-value candidates named, no source edited.
- 2026-11-28: F1-F3 stale contract pins fixed in tests only: curated/4, schema 4, editor callback keywords; RED 3 failures to 3 isolated passes and 11 owned-file passes.
- 2026-11-28: Scheduler parking fixture narrowed: 16 DB cases request it explicitly, two pure cases avoid it; red/green and setup-show pass; module run green.
- 2026-11-28: F7 investigation traced 134 contacts to More desk back pages; spine 0px law stands, More layout defect recommended for fix; product authority awaits owner.
- 2026-11-28: Owner ruled to keep the 0px law and fix More layout; no test narrowing. Four bounded lanes launching for layout, migration fixtures, DB cleanup, and Playwright setup reuse.
- 2026-11-28: DB-write cleanup lane passed: user-scoped sweeps remove leaked rows in compose/job/pictures tests; 63 cases pass with zero new users/rows/orphans; red mutation proved cleanup.
- 2026-11-28: Migration fixtures reuse a prepared template: Alembic calls 24 to 18, 13 tests green serial and xdist, no leftover DBs.
- 2026-11-28: More layout F7 fix passed: named 6px inter-unit lead, zero spine contacts, 36 adjacent and 98 critic/furniture tests green.
- 2026-11-28: Above-rule glue audit: 5px More glue is low severity, not a 0px contact; page-kit §5 binding to More unresolved; deferred from this PR.
- 2026-11-28: Playwright curated-review helper extracted with discovery parity and mutation proof; 2-test subset green with temporary 600s hook timeout; default 180s failure reproduced at clean HEAD.
- 2026-11-28: Playwright timeout root cause: private-corpus compose takes 318-338s against a 180s hook; helper adds no duplicate compose; remedy requires owner ruling.
- 2026-11-28: Owner chose hash-bound precomputed corpus artifact for Playwright; no timeout raise or deferral.
- 2026-11-28: Full observed slow run found F8, another stale observe() callback; fixed test-only with RED/GREEN and 8/8 owned-file passes.
- 2026-11-28: First observed slow result is not final because a task-file edit invalidated candidate hash during the run; frozen-bytes rerun queued after Playwright artifact lane.
- 2026-11-28: Frozen observed slow rerun green: rc 0 in 784.9s, run `20261128T174646-a070b0fb7f`, 620 passed/2 xfailed, observer green, stale empty, candidate digest unchanged.

## Recall
### 2026-11-28T10:42:48+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-28T10:42:48+00:00 ci: RULE-004, INBOX, INBOX, INBOX, INBOX
### 2026-11-28T10:42:48+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| `verify-full` has an unoptimized slow and frontend tail | `Makefile` -> `verify-full` recipe | slow pytest native; `npm run test` native; no observed artifacts | No timing, root cause, or speedup claim |
| Clean-HEAD frontend unit baseline is green | `full-verification/frontend-unit-clean-head-junit.xml` -> tests/failures/time | 1520 tests, 0 failures, 2.62s, 654MB peak | No e2e result or whole-verify-full timing; foreign untracked component excluded |
| Slow suite structure is inventoried | `full-verification/slow-suite-structure-RESULT.md` -> AST/collection counts | 620 cases; 476 per-test DB builds; 12 migration tests with 24 Alembic calls; 20 poll-sleep tests | No timing, execution or fixture-semantics change |
| F1-F3 stale contract pins are fixed | `full-verification/stale-contract-pins-RESULT.md` -> red/final JUnit | RED 3 failures; final 3 isolated passes and 11 owned-file passes | No full slow suite or product behavior change |
| Scheduler parking is explicit and narrow | `full-verification/scheduler-fixture-narrowing-RESULT.md` -> red/green probes, setup-show, module log | 16 DB cases request parking; 2 pure cases avoid it; 40-case module run green | No controlled speedup, full slow suite or gate |
| F7 root cause is More layout, not spine law | `full-verification/spine-invariant-investigation-RESULT.md` -> per-day/frame probes | 134 contacts, all `more:desk:*`; mockup has 11px below border; More packing has no gap | No product fix, browser check, owner ruling or gate |
| Slow DB writes are swept after each user-scoped case | `full-verification/db-write-cleanup-RESULT.md` -> before/after row counts, setup/teardown, mutation | 63 cases pass; 61 leaked users before, 0 new users/rows/orphans after | Other modules and full verify-full not covered |
| Migration fixture calls are reduced with preserved isolation | `full-verification/migration-fixture-RESULT.md` -> call logs, mutation probes, JUnit | 24 Alembic calls to 18; 13 tests green serial and xdist; 0 leftover DBs | No arbitrary worker counts, crash-kill teardown or full gate |
| F7 More layout fix preserves the 0px law | `full-verification/more-layout-fix-RESULT.md` -> exact slow test, geometry probe, adjacent suites | 6px lead; 0 contacts; 36 adjacent and 98 critic/furniture tests green | No rendered visual check or full verify-full |
| Frozen observed slow stage is green | `full-verification/frozen-slow-rerun/result.json` -> rc, verdict, counts, stale, candidate_digest | rc 0; 784.9s; 620 passed, 2 xfailed; green with stale empty; digest frozen | No verify-full, CI or frontend gate result |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS; task definition complete; baselines pending.
- **Next action:** capture slow-stage and frontend baselines in parallel, then profile root causes.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
