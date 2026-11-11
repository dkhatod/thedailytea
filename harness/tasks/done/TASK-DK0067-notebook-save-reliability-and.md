---
id: TASK-DK0067
title: "Notebook save reliability and remaining product acceptance"
owner: "Dhruv Khatod"
branch: ""
base: "4a674feb50ec77657d39ac161e36821a20bc2e07"
status: DONE
subproject: ""
depends_on: []
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal
Resolve the user's notebook “not saving” report with reproducible persistence proof. Reconcile the outstanding product-acceptance work carried from TASK-DK0061 without treating its completed structural refactor as proof of live save reliability. Propose bounded polish improvements for approval, not an unapproved redesign.

## Non-goals
No speculative save fix, broad rewrite, new dependencies, logging note content or secrets, production-data edits, schema/API seam changes without accepted ADRs, or implementation of unapproved visual redesigns. Do not silently fold historical study cleanup or local vault sync (TASK-DK0062) into this task.

## Definition
- **Beyond the ask:** Protect unsaved writing; distinguish actual persistence failures from inaccurate status feedback. Verify recovery, reload and note-switch behavior, not merely a green mocked API test.
- **Raw material:** User report while writing; current browser URL/environment and failed request metadata if available; actual editor/workspace save path, SvelteKit proxy and backend route/service/repository; TASK-DK0061 evidence and uncommitted Library/Tabs extraction. Do not collect note content or credentials.
- **Method and tools:** Luna performs bounded read-only root-cause reconnaissance; Terra implements only after diagnosis and an approved narrow fix. Use systematic debugging, failing regression proof and existing platform features. Sol owns task closure, acceptance and commits.
- **Independent proof:** Reproduce the failure or identify missing runtime evidence before changing code. Demonstrate correct save status and persistence after reload through the real API using synthetic content; test failure/recovery and note switching. Carry unresolved manual/study checks explicitly rather than claiming them passed.
- **Rewritten ask:** Investigate why writing reports not saving, repair the proven cause, close the completed Task 61 checkpoint with transparent carryover, and propose high-end, calm, cozy, optional and reversible notebook improvements grounded in reader/writer tasks.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Diagnose save failure end to end, including live-versus-study environment, authenticated proxy/API boundaries and save-state ownership. Ask for missing runtime evidence when necessary.
2. Approved: add failing proxy regressions for create/edit/delete/kept origin and trusted public host; apply the existing auth proxy forwarding pattern only to notebook mutations, leaving preferences on its existing helper. Verify hostile-origin rejection and genuine failure/recovery; use synthetic live account for save/reload proof. Preserve module boundaries and editor lifetimes.
3. Reconcile carryover: historical study failures/skips, live-account proof, Firefox/touch/IME/screen-reader acceptance. Retest only what is relevant; split independent projects rather than expanding this file indefinitely.
4. Present persona-led polish recommendations separately for approval: clear trustworthy save/recovery feedback, calm writing/reference hierarchy, accessible interactions and reversible personalization. No redesign implementation yet.

## Progress
- 2026-10-30: User approved narrow notebook proxy fix. Terra reproduced 403 origin_mismatch and applied trusted request-context public-host/browser-origin forwarding to note create, edit, delete and kept mutations; preferences already used the existing pattern. No backend enforcement changed.
- 2026-10-30: User confirmed `http://localhost:5173/notes` and reproduced: create a new note, enter title, begin editing body; inline message under title reads “Could not save. Your words are still here.” Terra is tracing this exact sequence against the live local runtime with synthetic data. Login details supplied in chat are intentionally excluded from task files, reports and logs.
- 2026-10-30: User reports “not saving” while writing and authorizes Luna/Terra review, closure of bloated TASK-DK0061 and a follow-up task. Structural extraction is recorded accepted in Task 61; notebook refactor files remain uncommitted. TASK-DK0065 full working-tree verification passed, but it does not establish live-account persistence.

## Recall
### 2026-10-30T00:47:41+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-30T00:47:41+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-10-30T00:47:41+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-30T00:56:42+00:00 auth: none

## Artifacts
- harness/tasks/done/TASK-DK0061-svelte-reader-notebook-navigation.md (closed checkpoint; fast review gate passed before archival)
- harness-local/scratch/notebook-modularity/
- harness-local/scratch/verification-workflow/terra-report.md

## Claims
- Sol reviewed the narrow header helper and proxy regression tests against the existing auth proxy forwarding policy; independently reran the four focused test files: 31 tests passed. `git diff --check` passed. Log: `harness-local/scratch/notebook-saving/sol-focused-tests.log`. Initial local log write failed because its directory did not exist; created the directory and reran successfully. Owner-account acceptance remains pending; no owner draft was accessed.
- Synthetic live account: create/title/body produced POST 201 and PATCH 200, Saved state and persisted body after reload; hostile-origin PATCH returned 403. An induced network failure retained the draft; subsequent editing recovered and both edits persisted after reload. Two-note switch and reopen after reload preserved synthetic content. No owner's draft/account was accessed.
- Proxy regression red: 10 failures and 1 pass on missing origin/host; green: 31 focused tests across four files. `make verify-fast` passed (694 Python passed, 6 skipped, 322 deselected; frontend check 0 errors/warnings). Full verification and user acceptance remain open.

## Blockers
- Owner's individual request was not inspected; reproduction used isolated synthetic accounts. Synthetic accounts and notes remain in the local database.
- Historical study failures/skips and manual accessibility/device checks are carried forward, not accepted as complete.

## Terminal Status
- **Current state:** READY_FOR_REVIEW; narrow save-reliability fix verified (focused regressions + real API persistence/recovery), `make verify-fast` green. Awaiting Sol/user review; no PR opened.
- **Next action:** Sol reviews the fix and evidence, preserves the owner's unsaved draft, and carries forward outstanding product acceptance and full verification.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none

## Verification
Focused save regression and real API persistence/recovery proof, relevant notebook browser coverage, make verify-fast for code review, complete verification on final revision before merge. Previous TASK-DK0065 full run is historical evidence, not proof of a future save fix.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
