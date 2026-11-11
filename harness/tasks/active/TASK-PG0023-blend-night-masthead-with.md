---
id: TASK-PG0023
title: "Blend night masthead with background"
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

Remove the night masthead panel so the shared backdrop is continuous, preserving night ink and the day appearance.

## Non-goals

No changes to daytime layout or unrelated page styling.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The masthead should be transparent over the existing shared night background on all shared routes.
- **Questions asked:** Owner approved removing the night-only gradient rather than matching separate gradients.
- **Beyond the ask:** Check real scroll behavior and responsive sizes rather than only the CSS declaration. This is a focused visual correction.
- **Raw material:** Shared masthead, layout, backdrop, and before screenshots.
- **Method and tools:** Inspect computed styles and capture browser screenshots at all requested widths and scroll states.
- **Independent proof:** Browser regression checks plus before and after screenshots.
- **Rewritten ask:** Remove the masthead panel without changing day mode, preserve specified night colors, and verify the shared routes and scroll states.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Capture the existing appearance and identify all background layers.
2. Remove the night panel and preserve specified text and rule colors.
3. Check shared routes at three widths and capture after images.

## Progress
- 2026-11-09: Owner approved removing the night gradient; before screenshots captured.

## Recall
### 2026-11-09T18:13:03+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Before and after captures: harness-local/scratch/masthead-before/ and harness-local/scratch/masthead-after/.
- Browser regression: frontend/src/routes/home/masthead-capture.e2e.ts.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/masthead-capture.e2e.ts --workers=1
  result: pass, 24 day/night route and width cases with normal and scrolled states
- kind: command_ran
  command: npm run check
  result: pass, zero errors or warnings
- kind: command_ran
  command: npx @sveltejs/mcp svelte-autofixer ./src/lib/layout/Mastbar.svelte
  result: pass, no issues

## Blockers
- After screenshots show the moon behind the dateline, which can reduce text contrast; further adjustment requires a visual choice.
- Full repository gate not run; previously blocked by the configured PostgreSQL URL.

## Terminal Status
- **Current state:** Night panel removed and targeted checks pass; contrast caveat remains.
- **Next action:** Review moon overlap and resolve the PostgreSQL environment before the full gate.
- **PR:**
- **Merge commit:**

## Verification

Targeted browser and Svelte checks are recorded in Claims. Full gate not run.
