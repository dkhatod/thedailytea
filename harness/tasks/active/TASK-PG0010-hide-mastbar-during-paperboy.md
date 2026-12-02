---
id: TASK-PG0010
title: "Hide mastbar during paperboy delivery"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Keep the mastbar hidden throughout the paperboy sequence and restore it after completion or skip.

## Non-goals

Do not redesign the animation, weather, or navigation.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The mastbar returns after the sequence completes, including after Skip.
- **Questions asked:** Owner confirmed hiding it for the entire sequence and restoring it afterwards.
- **Beyond the ask:** Protect keyboard focus, reduced motion, navigation away, and first paint. Depth fits; other types add scope to this routine visibility change.
- **Raw material:** Delivery scene lifecycle, root layout, shared weather stacking, and delivery browser tests.
- **Method and tools:** Use the existing delivery state and browser regression tests; do not add motion.
- **Independent proof:** Playwright checks hidden during playback and exit, restored on skip and normal completion, and reduced-motion behavior.
- **Rewritten ask:** Hide the mastbar throughout the paperboy delivery and restore it when done, without affecting navigation or accessibility; pass delivery browser tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reuse existing delivery lifecycle to hide the mastbar, preserving the shared weather owner.
2. Update delivery tests for playback, skip, natural completion, and reduced motion.
3. Run targeted browser tests and full verification. No module split is needed for this small change.

## Progress
- 2026-11-09: Owner approved hiding the mastbar until delivery completes.

## Recall
### 2026-11-09T03:29:00+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/+layout.svelte`
- `frontend/src/routes/home/delivery.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/delivery.e2e.ts --workers=2
  result: 16 passed
- kind: command_ran
  command: npm run check
  result: pass, 0 errors and 0 warnings
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0010 --status READY_FOR_REVIEW --full
  result: failed; backend test setup rejected quoted PostgreSQL URL
- kind: criterion_met
  criterion: Hide the mastbar during delivery and restore it on completion or skip.
  evidence: frontend/src/routes/home/delivery.e2e.ts

## Blockers
- Full gate stopped in backend test setup because the configured PostgreSQL URL contains literal quote characters and Pydantic rejects it.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked by the database URL configuration.
- **Next action:** Correct the local test database URL and rerun the full gate.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
