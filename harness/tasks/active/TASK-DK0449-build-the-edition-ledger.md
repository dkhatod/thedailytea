---
id: TASK-DK0449
title: "Build the edition ledger"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0447", "TASK-DK0448"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-23"
---

## Goal

Every printed count and minute reads one `EditionLedger`; a printed item costs its printed minutes and the source length prints as the remainder; room follows design §14.4 (weights, day factor, 60% cap); a critic rule refuses a plan whose printed numbers disagree with the ledger. The judge's number checks pass on every corpus day.

## Non-goals

No back section (DK0455), no layout change beyond the words of the numbers.

## Definition

- **Assumptions and readings:** ADR amendment 10 §1. The scout found `flow/desks.py:73–129` sums full lengths, `editor/modes.py:146–157` costs previews at 2 min, and `_select_desks()` uses equal shares.
- **Questions asked:** The owner chose 'the News desk must represent the time we set'; the unit decision was delegated and is recorded in the ADR.
- **Beyond the ask:** Make disagreement impossible by construction (one source, keyed numbers) instead of fixing each number; print what a desk left ('24 more in More, p. 11').
- **Raw material:** `editor/desk_plan.py`, `editor/modes.py`, `editor/order.py:309–325`, `flow/desks.py`, `flow/furniture/desk_contents.py`, `flow/furniture/words.py`; design §14.4; the live day's plan.
- **Method and tools:** TDD: the judge's number checks are the failing tests. Add ledger keys to printed numbers in the plan contract (schema version rises).
- **Independent proof:** The judge's number-truth checks flip from xfail to pass on all corpus days; the live 60-minute paper's News shows printed minutes within its share.
- **Rewritten ask:** Make one ledger the only source of every printed number, charge items by what prints, apply the §14.4 room rule, and refuse plans whose numbers disagree.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Cover, contents, desk heads, pieces and the end page in the reader and print.
- **Plausible failure:** The plan's numbers agree but the frontend formats a different field.
- **Falsifier:** The judge reads printed text from the rendered plan primitives; a hand-broken ledger value makes the critic refuse.

## Plan

