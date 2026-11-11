---
id: TASK-DK0148
title: "Match paper proof to folio study"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Bring the paper settings workspace closer to the approved folio study, focusing on the most visible remaining differences.

## Non-goals

Do not replace the real draft proof with static mock content, remove settings, or change composition semantics.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Retain accessible, responsive controls and a truthful draft proof.
- **Raw material:** Approved folio study, live settings source and matching viewport screenshots.
- **Method and tools:** Compare study and live desk, prioritize the most visible differences, implement focused changes, and inspect desktop and mobile.
- **Independent proof:** Focused tests, browser comparison, Svelte diagnostics, and the full verification gate.
- **Rewritten ask:** Continue matching the study without replacing real proof data or dropping settings.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compare the study with the live desk and identify viable changes.
2. Implement and test the highest-impact fidelity improvements.
3. Inspect desktop and mobile and run the full gate.

## Progress
- Owner asked to continue matching the mockup; the earlier agreement preserves real draft proof and all settings.
- Compared prior matching viewport captures: the study uses an illustrative page, while the live proof renders composer geometry. The proof toolbar also had extra coverage text and a full-width rule.
- Moved the coverage text beneath the real proof and removed the toolbar rule, preserving the view switch and status.
- The first full gate passed, then live tablet review exposed an implicit second column at 756px. Limited the folio column rule to the 900px two-column breakpoint. Added browser regression tests; focused browser tests: 15 passed. Svelte autofixer: no issues.
- Final revision: `TDT_WORKERS=3 make verify-full` passed with 446 Playwright tests. Docker boot and OpenAPI drift are delegated to CI by the gate.

## Recall
### 2026-11-06T18:46:54+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T18:46:54+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T18:46:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T18:46:54+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/routes/papers/settings.fidelity.e2e.ts`
- Focused test output: `/tmp/dk148-focused2.log`
- Full gate output: `/tmp/dk148-full-final.log`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: TDT_WORKERS=1 npx playwright test src/routes/papers/settings.fidelity.e2e.ts src/routes/papers/settings.workspace.e2e.ts
  result: 15 passed
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass (446 Playwright tests; Docker boot and OpenAPI drift delegated to CI)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; full gate passed on final code revision.
- **Next action:** Continue the broader visual review in TASK-DK0146. The real proof still differs from the study's illustration.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
