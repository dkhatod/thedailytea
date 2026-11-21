---
id: TASK-DK0427
title: "Trace exhibit refusal implementation boundary"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"
status: BLOCKED
subproject: "composition"
depends_on: [TASK-DK0426]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Trace the exhibit refusal across consumers and implement amendment 08 after review of the open dispatch and review-bundle design.

## Non-goals
Do not change the shared schema-version contract or preview shoot. Do not commit or overwrite other work.

## Definition
- **Assumptions and readings:** The owner approved the dedicated FlowError subtype and additive structured review-bundle cause. Amendment 08 defines the safe job reason. The existing worktree is shared and must stay intact.
- **Questions asked:** The owner approved preserving prose and adding a structured cause.
- **Beyond the ask:** Prove the real job consumer stores no partial edition and does not disclose article data.
- **Raw material:** Amendment 08, the engine, service, job, reader and review-station callers and their tests.
- **Method and tools:** Trace callers and doc triggers. Use TDD and focused consumer tests after design review.
- **Independent proof:** A real composed oversized exhibit reaches the job reason without an edition; ordinary flow failures retain their current code.
- **Rewritten ask:** Deliver the specific structured refusal through each consumer without changing unrelated contracts or work.

## Budget
- Implement the approved narrow change and stop on verification or seam blockers.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The job and reader identify the specific refusal; the review station records the cause.
- **Plausible failure:** A subtype reaches the service but the review bundle or job loses the code, or a partial edition is stored.
- **Falsifier:** Compose real oversized input through the job and inspect the reason and edition storage. Test the review bundle, reader and generic flow failure.

## Plan
1. Trace the current failure and its consumers; inspect doc triggers.
2. Use a dedicated FlowError subtype and add a structured cause without replacing prose.
3. Use TDD across engine, service, job, reader and review station; run focused checks.

## Progress
- 2026-11-19: Traced the generic FlowError mapping and the prose-only review-bundle refusal. Stopped at the explicitly unreviewed representation and dispatch decision.

## Recall
### 2026-11-19T22:00:17+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- backend/app/curated/flow/errors.py and exhibit.py
- backend/app/services/curated_compose.py and backend/app/curated/dev/review.py
- frontend/src/lib/paper/composeErrors.ts
- backend/tests/test_curated_compose_plans.py, test_worker_observability.py and test_curated_dev_review.py
- frontend/src/lib/paper/composeErrors.test.ts

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| A real oversized exhibit reaches the worker reason and rollback. | Focused worker test composes real facts with a long lead and invokes `_run_compose`. | Passed; reason is safe and rollback is awaited. | The mocked transaction does not prove database storage. |
| The service and station distinguish the refusal and preserve prose. | Focused compose and review tests. | Passed; generic flow remains generic. | No browser station rendering was tested. |
| The reader names the exhibit limit. | Vitest composeErrors test. | Six tests passed. | No browser rendering was tested. |

## Blockers
- The shared lint error was corrected; the exact full review gate has not been rerun on the final tree.
- The review-station fixture adapter now uses v2 inputs, and its backend suite passed 18 tests.
- A real database-backed compose test passed using a synthetic oversized exhibit and confirmed no edition was inserted. The separate worker test still mocks transaction and job persistence; a single end-to-end real database job test remains unproved.

## Terminal Status
- **Current state:** Implementation and focused tests complete; final full gate and real job-persistence proof remain open.
- **Next action:** Resolve the shared lint and schema fixture failures, run the full gate, and prove database persistence if available.
- **PR:** none.
- **Merge commit:** none.

## Verification
- Focused backend suite: 23 passed (including real exhibit service and worker path; transaction mocked).
- Final targeted backend regression: 3 passed.
- `cd frontend && npm run test:unit -- --run src/lib/paper/composeErrors.test.ts`: 6 passed.
- Targeted `uv run ruff check` on touched backend files: passed.
- `harness task update TASK-DK0427 --status READY_FOR_REVIEW --full`: failed twice at ruff; status not advanced.
