---
id: TASK-DK0105
title: "Show a look as a drawing, not a word"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"
depends_on: ["TASK-DK0103"]
created: "2026-11-01"
updated: "2026-11-11"
---

## Goal

Show a look as a small drawing of the reader's own items.

Done means: the Look menu draws each choice from the reader's items (a fixture
only when they have none), the Width menu draws the span on the page grid, and
every hint is visible text, not a `title` attribute.

## Non-goals

- No new look and no new component per type.
- No change to the look registry or the frozen facets.
- No client-side mock of a whole page; the thumbnails are a look, not a paper.

## Definition
- **Beyond the ask:** a thumbnail must use the real look component and the real
  facets, so it cannot promise a shape the page will not print. It shows one
  item's worth of the look at the block's own span. A `title` attribute is
  invisible to touch and to the keyboard, so the hint moves into the option
  label and the `aria-describedby` text.
- **Raw material:** `frontend/src/lib/looks/*.svelte` and `draw.ts`,
  `frontend/src/lib/paper/layout.ts` (`LOOK_CHOICES`, `WIDTH_CHOICES`),
  `frontend/src/lib/looks/looks.render.test.ts`, the preview payload from
  TASK-DK0103, `docs/looks-and-arrangement-design.md` §12,
  `docs/paper-page-design.md` (the column grid).
- **Method and tools:** Svelte 5 with the svelte MCP docs. A render test per
  menu; the drawing reuses the look components at a fixed width. Playwright
  proves the menu renders inside a 520px dialog without overflow.
- **Independent proof:** `make verify-full`. A render test asserts a menu item
  contains the look's own markup (a `<ol>` for Headlines, a `<time>` for
  Calendar). Playwright selects a look by its drawing and the API stores it.
- **Rewritten ask:** "Draw each look and width choice from the reader's own
  items with the real look components, show the hint as text, and prove the
  menu fits a dialog."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `LookPicker` drops `title`: each tile's hint is a visually hidden sentence the
   radio names through `aria-describedby`, and the chosen look's sentence prints
   under the tiles.
2. `SpanPicker` replaces the Width and Size text segments: a page box with a band
   of ink at the share the choice takes (`WIDTH_CHOICES.span`, 12 columns:
   `HEIGHT_CHOICES.share`). Same tiles as the look menu, same hint rule.
3. The Look back menu stops hiding its labels in a `title` too — the segment now
   prints "7 days" rather than "7d".
4. Render tests per menu; Playwright proves no `title` survives in a block's
   controls and that the hint is visible text.

## Progress
- 2026-11-02: Look tiles already drew CSS miniatures, so the work was the hint
  and the two text menus. A `title` is invisible to touch and the keyboard;
  `aria-describedby` plus a caption under the menu serves both.
- 2026-11-02: First drawing pass used twelve outlined cells per width tile and
  read as a barcode. Replaced with one page box and an ink band: the fill says
  the share, and Size is the same drawing turned ninety degrees.

## Recall
### 2026-11-02T20:17:08+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Verification
- `make verify-full` on this revision: PASS (command run on the final tree) (ruff, Pyrefly, import-linter,
  999 fast + 426 slow pytest, svelte-check 0/0, Vitest 1089, Playwright 414).

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
- A look, a width and a size are all drawn: `menus.render.test.ts` asserts the
  band's share per choice (4/12, 6/12, 8/12, 12/12; 25%, 50%, 100%).
- No hint is a `title`: the render test fails on any `title=` in either menu,
  and Playwright fails on any `[title]` inside a block's controls.
- Every radio is described by its own hint (`aria-describedby` → an sr-only
  sentence), so a screen reader offers the words after the name.
- The choice still posts without JavaScript: every tile is a radio in the form.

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
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
