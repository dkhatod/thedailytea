---
id: TASK-DK0058
title: "Gallery snapshots survive the gesture that starts them"
owner: "Dhruv Khatod"
branch: "fix/firefox-gallery-scenes"
base: "b2001b8aa6e4c2227ed97a33d5f17b623561a57c"
status: IN_PROGRESS
subproject: "layout"
depends_on: []
created: "2026-10-22"
updated: "2026-10-22"
---

## Goal

Gecko gallery snapshots run to completion across a multi-event pinch and when opening a thumbnail, in Newspaper and Single page. New intentional input can still interrupt. Cancelled scenes release their document-level contract without clearing a newer scene. Chromium keeps its live camera animation.

## Non-goals

No animation dependency, curve tuning, canvas renderer, page-layout change, or font-loading work. Preserve the pre-existing dirty tree (including TASK-DK0057). No commit or PR requested. Physical-trackpad smoothness requires manual Firefox verification.

## Definition
- **Beyond the ask:** fix ownership and gesture consumption, not just the visible cut; cover interruption, teardown, reduced motion, unsupported APIs and all gallery controls so sibling navigation paths cannot retain the same defect.
- **Raw material:** `input.ts:159-206`, `navigate.ts:210-229,397-455`, `magazineScene.ts`, `state.svelte.ts:445-450`; fresh headless LibreWolf 152 WebDriver traces documented in `harness-local/scratch/firefox-gallery-fresh-eyes.md`; reader motion contract and AGENTS.md browser invariants.
- **Method and tools:** Vitest regressions with a deferred native-transition stand-in (the DOM API boundary only), Playwright multi-event gallery regressions, minimal lifecycle fixes, active LSP diagnostics and svelte-check, production-preview Gecko WebDriver probes, make verify-fast/full.
- **Independent proof:** tests fail before the production fix and pass afterward; Gecko transitions reach ready and finish without skipTransition for consumed gesture tails or their own update callbacks; explicit interruption clears its own root contract and preserves subsequent ownership. Chromium/WebKit checks stay distinct from Firefox evidence.
- **Rewritten ask:** retain per-sheet Gecko snapshots and repair their gesture/lifecycle integration so gallery entry/exit actually animates, with regression evidence and an explicit manual Firefox smoothness check.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 100

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add failing unit regressions for multi-event pinch ownership, thumbnail self-cancellation, explicit cleanup, stale completion and zoom-button policy. Extend the existing browser regression to include gesture tails and distinguish CSS from native snapshot animations.
2. Consume the pinch at initiation and ignore its tail before cancelling a scene; separate scene-internal page changes from external navigation cancellation; add explicit owned cleanup; route zoom-button rung changes through the existing policy.
3. Run focused tests, active diagnostics, frontend checks and Chromium/WebKit browser regressions. Rebuild the production preview and probe Gecko lifecycle/geometry with WebDriver.
4. Run make verify-full, capture demonstrated lessons, update WORK.md and fill terminal evidence. Gate READY_FOR_REVIEW only if full verification succeeds; otherwise record the blocker and remaining checks.

## Progress
- 2026-10-22: User approved the preceding source/runtime review and narrow implementation. Created a dedicated branch without discarding existing uncommitted work. Prior motion work remains part of the working-tree baseline; this task does not claim authorship of it.

## Recall
### 2026-10-22T05:11:13+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX

## Artifacts
- Investigation: `harness-local/scratch/firefox-gallery-fresh-eyes.md`.

## Claims
- No implementation or passing-test claims yet.

## Blockers
- Manual physical-trackpad Firefox smoothness check is not automatable here.

## Terminal Status
- **Current state:** IN_PROGRESS; regression tests next.
- **Next action:** demonstrate red tests before production changes.
- **PR:** not requested.
- **Merge commit:** none.

## Verification

```bash
cd frontend && npx vitest run src/lib/reader
make verify-full
```
