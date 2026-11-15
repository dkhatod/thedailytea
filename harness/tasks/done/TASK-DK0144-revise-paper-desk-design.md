---
id: TASK-DK0144
title: "Revise paper desk design study"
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

Create a reviewable interactive study refining the approved paper settings mockup with concise copy, tags-first source autocomplete, compact block tiles, anchored header panels, and section drag handles with accessible action menus.

## Non-goals

Do not modify production behavior, implement search, or replace real composer previews with fictional content.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Demonstrate correct empty selection semantics and accessible, usable panel and picker states on mobile.
- **Raw material:** Approved desk study, current settings controls and source-selection semantics, owner feedback and decisions.
- **Method and tools:** Refine the existing static interactive study; inspect desktop and mobile in a browser; use restrained editorial UI and concise copy.
- **Independent proof:** Browser interaction and viewport checks plus the docs gate; owner reviews the actual study.
- **Rewritten ask:** Make a reviewable mockup matching the approved desk while unifying tags and added sources, showing block layouts as expandable typesetter tiles, placing delivery and page setup in anchored panels, and moving reset to page setup.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect the approved study, source semantics, and existing interactions.
2. Create a revised study without disturbing the approved original.
3. Test interactions and desktop/mobile rendering; record evidence.

## Progress
- 2026-11-06: Owner chose typesetter tiles, reset in page setup, and anchored delivery/page setup panels. For the section rail, owner chose a drag handle and an actions menu with keyboard alternatives.
- 2026-11-06: Created an independent interactive study from the approved mockup. Checked desktop and 390px mobile in an isolated browser, including panel switching, Escape, source autocomplete, section-specific selections, and block disclosure.
- 2026-11-06: Added rail handles and action menus; unified folio fields and tiles with shared fine rules, paper, type, and red selection marks. Checked real mouse drag, menu reorder, removal, discard, and mobile viewport.

## Recall
### 2026-11-06T16:28:44+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/paper-desk-folio-study.html`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/paper-desk-folio-study.html
- kind: criterion_met
  criterion: Study presents tags above source autocomplete, compact block tiles, and anchored delivery/page controls.
  evidence: Browser inspection at 1440px and 390px; checked autocomplete, panel switching and dismissal, section-specific example choices, block disclosure, rail drag, move menu, removal, and discard.
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0144 --status READY_FOR_REVIEW --full
  result: Failed (exit 2); 403 Playwright cases passed, but existing production settings browser cases failed. The harness refused READY_FOR_REVIEW.

## Blockers
- The full gate failed on existing production settings browser cases. The owner requested production implementation in TASK-DK0145; do not claim this study passed the shared gate.

## Terminal Status
- **Current state:** Owner likes the study and requested direct production implementation. The full gate failed in the existing production browser suite.
- **Next action:** Resolve production interactions and browser regressions under TASK-DK0145; repeat the full gate on that final revision.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
