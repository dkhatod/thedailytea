---
id: TASK-DK0435
title: "Implement approved responsive phone reader"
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
Implement the approved responsive phone reader while preserving reading continuity and A4 printing.

## Non-goals
Do not remove V1 support, change composition, overwrite user artifacts, or commit.

## Definition
- **Assumptions and readings:** The owner approved TASK-DK0432/0433 and specifies the breakpoint and recovery policy. Use host width and preserve unambiguous story identity.
- **Questions asked:** None needed. The owner resolved the visible choices.
- **Beyond the ask:** Prevent silent position loss and stale asynchronous results across edition changes.
- **Raw material:** Reader consumers, frame contracts, tests, and the approved tasks.
- **Method and tools:** Trace callers, write failing focused tests, implement minimal state ownership, and run targeted checks.
- **Independent proof:** Tests exercise request ordering, mapping, fallback, print and recovery; browser proof remains separate.
- **Rewritten ask:** Deliver an accessible responsive reader with safe continuity, recovery, and independent A4 print.

## Budget
- Focus on the reader and proportional verification.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The production reader keeps its place on viewport changes.
- **Plausible failure:** A stale response, ambiguous story, or wrong print frame silently loses context.
- **Falsifier:** Exercise transitions and failure cases with targeted tests and verify real rendering independently.

## Plan
1. Trace reader state, host, plan contracts, print, callers, and tests.
2. Add failing targeted tests, then implement frame loading, safe mapping, recovery, and independent A4 print.
3. Run targeted checks and the appropriate gate; report browser evidence gaps.

## Progress
- Implemented frame selection, conservative identity mapping, explicit recovery, independent A4 printing, and request invalidation. Keyed the route by edition.
- Focused tests and Svelte checks pass. Real browser evidence is not yet collected.
- The full gate is blocked by three Pyrefly errors in pre-existing untracked backend/tests/test_curated_v2_cutover.py. The fast gate failed twice at that step.

## Recall
### 2026-11-19T22:42:15+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-19T22:42:15+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Reader frame selection and continuity implementation; targeted tests in frontend/src/lib/reader.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Reader state selects phone and guards failure and ordering cases. | `cd frontend && npx vitest run src/lib/reader/PrintEdition.render.test.ts src/lib/reader/state.test.ts src/lib/reader/frameContinuity.test.ts src/lib/reader/reader.render.test.ts` | 35 tests pass. | Browser navigation, gesture and real API behavior. |
| Svelte and TypeScript checks pass. | `cd frontend && npm run check` | Zero errors and warnings. | Browser rendering and print output. |
| Repository fast gate cannot complete on the current dirty tree. | `make verify-fast` | Failed twice at Pyrefly in pre-existing untracked backend/tests/test_curated_v2_cutover.py. | Remaining fast and full gate checks. |

## Blockers
- Full verification remains blocked by unrelated existing backend type errors. Do not change that dirty file as part of this task.
- Isolated browser proof and the Svelte MCP autofixer remain outstanding; the MCP CLI is not installed locally.

## Terminal Status
- **Current state:** Implementation present; not ready for review pending independent browser evidence and the full gate.
- **Next action:** Resolve the unrelated gate errors with their owner, then run isolated browser and full verification.
- **PR:** none.
- **Merge commit:** none.

## Verification
- Targeted Vitest: 35 passed. Svelte check: clean. `make verify-fast`: failed twice on unrelated dirty backend Pyrefly errors. Full gate not run.
