---
id: TASK-DK0104
title: "Outline and drawn page for paper settings"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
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
1. `lib/settings/blocks.ts`: one box per printed block on a page, taken from the
   frozen placement, in the sheet's own grid. `lib/settings/preview.ts`: one
   owner for coalescing, cancellation and the last good drawing.
2. `PaperOutline.svelte` (order, sentences, disclosure) and `DrawnPreview.svelte`
   (the reader's `PlacedSheet` scaled, with a block target per box).
3. The page keeps one draft and draws both: outline on the left, drawing on the
   right, `?section=` in the URL, stacked below 900px.
4. The dialog container and its real trigger on `/home` (blocked, see Blockers).

## Progress
- 2026-11-01: owner decisions — page plus a dialog host with one real trigger
  (not page-only, not three containers up front); debounced live preview that
  keeps the last good drawing; the whole printed block is the hit target.
- 2026-11-01: the drawing is the reader's own `PlacedSheet`, with one optional
  `overlay` snippet added to it. The alternative was an overlay positioned next
  to the sheet, which would have duplicated the grid and could drift from what
  it sits on (RULE-006). The reader passes no overlay, so its sheets are
  unchanged.
- 2026-11-01: a block's box is the union of its entries' placements, grouped per
  page. A block that continues onto the next page is two boxes, which is what a
  pointer can actually hit.
- 2026-11-01: the open section defaults to the first one, so a reader arriving
  to edit lands in the front page; `?section=<key>` wins, an unknown key falls
  back to the first rather than to an empty page.
- 2026-11-01: found a real bug while proving the redraw: a block's Look, Width
  and Items had `value=` and no handler, so the control changed on screen while
  the draft did not. The save posted the right value (it reads the DOM) but the
  live preview and the dirty count both silently missed the edit.
- 2026-11-01: the design-system guard caught two hard-coded hex fallbacks in the
  new components before any review.
- 2026-11-01: `make verify-full` on this revision: 965 backend, 419 harness,
  1063 Vitest, 406 Playwright, svelte-check clean.

## Recall
### 2026-11-02T00:15:20+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: frontend/src/lib/settings/blocks.ts
- kind: file_exists
  path: frontend/src/lib/settings/preview.ts
- kind: file_exists
  path: frontend/src/lib/settings/PaperOutline.svelte
- kind: file_exists
  path: frontend/src/lib/settings/DrawnPreview.svelte
- kind: file_exists
  path: frontend/src/routes/papers/settings.outline.e2e.ts
- kind: command_ran
  command: make verify-full
  result: pass — 965 backend, 419 harness, 1063 Vitest, 406 Playwright
- kind: criterion_met
  criterion: a reader sees the paper's sections as an ordered outline and the
    next edition drawn at its real geometry, and selects a block on the page to
    edit its look and width.
  evidence: `settings.outline.e2e.ts` (4 cases) — the drawing appears at the
    paper's grid, a block target opens that block's own controls, a look change
    redraws without saving.
- kind: criterion_met
  criterion: the open section lives in the URL.
  evidence: `settings.outline.e2e.ts` — `?section=` survives a reload, a shared
    link opens that section, and an unknown key falls back to the first.

## Blockers
- **The dialog container and its `/home` trigger are not built.** Sharing the
  surface between a page and a dialog needs one transport: today the form posts
  to the page's `?/save` action through `use:enhance`, which only works on the
  page that owns the action. The dialog has to post the same draft from another
  route. The fix is to make the surface post to one JSON endpoint
  (`/papers/<slug>/settings/draft`) for both containers and keep the action for
  the no-JavaScript submit, which is a refactor of the form, not a new feature.
  The owner chose page-plus-dialog; this finding arrived after that choice, so
  it is recorded rather than absorbed.
- **The mobile shape is stacked, not the toggle the Definition asks for** below
  720px. Stacked is honest and tested; a toggle is a further change.

## Terminal Status
- **Current state:** the page, the outline, the drawn preview, the block handle
  and the deep link are done and gated by `make verify-full`. The dialog
  container is not built (see Blockers).
- **Next action:** either close the task as the page slice and open the dialog
  as its own task, or refactor the form's transport to one JSON endpoint and
  finish the container.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
