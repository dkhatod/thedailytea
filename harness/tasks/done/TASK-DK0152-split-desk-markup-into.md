---
id: TASK-DK0152
title: "Split desk markup into components"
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

`SettingsSurface.svelte` holds 623 lines of markup for six distinct regions of
the desk. Each region becomes its own component with explicit typed props, so a
reader can open the file for the workbar, the proof, delivery, page setup, the
section rail, a folio, the save bar, or the reset dialog and read only that. Done
means the container is behaviour and state only, and every computed style of all
822 desk elements at 1440px and 390px is unchanged.

## Non-goals

- No behaviour change, no copy change, no class rename, no CSS change.
- No state moves out of the container: components stay presentational.
- `PaperOutline`, `DrawnPreview`, and the section editor snippet keep their
  current interfaces.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep the DOM byte-identical in order, class, and test ids,
  so the split cannot be the cause of a later bug. Prove it with a computed-style
  diff rather than by reading the diff.
- **Raw material:** the current template (lines 1012–1342), the desk stylesheet
  split of TASK-DK0151, `docs/mockups/settings/paper-desk-folio-study.html`, and
  the existing `surface.render.test.ts` and settings e2e suites.
- **Method and tools:** Svelte 5 props with `$bindable` where the container owns
  the value; callbacks for actions; snippets passed down as props. Prove each
  batch with `frontend/tools/desk-styles.mjs` (0 differences at both widths) and
  the settings e2e suites.
- **Independent proof:** the desk computed-style diff at 1440px and 390px, plus
  the full Playwright suite in `make verify-full`.
- **Rewritten ask:** Extract the eight desk regions from `SettingsSurface.svelte`
  into typed components without changing one pixel or one behaviour, and show
  that both widths are identical afterwards.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Fill the Definition (above).
2. Batch A: `DeskSaveBar` and `DeskResetDialog`. Diff must be 0.
3. Batch B: `DeskWorkbar` and `DeskProof`. Diff must be 0.
4. Batch C: `DeskDelivery` and `DeskPageSetup`. Diff must be 0.
5. Batch D: `DeskSectionRail` and `DeskFolio`. Diff must be 0.
6. Full gate, then the work log.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-06T21:32:57+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
