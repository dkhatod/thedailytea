---
id: TASK-DK0104
title: "Outline and drawn page for paper settings"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"
depends_on: ["TASK-DK0103", "TASK-DK0109"]
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Turn the paper settings page into an outline beside the drawn page.

Done means: a reader sees the paper's sections as an ordered outline and the
next edition drawn at its real geometry, selects a block on the page to edit its
look and width, and reaches the same surface as a full page or inside a dialog
from `/home`, `/sources` and each paper, with the open section in the URL.

## Non-goals

- No new composer behaviour and no free positioning.
- No second renderer: the drawn page reuses the look components and the frozen
  placement.
- No redesign of the source card (TASK-DK0107) and no new copy pass
  (TASK-DK0106).
- No drag-and-drop reordering of sections in this task.

## Definition
- **Beyond the ask:** the surface must be one component in three containers
  (page, dialog from home, dialog from sources), naming its paper and
  deep-linkable (`?section=latest`). Multi-paper is in
  `docs/ARCHITECTURE.md`, so a dialog that assumes full-page chrome will be
  rewritten. The drawn page reads the preview's frozen placements, never
  re-derives them, or preview and edition disagree (RULE-006). Below about
  720px it collapses to one column with the preview as a toggle.
- **Raw material:** `frontend/src/routes/papers/[slug]/settings/+page.svelte`
  (the form and its merge rules), `frontend/src/lib/paper/layout.ts`,
  `frontend/src/lib/looks/` (the look components), `PlacedSheet` (the existing
  sheet draw), `frontend/AGENTS.md`, `docs/paper-page-design.md`,
  `docs/page-contract.md`, ADR-0032, ADR-0043.
- **Method and tools:** Svelte 5 with the svelte MCP docs. A render test per
  new component, a Playwright test for the dialog, the page and the deep link.
  Measure before optimising: the outline edit must stay under one frame of
  work and must not re-compose on every keystroke.
- **Independent proof:** `make verify-full`. Playwright: open settings as a
  page and as a dialog, select a block on the drawn page, change its look, and
  see the drawing change after the preview returns. Keyboard-only path passes.
  A render test proves the outline order and the paper name.
- **Rewritten ask:** "Make one settings component that shows the paper as an
  outline plus a drawn page, opens as a page or a dialog for a named paper,
  keeps its section in the URL, and edits a block from the page."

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
