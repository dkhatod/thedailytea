---
id: TASK-DK0135
title: "Simplify source and composition mockup"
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

Simplify the prototype's source assignment and put source inspection into tag counts, with composition-local add and reorder controls.

## Non-goals

Do not change production preview, Svelte, data, source assignment or composition behavior. The mockup remains simulated.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve deduplicated eligibility count, make tag counts inspectable without changing selection, and retain keyboard and touch reorder alternatives.
- **Raw material:** Owner screenshot, proofing-table prototype, and current real preview and look picker.
- **Method and tools:** Revise the self-contained interactive mockup, use native drag and existing reorder buttons, and browser-test picker and ordering behavior.
- **Independent proof:** Browser interaction checks and desktop/mobile visual inspection; distinguish per-tag counts from deduplicated total.
- **Rewritten ask:** Reduce redundant source text, show each tag's sources by clicking its count, move the plus into composition, and enable dragging without removing accessible reorder controls.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect screenshot and check the current real preview and look picker.
2. Revise the simulated source and composition interactions.
3. Test tag inspection, selection preservation, drag, keyboard and touch alternatives, and responsive layout.

## Progress
- 2026-11-05: Owner requested source inspection from tag counts, a composition-local plus and draggable blocks. Current production already has a real composed preview and visual look picker.

## Recall
### 2026-11-05T03:24:35+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/proofing-table.html`
- `/tmp/tdt-dk135-test.cjs` (local browser test)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/proofing-table.html
- kind: command_ran
  command: node /tmp/tdt-dk135-test.cjs
  result: pass; tag inspection, selection, composition add, desktop drag, reorder buttons and mobile overflow
- kind: command_ran
  command: additional Playwright checks at 390px
  result: pass; tag search and selection preservation, pagination, all sources and open block after reorder

## Blockers
- none

## Terminal Status
- **Current state:** Interactive mockup revised and browser-checked; gate pending.
- **Next action:** Gate and request owner feedback before production work.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
