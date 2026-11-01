---
id: TASK-DK0109
title: "Dress the settings surfaces as the paper"
owner: "Dhruv Khatod"
branch: ""
base: "bf96f0963873b68df9d356f1602b8b8cd5f9ff5d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"
depends_on: ["TASK-DK0104"]
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make the settings surfaces look like this product.

Done means: the paper settings page and the source card use the paper's own
ground, faces, rules and accent — no Tailwind greys, no second cream palette,
no `system-ui`, no rounded shadowed inner card.

## Non-goals

- No new control and no change to what a setting does.
- No change to the composer or the reader's page.
- No theme work: this is the one palette the app already has.

## Definition
- **Beyond the ask:** the fix is not decoration, it is removing a second visual
  system. Every value comes from a token the rest of the app already uses
  (`--paper`, `--paper-2`, `--rule`, `--accent`, `--font-body`, `--font-ui`), so
  a later theme or print pass reaches settings for free. A settings surface that
  invents `#fffdf6` beside `--paper` is the bug.
- **Raw material:** `frontend/src/routes/layout.css` (the token set and
  `.paper-card`), `frontend/src/lib/settings/SourceSettingsCard.svelte` (its
  private `--card-*` palette and `system-ui` font stack),
  `frontend/src/lib/settings/SettingsPopup.svelte`,
  `frontend/src/routes/papers/[slug]/settings/+page.svelte` (Tailwind
  `neutral-*`), `frontend/AGENTS.md`, `docs/adr/0043` §Design,
  `docs/paper-page-design.md`.
- **Method and tools:** Svelte 5 with the svelte MCP docs. Replace literals with
  tokens; keep component-scoped CSS where it already is. Screenshot before and
  after at 1024px and 390px, in light and dark, and check focus rings, contrast
  and the printed stylesheet.
- **Independent proof:** `make verify-full`. A render test asserts no settings
  component sets `system-ui` or a hex colour outside the token set; Playwright
  screenshots at both widths pass the existing suite; `svelte-check` clean.
- **Rewritten ask:** "Move the settings surfaces onto the existing paper tokens
  and type scale, delete the second palette, and prove no off-system colour or
  font remains."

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
- design: `docs/adr/0043-the-paper-settings-surface.md` §Design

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
- **Current state:** NOT_STARTED; design recorded in ADR-0043 §Design.
- **Next action:** step 1 of the Plan.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
