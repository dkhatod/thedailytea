---
id: TASK-PG0026
title: "Align Home greeting with night appearance"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Home says Good evening in night appearance and retains the existing hour-based greeting in day appearance.

## Non-goals

Other Home copy, appearance settings, and other surfaces.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Night means the resolved appearance, including automatic night; day retains current hour boundaries.
- **Questions asked:** Owner confirmed Good evening at night and existing day behavior.
- **Beyond the ask:** Check live appearance changes and accessible rendered heading; this is a routine focused copy fix.
- **Raw material:** Home component, appearance owner, existing greeting tests and browser behavior.
- **Method and tools:** Reproduce with a fixed clock and Playwright, then make a narrow change.
- **Independent proof:** Browser regression test and frontend verification.
- **Rewritten ask:** Align Home greeting with resolved night appearance while preserving day behavior; prove switching and clock behavior in a browser.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add a deterministic browser regression.
2. Align greeting to resolved body appearance.
3. Run focused and required checks.

## Progress
- 2026-11-09: Owner confirmed the night greeting and day behavior.

## Recall
### 2026-11-09T18:38:14+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/home/+page.svelte`
- `frontend/src/routes/home/covers.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/covers.e2e.ts --grep greeting --workers=1
  result: pass, 2 tests
- kind: command_ran
  command: npm run check
  result: pass, no diagnostics
- kind: command_ran
  command: make verify-full
  result: failed in backend setup due to a quoted test database URL

## Blockers
- Full verification cannot pass while the configured test database URL contains literal quotes.

## Terminal Status
- **Current state:** Blocked on full verification; focused tests pass.
- **Next action:** Correct the test database configuration and rerun make verify-full.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
