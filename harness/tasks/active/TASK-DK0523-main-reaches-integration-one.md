---
id: TASK-DK0523
title: "Main reaches integration: one head, both behaviours, the dev database migrated"
owner: "Dhruv Khatod"
branch: "int/main-into-integration"
base: "93791b737fca2edf05b52dd76265b2f02b1106ef"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

`main` (weather preferences, appearance, paper status, Google News, the Substack profile fix,
Spotify and connected accounts) is merged into `lane/integration` with every conflict settled,
exactly one alembic head, and the dev database at a head the code that reads it knows.

## Non-goals

- No engine or product behaviour is designed here: both sides' behaviour is kept, and where they
  truly disagreed (Substack profile links) the newer ADR's behaviour stands, with its test rewritten.
- No budget is raised: two ceiling entries move to the merged file's own size, never above it.
- `main`'s shipped migrations are never edited.

## Definition

- **Assumptions and readings:** Routine merge work, so one line per field. Reading: "bring main into
  integration" means one merge commit on a branch off the integration tip, with the generated files
  regenerated rather than merged, and the migration collisions settled by renumbering the side that
  has not shipped.
- **Questions asked:** Four, answered at STOP 1: merge #118 now; integration's page-cap ADR becomes
  ADR-0120; the cloud dev database goes to main's head only (integration's renumbered revisions go to
  the LOCAL database); recreate the shared local `dailytea_test` at the new head. Plus: add a
  `.worktreeinclude` (a complaint, fixed here).
- **Beyond the ask:** Prove the merged schema with a from-empty upgrade, prove the two new plugins
  reach a desk with a reason (a test), and prove a worktree made by `coworktree` can run the gate
  (the `.worktreeinclude`).
- **Raw material:** `git merge-tree` for the conflict list before the merge; `alembic history` on both
  sides; the failing tests themselves (`test_spotify_ingest_db`, `test_substack_profile_links`).
- **Method and tools:** `git coworktree add`; `make verify-fast`; a curated slow-test set on a real
  Postgres; `scripts/gen_schema_doc.py`; `export_openapi.py` + openapi-typescript; `alembic
  upgrade head` from empty; `scripts/page_png.py` for the paper.
- **Independent proof:** CI on the rolling PR, the seam gate, and the from-empty migration run.
- **Rewritten ask:** "Merge current main into integration on a branch, settle every conflict by keeping
  both behaviours, leave one alembic head with main's revisions untouched, put the dev databases where
  the code that reads them expects, and show the gate and a composed page."

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Merge `origin/main` into `int/main-into-integration`; list every conflict.
2. Settle code, docs, budgets and generated files; renumber integration's migrations to 0025-0030 and
   add mergepoint 0031.
3. Prove: verify-fast parts, curated slow set on a fresh database, from-empty upgrade, page_png page 1,
   cloud and local dev databases migrated, shared test database recreated.

## Progress

- 2026-12-02 05:30: merged `origin/main` (57f574d0) into `int/main-into-integration` (58a6fb2a): 15
  conflicts, all settled; merge commit 7c4d0bc5.
- 2026-12-02 06:20: sync with the moving tip (d9ce532a): one more conflict in `docs/README.md`
  (ADR-0119 and ADR-0121 arrived); commit 93791b73.
