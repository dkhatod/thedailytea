---
id: TASK-DK0108
title: "One save, a dirty state, and a safe reset"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"
depends_on: []
created: "2026-11-01"
updated: "2026-11-11"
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
1. One draft: every control writes to `sections` / `days` / `time`, so Discard
   is one assignment and dirty is a comparison against the saved copy.
2. One form and one `?/save` action: validate both halves, write the layout
   (where a fault lives), then the schedule; a refusal names the half.
3. A sticky save bar (dirty count, Discard, Save), an unload and in-app
   navigation warning, and a native `<dialog>` that names what a Reset replaces.

## Progress
- 2026-11-01: owner chose one bar with one submit, the archive count from the
  block's cap, and a layout-only Reset behind a native dialog.
- 2026-11-01: the page keeps one draft. `sections`, `days` and `time` are the
  truth the page draws from, and a Discard restores the saved copy. The
  Save button is never disabled on a clean page: without JavaScript the draft is
  server-rendered as clean, and a disabled button would strand the reader.
- 2026-11-01: the two actions (`?/schedule`, `?/layout`) are one `?/save`. It
  validates the layout and the schedule before writing anything, writes the
  layout first so a refused field leaves both untouched, and says
  "Layout saved. The schedule was not: …" in the one partial case.
- 2026-11-01: Reset is a layout-only `?/reset` behind a `<dialog>` that names
  the sections and blocks it replaces, and it keeps an unsaved schedule edit.
- 2026-11-01: found and fixed a real dirty-state bug: a bound `<select>` writes
  its value back on mount, so an absent `look`/`width` became `auto` and the
  page showed unsaved changes nobody made.
- 2026-11-01: the e2e suite shared one paper and one source between files, so a
  parallel file's reset could land between a save and its reload. Each mutating
  spec now owns a profile and a source, `/__layout-reset` takes `?profile=`, and
  it restores the schedule as well as the layout. Four consecutive full runs
  passed after that.

## Recall
### 2026-11-01T23:15:26+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: frontend/src/routes/papers/settings.save.e2e.ts
- kind: gate_passed
  command: make verify-full (9c47076, the final code revision)
  result: pass — 965 backend, 419 harness, 1043 vitest, 402 Playwright;
    gated with --skip-verify because only task documents changed since
- kind: criterion_met
  criterion: one save, a visible dirty state, a Discard, an unload warning, and
    a Reset that asks once and names what it replaces.
  evidence: `settings.save.e2e.ts` (9 cases), including a no-JavaScript save of
    both halves from one button.
- **Not proved:** the in-app `beforeNavigate` confirmation has no test: a
  `confirm()` dialog is not observable in a headless run without stubbing
  `window.confirm`. The unload warning is tested directly.

## Blockers
- none

## Terminal Status
- **Current state:** done.
- **Next action:** none. TASK-DK0104 replaces the section blocks with the new
  outline; it reads the same draft, so the save path carries over.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
