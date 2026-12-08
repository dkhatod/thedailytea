---
id: TASK-DK0142
title: "Review desk against approved mockup"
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

Compare the production Editor’s Desk against the approved mockup on desktop and mobile, correct clear visual mismatches, and document remaining differences.

## Non-goals

Do not redesign the approved mockup or change settings semantics.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Compare real interaction states, responsive layouts, and accessible controls, not only a static image.
- **Raw material:** Approved `docs/mockups/settings/paper-desk-study.html`, production settings, browser screenshots, and existing tests.
- **Method and tools:** Inspect both at matched viewport sizes with Chrome, compare styles and controls, and apply narrow changes.
- **Independent proof:** Browser screenshots, focused tests, and the full frontend verification gate.
- **Rewritten ask:** Review and align the production desk with the approved mockup while preserving behavior and accessibility.
- **Owner confirmation:** Copy the mockup's paper preview UI, left sidebar, right sidebar fonts/layout and colors. Keep real draft data. Replace the settings-gear dropdown with a personalized page setup surface in the visual language of delivery.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect mockup and production at matched viewport sizes.
2. Correct clear deviations and test them.
3. Review the result and run the full gate.

## Progress
- 2026-11-06: Owner requested a visual comparison and close alignment with the approved mockup.
- 2026-11-06: Compared desktop (1440×900), mobile (390×844), selected section, and delivery panel in Chrome against the approved HTML. Production differs in palette, selected and collapsed states, rail density, proof prominence, mobile delivery label, and delivery presentation. The mockup proof is illustrative; production proof uses actual draft data. The palette differs from shared product tokens and the mockup's centered modal differs from production's anchored popover. Alignment needs owner confirmation before changing those interaction and design-system boundaries.

## Recall
### 2026-11-06T15:28:54+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/paper-desk-study.html`
- Local screenshots: `/tmp/review-mock.png`, `/tmp/review-prod.png`, `/tmp/review-mock-mobile.png`, `/tmp/review-prod-mobile.png`, `/tmp/delivery-mock.png`, `/tmp/delivery-prod.png`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: criterion_met
  criterion: Compare production with the approved mockup at desktop and mobile sizes.
  evidence: Matched-viewport Chrome screenshots listed in Artifacts; also inspected the selected folio and delivery panel.
- kind: command_ran
  command: Chrome CDP screenshot at 1440x900 and 390x844
  result: Production and mockup differ; no production changes made in this review.

## Blockers
- None. The owner confirmed visual fidelity, a desk-specific palette, and a personalized page setup surface.

## Terminal Status
- **Current state:** Review complete; owner confirmed visual direction. Implementation and verification remain.
- **Next action:** Implement and verify the confirmed visual direction.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
