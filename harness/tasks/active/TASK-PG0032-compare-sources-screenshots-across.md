---
id: TASK-PG0032
title: "Compare Sources screenshots across revisions"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Compare identical Sources fixtures in the committed and working-tree versions at three widths. Update baselines only if the sole change is the night masthead.

## Non-goals

Product code and existing user changes.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Prior commit means HEAD; current means the entire working tree. This is a focused comparison.
- **Questions asked:** none needed — one reasonable approach.
- **Beyond the ask:** Isolate fixture and browser conditions so unrelated changes cannot be mistaken for masthead changes.
- **Raw material:** Committed and working-tree source, rendered screenshots, and the existing fake API.
- **Method and tools:** Disposable copies, fixed fixture, isolated browser, visual and pixel comparison.
- **Independent proof:** Reproducible screenshots and pixel differences at each requested viewport.
- **Rewritten ask:** Compare both versions with the same fixture at 375, 768 and 1280 pixels; update baselines only if differences are limited to the night masthead.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Prepare disposable copies and a fixed fixture.
2. Capture and inspect both versions at each width.
3. Update baselines only if the stated condition is met; report evidence.

## Progress
- 2026-11-10: Captured both versions using one fake API and fixed browser state. Night changes extend beyond the masthead, so no baseline was updated.

## Recall
### 2026-11-10T23:53:44+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/sources-comparison/`: capture script and six PNG images.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: node harness-local/scratch/sources-comparison/capture.mjs
  result: pass; six images captured after client hydration and night preference settled
- kind: criterion_met
  criterion: Do not update baselines if other visual differences exist.
  evidence: Night background and content colors differ at all widths; a moon appears at 1280px.

## Blockers
- none

## Terminal Status
- **Current state:** Comparison complete; no baseline updates.
- **Next action:** Review screenshots.
- **PR:** none
- **Merge commit:** none

## Verification

Comparison script completed. No product or test changes were made.
