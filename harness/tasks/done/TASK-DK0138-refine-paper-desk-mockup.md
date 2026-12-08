---
id: TASK-DK0138
title: "Refine paper desk mockup to match settings"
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

Refine the standalone editor's desk mockup with an expandable folio and paperboy delivery, informed by actual settings and existing home artwork.

## Non-goals

Do not alter production Svelte or backend behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve real tag and pinned-source semantics, and distinguish illustrative actions from production behavior.
- **Raw material:** SettingsSurface.svelte, PaperOutline.svelte, DeliveryScene.svelte, existing mockup and approved owner direction.
- **Method and tools:** Refine the standalone HTML with a plus control, paperboy bag and character, expandable folio, richer typography and spacing.
- **Independent proof:** Isolated browser checks of the interactions and narrow/wide layouts; project verification gate.
- **Rewritten ask:** Explore the annotated-edition direction in the mockup, retaining actual Paper settings vocabulary and behavior and adapting the homepage paperboy.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect Svelte settings and the homepage delivery artwork.
2. Refine the mockup and simulate the key controls without changing production.
3. Verify browser behavior and record gate evidence.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-06T08:28:15+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/paper-desk-study.html`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/paper-desk-study.html
- kind: command_ran
  command: isolated headless Chrome CDP interaction and viewport checks
  result: expanded folio, delivery panel, source search and tag editing worked; no horizontal overflow at 390px or 1440px; console empty.
- kind: command_ran
  command: npx --no-install @sveltejs/mcp svelte-autofixer ./src/lib/settings/SettingsSurface.svelte
  result: exited 0 with suggestions for the pre-existing component; no Svelte code changed.
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0138 --status READY_FOR_REVIEW --full
  result: failed during Ruff with 130 errors including pre-existing untracked skill files.

## Blockers
- Full gate stops at Ruff on 130 errors including the pre-existing untracked blank-page skill script. Unrelated files were left untouched.

## Terminal Status
- **Current state:** Mockup refined and browser checked; full gate blocked by unrelated Ruff errors.
- **Next action:** Review the design with the owner and rerun the gate after unrelated errors are resolved.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
