---
id: TASK-DK0108
title: "One save, a dirty state, and a safe reset"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "frontend"
depends_on: []
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Give the settings surface one save, a visible dirty state, a Discard, and a
Reset that asks once and names what it replaces.

Done means: a reader always knows whether their changes are saved, cannot lose
them to a refresh without a warning, and cannot wipe a layout by accident.

## Non-goals

- No autosave and no change to when a saved layout applies (the next edition).
- No undo history beyond Discard.
- No change to the schedule form's action or the layout merge rules.

## Definition
- **Beyond the ask:** "Saved" must not mean "live". The page says, at the
  control, that a change applies to the next edition, and shows the next
  edition's time beside the save. A destructive Reset names the section count
  and requires one confirmation. Unsaved changes warn on unload, and the
  browser's back button is not the only way out.
- **Raw material:** `frontend/src/routes/papers/[slug]/settings/+page.svelte`
  (two forms, one message object), `frontend/src/lib/settings/`
  (`SourceSettingsCard` already has a dirty state and an `edit-hint` pattern),
  `frontend/src/lib/paper/layout.ts` (the merge), `frontend/AGENTS.md`
  (recovery states as carefully as the happy path), TASK-DK0098's merge
  tests.
- **Method and tools:** Svelte 5 with the svelte MCP docs. One owner for the
  draft and one for the saved copy; compare structurally, not per keystroke.
  Render test for the dirty state; Playwright for the warning, the Discard and
  the Reset confirmation.
- **Independent proof:** `make verify-full`. Playwright: edit a field, see the
  dirty state, reload with a warning, Discard, and see the saved value. The
  Reset confirmation names the section count and cancelling changes nothing.
- **Rewritten ask:** "Collapse the settings save paths into one save with a
  visible dirty state, a Discard, an unload warning and a confirmed Reset, and
  say when the change will be printed."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-01T23:15:26+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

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
- **Current state:** NOT_STARTED. Review recorded in ADR-0043.
- **Next action:** step 1 of the Plan.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
