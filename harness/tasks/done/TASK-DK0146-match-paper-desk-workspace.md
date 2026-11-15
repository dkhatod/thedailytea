---
id: TASK-DK0146
title: "Match paper desk workspace to folio mockup"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-06"
---

## Goal

Match the paper settings workspace and sidebars to the approved folio study as closely as functional, responsive UI permits.

## Non-goals

Do not replace the real paper proof with static mock content or remove existing settings.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve accessible interaction, responsive behavior, and real data while matching the visual design.
- **Raw material:** `docs/mockups/settings/paper-desk-folio-study.html`, live settings components, and browser output.
- **Method and tools:** Compare study and live views; adapt workspace styles and controls; check desktop and mobile.
- **Independent proof:** Focused browser tests, visual comparison, and `make verify-full`.
- **Rewritten ask:** Match the study's workspace and sidebars, retaining and restyling settings absent from the study; preserve the real paper proof.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compare study and production workspace and identify concrete differences.
2. Implement cohesive fidelity changes without removing capabilities.
3. Verify interactions and responsive views, document remaining differences, and run the full gate.

## Progress
- Owner confirmed: keep existing settings not shown in the mockup and restyle them to fit; use the real proof.
- Initial comparison of prior captures: the live folio differs in title typography, block-row illustrations, field ordering, and save-bar treatment. The live section title and arbitrary page length are capabilities to integrate, not remove.
- Matched the folio paper, Newsreader typography, illustrated block rows, compact rail, and labelled toolbar actions. Compared desktop screenshots and inspected mobile. Focused browser run: 43 passed.
- First full gate failed two palette checks. Moved study colors into scoped desk tokens and updated the final-study palette assertion; all five focused design-system tests now pass.
- Full-gate retry: 443 browser tests passed; one drag test failed because its title selector includes the new compact summary. Stopped per retry-once policy.

## Recall
### 2026-11-06T18:03:03+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T18:07:54+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T18:07:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T18:07:54+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: TDT_WORKERS=3 npx playwright test (six targeted paper settings files)
  result: 43 passed
- kind: criterion_met
  criterion: Preserve existing settings and the real paper proof.
  evidence: Focused settings, save, page setup, and no-JavaScript browser tests.

## Blockers
- Drag-test blocker resolved in TASK-DK0147; full gate passed on the final code revision. Visual parity with the illustrative proof remains limited by real draft data and geometry.

## Terminal Status
- **Current state:** IN_PROGRESS; drag-test blocker resolved and full gate passed in TASK-DK0147. The real proof does not reproduce the study's illustrative content and geometry.
- **Next action:** Review remaining workspace and sidebar differences against the study.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