- Databases: cloud Supabase dev database stamped back and upgraded to `000000000022` (main's head,
  data kept); local `dailytea` upgraded to `000000000031` (the lanes' database); shared local
  `dailytea_test` dropped and recreated at `000000000031`.
- `.worktreeinclude` added (170c6198) and proved: a worktree made from a branch that has the file
  arrives with `.env`, `frontend/node_modules` and `harness-local/corpus`, and runs the gate.

## Recall
### 2026-12-02T05:24:14+00:00 plugins: none
### 2026-12-02T05:24:14+00:00 schema: none
### 2026-12-02T05:24:14+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `int/main-into-integration` @ 93791b73; merge commits 7c4d0bc5 and 93791b73.
- `backend/migrations/versions/20261202_0430_0031_merge_weather_and_curated.py` (head `000000000031`).
- `docs/adr/0120-a-desk-states-its-page-cap.md` (was 0118).
- `.worktreeinclude`.
- `backend/tests/test_curated_new_plugin_desks.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| claim | probe | result | not proved |
|---|---|---|---|
| Every conflict is settled and the tree is clean | `git status --porcelain` | empty; merge commits 7c4d0bc5 and 93791b73 | not reviewed by a second reader |
| There is exactly one alembic head | `uv run alembic heads` | `000000000031 (head)` | n/a |
| main's shipped migrations are untouched | `git diff --quiet origin/main -- backend/migrations/versions/2026{1108,1109,1110}_*` | identical for 0019, 0020, 0021, 0022 | n/a |
| The chain applies from an empty database | `DATABASE_DIRECT_URL=…/dailytea_test uv run alembic upgrade head` (after `createdb`) | 18 -> 25..30 and 18 -> 19..22 -> 31; 35 tables | does not prove a downgrade path |
| The generated API files match the code | `make docs-drift` | exit 0, no diff | does not prove every endpoint has a consumer |
| The generated schema matches the database | `scripts/gen_schema_doc.py --check` | `up to date` | n/a |
| Ruff, sizes and formatting are clean | `ruff check .`, `ruff format --check .`, `scripts/check_sizes.py` | `All checks passed`, `1987 files already formatted`, `0 problem(s)` | n/a |
| Pyrefly is as red as the tip, not redder | whole-tree `pyrefly check` on both trees | 57 errors here, 72 on the clean tip (main's `proof_sheet.py` is type-cleaner); every error file is byte-identical on both | folios.py reports 1 error here that the clean tip's whole-tree run does not; the file is byte-identical, so it is an inference-order artefact, not a merge edit |
| The merge's own unit and slow tests pass | `pytest` fast suite (2159 passed) and a curated slow set on `dailytea_test` | 2159 passed / 3 failed; 140 passed | the 3 fast failures: `pour[heavy]` fails on the clean tip too; `dev_review` and `opener[phone]` fail only while `harness-local/corpus` is present (removing it: pass and skip) |
| A Google News item and a Spotify item reach a desk | `pytest backend/tests/test_curated_new_plugin_desks.py` | 4 passed; both land in **News** by `desk.kind` with `{kind: article, desk: news}` | does not prove them printed on a page (no captured day carries them yet) |
| The paper still composes | `scripts/page_png.py --day day-2026-12-01 --frames a4 --pages 1` | page 1 drawn, picture 1/1 | one page of one night |
| The frontend suite matches | `npm run check`, `npm run test:unit -- --run`, Playwright on the two conflicted specs | svelte-check 0/0; vitest 1708 passed; Playwright 43 passed, 8 failed | the 8 are the night-clock `.wash` reds, pre-existing on main (same files, clock-dependent rule) |
| The cloud dev database is at main's head | `select version_num from alembic_version` on `DATABASE_DIRECT_URL` | `000000000022`; weather, appearance, connections present; 35 tables | not exercised by a running main server |
| Lanes have a local database at the integration head | `select version_num` on `postgresql://dailytea@localhost/dailytea` and `…/dailytea_test` | both `000000000031` (35 tables) | lanes running an OLD branch (revision 0024) cannot use it until they rebase |
| A worktree made by coworktree can run the gate | `git coworktree add --detach /tmp/wtest HEAD` then `uv run python scripts/check_sizes.py` | `.env`, `frontend/node_modules`, `harness-local/corpus` present; `0 problem(s)` | the checkout it was made from (this branch) has the file; `main` does not yet |
| The seam gate accepts the diff | `harness check --fail-on-seam` | `seam gate passed: domains recorded or sensor-verified` | n/a |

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
- `main` has no `.worktreeinclude` until this branch lands in it: until then a worktree made from the
  main checkout still gets nothing. One file, one PR.

## Terminal Status
- **Current state:** READY_FOR_REVIEW; the manager lands it with `land.sh`.
- **Next action:** `NO_REDS=1 land.sh` from the manager; then the shared `dailytea_test` stays at 31.
- **PR:** none: this lands on `lane/integration` through `land.sh`.
- **Merge commit:** 7c4d0bc5 (main) + 93791b73 (the moving tip)

## Verification

``` bash
make verify-fast
```
