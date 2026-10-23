---
id: TASK-DK0061
title: "Explore editorial source settings card"
owner: "Dhruv Khatod"
branch: "feat/compact-source-settings-card"
base: "8d8832a03a218e6b33f93415e05600b939c72947"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-23"
updated: "2026-10-23"
---

## Goal

Implement the approved compact source settings card as a reusable Svelte component. Keep the light theme, read-only top band, rest/click-to-edit values with visible edit affordances, paper-themed textboxes and native custom-styled checkboxes, and JSON with defaults. Use the component on the existing source settings route inside a native popup shell.

## Non-goals

No API/schema changes, new dependencies, hardcoded Signal fields in production, global theme changes, generic card framework, or reader redesign. Existing schema-driven validation, form actions, write-only secrets, and no-JavaScript saves remain intact.

## Definition
- **Beyond the ask:** Preserve schema-driven forms, keyboard and screen-reader operation, no-JavaScript form posts, per-instance accessible IDs, secret write-only handling, and validation. Verify the real route, not only a mockup.
- **Raw material:** docs/mockups/settings/study-settings-ui.html; docs/mockups/settings/source-card-analog.html (density reference); docs/mockups/reader/newspaper-2x2-zoom.html; docs/ARCHITECTURE.md principles; the user's correction toward a compact popup.
- **Method and tools:** Svelte 5 runes; extract SourceSettingsCard.svelte from the existing route and keep the dialog in the route. Use native text/number/select inputs styled as resting editable values and custom-styled native checkbox inputs. Reuse schemaForm and settingsValidator, Vitest SSR tests, Playwright route checks, Svelte autofixer, LSP, and repository gates.
- **Independent proof:** Test-first default-merging coverage, component SSR assertions, real-route Playwright cases (with and without JavaScript), responsive screenshots, Svelte checks, and make verify-fast/full results with explicit environment blockers.
- **Rewritten ask:** Build a reusable compact Svelte source card with the approved Obsidian-style rest values, read-only band, themed native fields, and merged-default JSON; integrate it in the source settings popup without weakening the existing form/API contract.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Approved implementation
User approved Svelte extraction after the compact popup study, choosing signal / band / rest / defaults shown / light, and requesting themed textboxes and checkboxes with clear edit affordances.

Keep one schema-driven SourceSettingsCard component that owns the existing form interaction and action enhancement. The route owns only the popup shell and loading error. Native inputs stay in the form at rest (quiet underlines and a pencil affordance); focus reveals the textbox, avoiding an extra inline-edit state machine. Checkboxes remain native inputs with paper-themed appearance. A pure helper merges non-secret schema defaults for JSON display. Existing server action and backend contracts stay unchanged.

## Verification sequence
- Add and run failing default-merging and component/route acceptance coverage.
- Implement the component and thin popup route, retaining no-JavaScript form submission.
- Run targeted tests, Svelte autofixer/checks, LSP, Chromium browser checks, and repository gates; record any unavailable full-suite services.

## Progress
- 2026-10-23: Reviewed reference mockups and architecture. User approved a standalone clickable study; pre-existing untracked references will not be edited.
- 2026-10-23: Initial full-page study passed 21 Chromium interaction assertions, but user rejected its scale. Read source-card-analog.html in full; revised to a compact popup with a separate card/content boundary.
- 2026-10-23: Inspected the revised screenshot and passed 44 Chromium checks, plus inline JS syntax and seam/diff checks. Captured the scope lesson and asynchronous-dialog test lesson. No application files changed.

## Recall
### 2026-10-23T00:29:26+00:00 frontend: RULE-009, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/mockups/settings/study-editorial-source-card.html — revised compact popup study.
- harness-local/scratch/check-compact-source-popup.js — local, replayable browser assertions (gitignored).
- harness-local/scratch/compact-source-popup.png — inspected Chromium screenshot (gitignored).

## Claims
- kind: file_exists
  path: docs/mockups/settings/study-editorial-source-card.html
- kind: criterion_met
  criterion: Compact card independent of its popup shell, with read-only band and always-visible controls.
  evidence: Inspected Chromium screenshot; measured card at 520 × 394 CSS pixels at a 1200 × 818 viewport.
- kind: criterion_met
  criterion: Standalone interactions and responsive layouts verified.
  evidence: 44 Chromium browser assertions passed using harness-local/scratch/check-compact-source-popup.js. Includes 320/390/768px independent iframe viewports and a 390 × 360 short viewport.
- kind: command_ran
  command: Inline script parsed with node new Function; git diff --check; harness check.
  result: pass; no seam touches.
- kind: command_ran
  command: Active LSP diagnostics on the HTML study.
  result: No error diagnostics; two boolean-argument style warnings and one DOM-selection hint. No app-wide gate claim.

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — visual direction approved; implementing Svelte extraction on feat/compact-source-settings-card.
- **Next action:** Add failing coverage, implement the component, and verify real-route form behavior. Firefox requires a manual check in this environment.
- **PR:**
- **Merge commit:**

## Verification

Targeted standalone syntax and browser checks. Full app verification is required before any later READY_FOR_REVIEW transition.
