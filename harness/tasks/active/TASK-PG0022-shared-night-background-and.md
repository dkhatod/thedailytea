---
id: TASK-PG0022
title: "Shared night background and contrast"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Make exposed shared night ground and masthead legible across routes, preserving dark ink on cream surfaces.

## Non-goals

Home, weather backdrop, standalone reader and notebook surfaces.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Apply night to exposed shell across routes, not standalone cream surfaces.
- **Questions asked:** Owner confirmed all pages after sunset and preserving reader and notebook surfaces.
- **Beyond the ask:** Maintain contrast in weather states and keyboard focus without altering day.
- **Raw material:** Shared layout, masthead, route CSS and existing browser fixtures.
- **Method and tools:** Scoped CSS, Svelte diagnostics and focused browser tests.
- **Independent proof:** Browser assertions for computed colors, surfaces and routes.
- **Rewritten ask:** Fix shared night shell and exposed page ink with targeted verification, leaving Home and backdrop to their owner.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Set opaque shared night ground and masthead ink.
2. Adjust Archive and Sources exposed ink while retaining cream surfaces.
3. Run targeted browser checks and report gaps.

## Progress
- Applied the shared night ground and route-specific text styles; the recorded focused checks passed.

## Recall
### 2026-11-09T15:44:37+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Shared layout, masthead, Archive and Sources styles; shared-night browser test.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npm run check
  result: pass
- kind: command_ran
  command: npx playwright test src/routes/home/shared-night.e2e.ts --workers=1
  result: 4 passed

## Blockers
- Full review gate failed in backend tests: the configured PostgreSQL URL includes literal quotes, which Pydantic rejects.
- Weather artwork is owned by another agent; standalone surfaces may cover the shared ground by design.

## Terminal Status
- **Current state:** Targeted checks passed; full review gate failed in backend environment setup.
- **Next action:** Correct the test database URL and run the full gate on the integrated final revision.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
