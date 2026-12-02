---
id: TASK-PG0011
title: "Synchronize mastbar delivery reveal"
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

Reveal the mastbar alongside Home during the delivery fade, without displaying it during the paperboy scene.

## Non-goals

Do not alter delivery timing, weather, or reduced-motion behavior.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The observed delay occurs after the paperboy scene, not on normal Home navigation.
- **Questions asked:** Owner confirmed the delay and approved showing the mastbar during the delivery fade.
- **Beyond the ask:** Keep keyboard access blocked while the modal is active and ensure skip and natural endings have the same timing. Depth fits; this routine timing fix does not need more scope.
- **Raw material:** Delivery scene state, CSS fade, mastbar stacking and existing browser tests.
- **Method and tools:** Reproduce in Playwright, synchronize mastbar opacity with existing fade, and validate reduced motion and navigation.
- **Independent proof:** Browser test shows mastbar starts revealing when fade starts instead of after 700 ms.
- **Rewritten ask:** Reveal mastbar with Home during the paperboy fade while maintaining hidden playback and modal focus; pass delivery browser tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce delayed reveal using the actual delivery test.
2. Coordinate mastbar opacity with the existing fade without changing lifecycle ownership.
3. Run targeted browser tests and full gate. This is a small existing-layout edit; no split is needed.

## Progress
- 2026-11-09: Owner confirmed the delay and approved a synchronized fade.

## Recall
### 2026-11-09T03:42:51+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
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
  result: pass; no errors or warnings
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0011 --status READY_FOR_REVIEW --full
  result: failed; backend test setup rejected quoted PostgreSQL URL
- kind: criterion_met
  criterion: Mastbar reveals alongside Home during the delivery fade.
  evidence: frontend/src/routes/home/delivery.e2e.ts

## Blockers
- Full gate stopped in backend test setup because the configured PostgreSQL URL contains literal quote characters and Pydantic rejects it.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked by the local database URL.
- **Next action:** Correct the local test database URL and rerun the full gate.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
