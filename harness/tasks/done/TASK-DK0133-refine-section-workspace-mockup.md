---
id: TASK-DK0133
title: "Refine section workspace mockup"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-11"
---

## Goal

Revise the interactive section workspace mockup to express the approved compact navigation, inline name editing, and input/output organization.

## Non-goals

Do not modify production Svelte or composition behavior; simulated data and save behavior remain local to the mockup.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Make name editing keyboard-accessible and keep it intact through other interactions; inspect responsive and reduced-motion behavior.
- **Raw material:** The existing proofing-table mockup and owner's approved section workspace discussion.
- **Method and tools:** Apply the Apple, Emil, frontend-design and simplicity skills; revise the self-contained prototype and exercise it in a browser.
- **Independent proof:** Automated interaction checks plus visual desktop and mobile inspection.
- **Rewritten ask:** Make the section list header become an editable section workspace header, group source and lookback as inputs and blocks and length as output, and use appropriate compact dropdowns.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Record approved direction and inspect the existing mockup.
2. Revise the interactive section header and group controls without changing production behavior.
3. Check editing, navigation, selection, keyboard and responsive layout; gate and request owner review.

## Progress
- 2026-11-04: Owner approved the compact section header, editable title, semantic groups and selective dropdowns. Updated the mockup and visually inspected desktop and mobile.

## Recall
### 2026-11-04T22:47:07+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/proofing-table.html`
- `/tmp/tdt-dk133-test.cjs` (local browser-check script)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/proofing-table.html
- kind: command_ran
  command: node /tmp/tdt-dk133-test.cjs
  result: pass; navigation, name persistence, preview, grouping, selects and mobile overflow
- kind: command_ran
  command: Playwright browser interaction checks at 320px with reduced motion
  result: pass; block creation and focus, tag selection, blank name fallback, no horizontal overflow or page errors

## Blockers
- none

## Terminal Status
- **Current state:** Interactive mockup revised and browser-checked; gate pending.
- **Next action:** Gate and request owner review before production implementation.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
