---
id: TASK-DK0134
title: "Clarify mockup grouping and icons"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-05"
updated: "2026-11-11"
---

## Goal

Clarify the interactive proofing-table mockup's control grouping and integrate edition-wide settings in a compact anchored popover.

## Non-goals

No production Svelte, scheduling, data or composition behavior changes; all data remains simulated.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve discoverability and accessible names for icon controls; test anchored controls and narrow screens.
- **Raw material:** Owner screenshot, existing proofing-table mockup and approved anchored popover discussion.
- **Method and tools:** Use subtle work-area surfaces, restrained icons and a native popover for edition controls; inspect and exercise browser interactions.
- **Independent proof:** Browser tests, desktop and mobile inspection and owner review.
- **Rewritten ask:** Remove the pencil, simplify add block to a labeled plus, make input/output group boundaries clearer and combine delivery and page setup in one navbar popover.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect owner screenshot and confirm combined edition-control interaction.
2. Revise mockup grouping, header icons and edition settings popover.
3. Verify editing, settings, focus, responsive behavior and project gate.

## Progress
- 2026-11-05: Owner chose an anchored popover combining schedule and page settings. Screenshot showed faint section hierarchy and an isolated source card.

## Recall
### 2026-11-05T03:00:22+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/proofing-table.html`
- `/tmp/tdt-dk134-test.cjs` (local browser test)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/proofing-table.html
- kind: command_ran
  command: node /tmp/tdt-dk134-test.cjs
  result: pass; grouping, accessible add action, edition settings, delivery, paper size, escape and mobile overflow
- kind: command_ran
  command: additional Playwright interaction checks at 320px
  result: pass; title and tag flows, popover persistence and focus, no overflow

## Blockers
- none

## Terminal Status
- **Current state:** Interactive mockup revised and browser checked; gate pending.
- **Next action:** Gate and request owner review before production changes.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
