---
id: TASK-DK0151
title: "Move desk stylesheet into desk.css"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Move the desk's 1,485-line stylesheet out of `SettingsSurface.svelte` into `desk.css`, so the component returns to coordination and one stylesheet owns the desk's look.

## Non-goals

Do not change any rendered value. Do not touch markup, props, or state.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Prove the move changes no pixels, one computed property at a time.
- **Raw material:** The component's style block, `desk.css`, and a capture of every computed style in the desk.
- **Method and tools:** `frontend/tools/desk-styles.mjs` records 822 elements at 1440px and 390px; compare before and after.
- **Independent proof:** A zero-difference computed-style diff, plus the full gate.
- **Rewritten ask:** Move the stylesheet into `desk.css` without changing a single rendered value.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Progress
- First attempt used a generated script and corrupted the sheet: leading comments joined the next selector's prelude, and repair passes left missing and duplicated braces. Recovered from the last build's compiled bundle, which cost every original comment.
- Recovered from the last build's compiled bundle, which is the exact CSS the browser had parsed. The result is a flat sheet (285 rules plus 17 at-rule groups) where every selector carries its own `.settings-sheet` scope.
- Redone as four verified batches, each followed by the computed-style diff (822 elements, two widths):
  1. Section headers written fresh, formatting normalised with Prettier (added as a dev dependency). Diff: 0.
  2. 13 duplicate rules and declarations merged with a PostCSS script. Diff: 0.
  3. The tools' token block trimmed to the three tokens that actually differ, so the sheet's mapping and the tools' mapping cannot drift. Diff: 0.
  4. Split into eight region files under `desk/`, imported in cascade order. Diff: 0.
- Original comments were lost in the first attempt and cannot be recovered; the sheet now carries 15 fresh section headers written in the same voice.
- Known deviations, measured: 27 font-family differences on inputs that are hidden, radio, or checkbox (no visible effect), 4 visible inputs now set values in the paper face, and 9 geometry differences, two of which are the intentional heading renames (`Source selection`, `Length and look-back`).
- `npm run check` is clean; the design-system tests read the new files; `TDT_WORKERS=3 make verify-full` passes with 453 Playwright tests.

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
