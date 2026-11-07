---
id: TASK-DK0166
title: "Make the note draft and the prepare stage total"
owner: "Dhruv Khatod"
branch: ""
base: "0c3ea9af7f69a51b6c846eb7f7df79c895371990"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # Note queue work may proceed independently of composition.
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Preserve note intent and display correct results when reads and writes overlap.
Reproduce defects before changing behavior and test them at the store and queue boundaries.

Correction: the earlier claim that failed onboarding jobs show "Composing the page" was not established. `sceneFor` excludes failed and dead jobs; the route sends them to the retry page. Existing tests cover that boundary. Do not change that flow without a reachable repro.

## Non-goals

- The jobs table, its state CHECK and `claim_next`/`finish_job`/`reap`
  consistency → TASK-DK0167.
- The notebook's overlay set (`paletteOpen`, `contextMenu`, `popOut`, `wiki`,
  `referenceTrail`) → TASK-DK0168.
- The reader's transient-motion fields and `SourceManager`'s per-row flags →
  TASK-DK0168.
- `pendingSet.ts` intend/settle logic is correct and stays unchanged (ADR-0031).
- No new API route, no schema change, no new `job` field.

## Definition

Owner decisions: three tasks by subproject; reader refactor included in TASK-DK0168. The owner subsequently approved starting the note queue in the current worktree before TASK-DK0164 lands. For failed deletion, use a browser outbox for known IDs, scoped by account; block with an explanation if storage or identity is unavailable. The owner accepted the unresolved in-flight-create and cleared-browser-storage limitations. Do not expand into backend idempotency without a new decision.

- **Beyond the ask:** test the queue's documented rules against overlapping reads, writes, failures, and retries. Prefer the smallest state representation that makes demonstrated invariants clear; do not prescribe a union before reviewing its trade-offs.
- **Raw material:** the `syncQueue.ts` header rules 1–6 and ADR-0025; the real
  repro (type in a note → force a rehydrate → note gone, no error shown);
  `frontend/src/lib/notes/store.svelte.ts` (`load` and `adopt`) as the two rehydrate callers; `frontend/src/routes/onboarding/+page.server.ts` and `sceneFor` for verifying the previously suspected onboarding defect.
- **Method and tools:** reproduce races in Vitest at store and queue boundaries, review callers, run svelte-check and the frontend suite, then run the required full gate when shared-worktree conditions permit.
- **Independent proof:** each regression fails before its fix and passes after; the existing frontend tests pass; final gate results identify any unrelated failures.
- **Rewritten ask:** preserve note intent under concurrent reads and writes, explain the state and ordering rules, and fix only independently verified defects. Do not change onboarding behavior without a reachable reproduction.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

Provisional. The owner approved starting the note queue in the current worktree while composition work continues. Preserve unrelated changes; reassess the onboarding scope before changing it.

1. Reproduce note hydration races before fixing them; test through the store and queue.
2. Review the queue for further reachable violations of its documented rules, and choose any state refactor on evidence.
3. Verify frontend behavior and record limitations of the shared worktree. Run the required full gate when appropriate.
4. Leave onboarding unchanged unless its caller path demonstrates a defect.

## Progress
- Owner approved working on the note queue in the current worktree before DK0164 lands, without changing composition.
- Reproduced draft loss when a load finishes during an in-flight create, after a local edit. Added a consuming-store regression; it failed before the change.
- Hydration now retains pending drafts and edits, hides queued or in-flight removals, and keeps existing keys. The old queue test explicitly expected local draft loss and was updated to assert preservation.
- A second regression exposed stale reads that finish after a write settles. The owner selected a read-start snapshot merge over discarding and reloading. The merge retains changes made during the read and keeps unrelated server notes. Tests cover completed creates, edits and removals.
- Further regressions found deletion of a note that gains an ID during a read, and older load responses overwriting newer ones. Active reads now track removals, and the store rejects superseded responses.
- Corrected the onboarding claim: failed/dead jobs bypass `workFor` in the actual scene and go to the retry page.
- Reproduced a failed cleanup after an in-flight create is cancelled. The delete stays queued for the next explicit flush.
- Added a browser deletion outbox for known IDs: one account-scoped key per note, persist before delete, retry on notebook mount, acknowledge 404, and show a retry message. A deletion is blocked when account identity or storage is unavailable. Tests cover account isolation, persistence, blocked writes, retry, and 404.
- Added browser tests for blocked storage, retry after reload, account switching, and identity becoming available after startup. A SvelteKit owner check uses the same captured session as the delete, so an old tab cannot acknowledge another account's 404. Browser storage clearing and a create that resolves after the browser closes remain outside the guarantee.
- The notebook suite initially found an unrelated-looking navigation timeout caused by the new automatic identity retry on a 503. Removed automatic retry; recovery now follows identity becoming available after an explicit retry. The complete notebook suite subsequently passed.
- Reviewed the queue transitions, outbox, account check, and their callers. Ran the full gate; it stopped on four Pyrefly errors in concurrent composition files. Ran the frontend check and complete frontend test suite independently.

## Recall
### 2026-11-07T19:18:38+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T19:18:38+00:00 onboarding: INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/notes/store.test.ts src/lib/notes/syncQueue.test.ts
  result: pass (27 tests, before the last cancellation bookkeeping change; covered again by the full frontend suite)
- kind: command_ran
  command: cd frontend && npx vitest run
  result: pass (118 files, 1156 tests)
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook/deletion-recovery.e2e.ts --workers=1
  result: pass (2 tests at that revision; superseded by the complete notebook suite)
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook/basics.e2e.ts --workers=1
  result: pass (4 tests)
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook --workers=2
  result: pass (139 tests)
- kind: command_ran
  command: cd frontend && npx svelte-check --tsconfig ./tsconfig.json
  result: pass (0 errors, 0 warnings)

- kind: command_ran
  command: make verify-full
  result: failed at Pyrefly on four type errors in backend/app/composition/recovery.py and backend/app/services/compose.py; frontend gate steps did not run
- kind: command_ran
  command: cd frontend && npm run check && npm run test
  result: pass (1156 unit tests, 466 browser tests; Svelte check passed)

- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0166 --status READY_FOR_REVIEW --full
  result: failed at Ruff on three errors in the unrelated untracked backend/tests/test_migration_graph.py; task status did not change

## Blockers
- The latest full gate stopped at Ruff on three errors in the concurrent backend migration-graph test. The previous full gate stopped at Pyrefly in composition work; frontend checks passed independently.
- The outbox cannot recover a server ID never received before the browser closes, and browser storage can be cleared. Those limits were explained to and accepted by the owner.

## Terminal Status
- **Current state:** Notebook review and independent frontend verification are complete. The task remains in progress because the required full gate failed on unrelated composition work.
- **Next action:** rerun the full gate after the unrelated backend lint errors are resolved, then move the task to review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
