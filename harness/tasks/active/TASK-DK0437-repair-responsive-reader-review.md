---
id: TASK-DK0437
title: "Repair responsive reader review findings"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Repair independently reviewed responsive reader failures without unsafe position jumps or print fallback.

## Non-goals
Do not alter backend, unrelated edits, browser artifacts, or commit.

## Definition
- **Assumptions and readings:** TASK-DK0435 and TASK-DK0436 describe the uncommitted implementation. The owner approved conservative continuity, A4 print, and latest request wins.
- **Questions asked:** None needed. The owner resolved the behavioral choices and requested implementation.
- **Beyond the ask:** Protect returning readers against stale state and misleading recovery.
- **Raw material:** Reader source, callers, contracts, tests, and review findings.
- **Method and tools:** Reproduce each finding with focused failing tests before repair; extract coherent components to meet size limits.
- **Independent proof:** Focused tests and static checks falsify state and rendering errors. Browser proof remains independent.
- **Rewritten ask:** Repair reviewed reader continuity, frame validation, print, notices, and request ordering without changing unrelated work.

## Budget
- Reader files and focused verification only.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** Readers resume safely and print an A4 edition or receive actionable failure.
- **Plausible failure:** Async requests and mismatched frame identities silently discard position or print wrong sheets.
- **Falsifier:** Focused tests cover failures and valid transitions; independent browser review checks visual behavior.

## Plan
1. Trace reader and add focused regression tests for each reproducible finding.
2. Repair state and extract FrameNotice.svelte, ReaderModalArticle.svelte, ReaderFallback.svelte, and ReaderPrint.svelte to separate notice, modal, and print responsibilities to satisfy file budgets.
3. Run focused tests, Svelte checks, and size checks; report evidence and browser limitations.

## Progress
- Reproduced empty plans, stale notice, mismatched identity, print fallback, and delayed resume in failing focused tests. Added per-frame positions and separated modal, notice, fallback, and print presentation.
- The article-open print and notice layering defects were confirmed by source inspection; no failing browser test was run. Browser proof remains independent.

## Recall
### 2026-11-19T22:55:40+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-19T22:55:40+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Reader state, persistence, frame notice, modal article, fallback and print components, and focused reader tests.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Focused reader regressions pass. | `cd frontend && npx vitest run src/lib/reader/state.test.ts src/lib/reader/persistence.frame.test.ts src/lib/reader/frameContinuity.test.ts src/lib/reader/PrintEdition.render.test.ts src/lib/reader/reader.render.test.ts` | 5 files and 44 tests passed. | Real browser interaction, modal layering, and print rendering. |
| Svelte type checks pass. | `cd frontend && npm run check` | Zero errors and warnings. | Runtime browser behavior. |
| Size budgets pass. | `make check-sizes` | Zero problems. | Unrelated future concurrent edits. |
| Fast gate did not finish. | `make verify-fast` | Timed out after 120 seconds. | Full gate and remaining checks. |

## Blockers
- Independent browser proof remains outstanding.
- Fast verification timed out. Full verification was not run; it includes Docker and browser work beyond the requested focused checks.
- Article-open print and notice layering have source-level coverage only, not a failing browser regression.

## Terminal Status
- **Current state:** Implementation and focused checks complete; task remains in progress pending independent browser proof and gate.
- **Next action:** Run independent browser checks, then complete the full gate on the final revision.
- **PR:** none.
- **Merge commit:** none.

## Verification
- Focused Vitest, Svelte check, and size check passed. Fast gate timed out; full gate not run.
