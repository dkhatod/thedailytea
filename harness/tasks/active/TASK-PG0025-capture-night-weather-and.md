---
id: TASK-PG0025
title: "Capture night weather and delivery screenshots"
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

Prepare a repeatable capture and visually inspect the current night Home and delivery states. After coordination, capture and inspect all 21 requested screenshots in one folder.

## Non-goals

Do not modify product code or overwrite another agent's work.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Capture nine desktop Home, three mobile Home, and nine desktop delivery states; use existing matrix viewport heights and freeze delivery at 2000 ms.
- **Questions asked:** None needed — the owner specified the approach and requested a coordinated final capture.
- **Beyond the ask:** Make screenshots reproducible and ensure each shows the intended state.
- **Raw material:** Current app and existing weather fixtures and delivery matrix.
- **Method and tools:** Playwright mocks and state assertions; visually inspect each image.
- **Independent proof:** Named Playwright cases assert time and weather and produce the expected image files.
- **Rewritten ask:** Capture and personally inspect 21 reproducible night-state screenshots without modifying product code, after coordination. This is routine browser verification.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Prepare a repeatable capture using existing fixtures.
2. Run and inspect preliminary visuals.
3. Wait for coordination; capture and inspect all final images.

## Progress
- 2026-11-09: Prepared the capture and inspected three preliminary images.
- 2026-11-09: Captured and personally inspected all 21 images after the moon change, before the greeting fix.
- 2026-11-09: Regenerated and inspected all 21 images after the greeting, moon, snowbank, and delivery adjustments.

## Recall
### 2026-11-09T18:28:09+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Capture helper preserved locally at `harness-local/scratch/night-capture.e2e.ts`; it previously lived at `frontend/src/routes/home/night-capture.e2e.ts`.
- Preliminary images: `harness-local/scratch/night-capture-preliminary/`.
- Earlier 21-image set: `harness-local/scratch/night-capture-current/`.
- Final 21-image set: `harness-local/scratch/night-capture-final/`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/night-capture.e2e.ts --workers=1 --reporter=line --grep 'home clear 1280|home rain 375|delivery clear 1280'
  result: pass; three preliminary screenshots inspected.
- kind: command_ran
  command: NIGHT_CAPTURE_DIR=night-capture-current npx playwright test src/routes/home/night-capture.e2e.ts --workers=1 --reporter=line
  result: pass; 21 Chromium cases; inspected all 21 images.
- kind: command_ran
  command: NIGHT_CAPTURE_DIR=night-capture-final npx playwright test src/routes/home/night-capture.e2e.ts --workers=1 --reporter=line
  result: pass; 21 Chromium cases; inspected all 21 final images.

## Blockers
- A full review gate has not been run; the shared working tree includes other agents' changes.

## Terminal Status
- **Current state:** All 21 final captures passed and were inspected.
- **Next action:** Review the images and observations; full review gate remains pending.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