1. Define the ledger and its keys; cost rules for brief, preview, full, notice, watch, listen.
2. Route every printed number through it; replace equal shares with §14.4 room.
3. Add the critic rule; flip the judge checks; amend ADR schema version.

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`
- `harness-local/agent-workflow/evidence/r11-ledger/corpus.md` (r7 -> r8 verdict by surface)
- `harness-local/agent-workflow/evidence/r11-ledger/corpus-probe-r8.json`, `corpus-probe-r8.log`
- `harness-local/agent-workflow/evidence/r11-ledger/files.txt` (the 63 paths of the Ledger diff)
- `harness-local/agent-workflow/evidence/r11-ledger/rebaseline.md` (run 9: failure classes)
- `harness-local/agent-workflow/evidence/r11-ledger/pyrefly-after.log`,
  `pyrefly-curated-before.log`, `ruff-check-after.log`, `check-sizes-r9.log`,
  `lint-imports-r9.log`, `equiv-check-r9.log`, `equiv_check.py`
- `harness-local/agent-workflow/evidence/r11-ledger/subset-h{1,2}-c{0,1,2}-r9.log`,
  `subset-chunks-r9.status`
- `harness-local/agent-workflow/evidence/r11-ledger/handoff.md`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Every printed count and minute on the five reader surfaces agrees with the ledger, and none is unkeyed. | `memguard.sh 3000 900 uv run python evidence/r11-ledger/probe_corpus.py evidence/r11-ledger/corpus-plans-r8 evidence/r11-ledger/corpus-probe-r8.json` -> `overall findings` | 72/72 plans, 0 findings, 0 unkeyed, 0 keyed disagreement; pieces keyed 1934 -> 1966 against r7 | Private open-corpus days only. No sealed day was read. The five surfaces are the probe's partition, not every primitive the composer can emit. |
| The composer's type contract says a slot may hold a keyed value, so no site has to cast. | `memguard.sh 3000 600 uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'` -> `INFO 0 errors` | 0 errors (219 suppressed, 28 warnings); the inherited 30 (24 package, 6 tests) are gone | Pyrefly sees annotations, not runtime values. A `Keyed` that never reaches a checked signature stays unseen. |
| The verification edits print no different word. | `memguard.sh 3000 900 uv run python evidence/r11-ledger/equiv_check.py` -> `identical=` | `fullstory-2026-11-16` identical in paper and daylight, a4 and phone (47/109 pages), byte for byte against the r8 cache | One day of 18. The equivalence check reads the composer, so a bug shared by both revisions would compare equal. |
| No failure in the mandated subset is caused by the Ledger diff. | six chunk runs under `memguard.sh 3500 900 … -n 2 -p no:randomly`, then each failing test in `/tmp/ledger9` (HEAD + `files.txt` only) | 6 failed, 2012 passed, 9 skipped, 11 xfailed; 2 class A (fixed), 4 class B (reported by id) | The clean worktree holds only the 63 `files.txt` paths. A cause inside a file another lane also edited cannot be separated this way. |
| File size budgets and module boundaries hold. | `uv run python scripts/check_sizes.py`; `uv run lint-imports` | 789 files, 8 over ceiling, 0 problems; 13 kept, 0 broken | Ceilings are hand-set, so "no problem" is not "well-shaped". |
| The style, ruff and format gates hold on the touched files. | `uv run ruff check backend/app/curated backend/tests`; `uv run ruff format` on the touched paths | `All checks passed!`; format applied to the Ledger paths only | The whole-tree `ruff format` was not run, because six lanes share the tree. |
| The contract did not change in this run, so no OpenAPI or client file needed regeneration. | `git diff --stat` on `backend/app/curated/contracts/*` | No contract file touched by this run; `openapi.json` and `client.ts` carry the earlier schema-3 change only | `make docs-openapi` and the client generation were not run, so a drift already present is not detected here. |

## Blockers
- Four class-B failures sit in the Ledger diff's files but not in its code:
  `test_curated_covers.py::test_the_fold_leaves_every_multi_desk_front_byte_identical` and the
  three `test_curated_variety.py` rows pass in a worktree of HEAD plus `files.txt` only, so
  another lane's uncommitted change moves their bytes. The Clean2 lane and CleanTrace own the
  cause and the values; they must not be re-pinned for it.
- No commit, no pull request and no `harness task update` were run in this session, by the
  brief. The manager owns the gate.

## Terminal Status
- **Current state:** Verification complete on the final revision. Corpus verdict 72/72 with
  0 unkeyed numbers; `pyrefly` 0 errors; six subset chunks at 6 failed / 2012 passed, of which
  the 2 Ledger-caused failures are fixed and the 4 remaining are another lane's bytes.
- **Next action:** The manager runs `harness task update TASK-DK0449 --status READY_FOR_REVIEW`
  (this session was told not to), then commits the 63 paths in `files.txt` and opens the pull
  request. CleanTrace's values decide the covers and variety rows; they land after this diff.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

- 2026-11-23 (OakNova gate): HEAD 727fa4d8 + the 64 paths in evidence/r11-ledger/files.txt in /tmp/oak-gate: `make verify-fast` → ruff passed, pyrefly 0 errors, import-linter 13 kept/0 broken, sizes 0 problems, pytest 1 failed/1312 passed. The failure was test_curated_facts schema_version pin "2", which the bump makes "3"; the fixed file was missing from files.txt, was added, and test_curated_facts gives 85 passed. Frontend: vitest src/lib/curated 16 passed; `npm run check` in the main tree (a superset) gives 0 errors. The 201 errors in the gate worktree are unrelated routes with ungenerated `$types`, an environment problem.
