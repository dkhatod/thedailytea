---
id: TASK-DK0062
title: "Keep neighboring newspaper spreads paint-ready"
owner: "Dhruv Khatod"
branch: "feat/reader-wheel-rearm-spread-prepaint"
base: "8d8832a03a218e6b33f93415e05600b939c72947"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-22"
updated: "2026-10-23"
---

## Goal

During Newspaper reading, keep the open spread and its immediate neighboring spreads from being skipped by content-visibility. Distant sheets stay skippable; fast turns must not wake destination text during movement.

## Non-goals

No magazine or single-page rendering change; no image cache, blanket all-pages layer promotion, or wheel-gesture change.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Compare the measured fast-turn trace and ensure large editions keep distant sheets skippable; check both directions and first spread boundaries.
- **Raw material:** `frontend/src/lib/reader/SheetGallery.svelte`, `PlacedSheet.svelte`, `Reader.svelte`, `docs/reader-rebuild-design.md` Camera and movement; 16-page Chromium wheel trace in `harness-local/scratch/newspaper-wheel-paint-probe.log`.
- **Method and tools:** TDD with a browser regression on a 16-page fixture, a minimal bounded readiness policy, Svelte autofixer, focused tests, and a repeated local trace with the same inputs.
- **Independent proof:** Playwright computed styles and contentvisibility events show adjacent pages are ready before turns while distant pages remain skippable; make verify-full and visual frame check where feasible.
- **Rewritten ask:** Stop adjacent Newspaper pages from rendering visibly during fast turns by keeping the current and neighboring spreads ready, without keeping the whole edition hot; test behavior and compare rendering cost to baseline.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add a 16-page browser regression for a bounded ready window; confirm it fails under the current auto-skipping CSS.
2. Mark only current and ±1 Newspaper spreads ready; verify CSS and browser transition behavior.
3. Re-measure fast-wheel work against the saved baseline, run full verification, and record results.

## Progress
- 2026-10-22: Initial measurement: six wheel turns on the 16-page contract fixture woke adjacent pages mid-turn in Chromium.
- 2026-10-22: Red Playwright check showed all sheets were skippable. Kept current ±1 Newspaper spread and each transient slide face ready; distant sheets remain auto-skippable. Focused regression and full suite passed. Followup trace shows similar work, not a proven speedup.
- 2026-10-22: User reported persistent blank page on their normal app and an API error on the isolated preview. The preview was not connected to their paper. Moved the identical change to main at user request. Local LibreWolf first-load fixture showed a server fallback first and page two with content on interactive handoff; the user's newly composed paper remains untested. Awaiting real-page check on main before any claim that the symptom is fixed.
- 2026-10-22: Added explicit down/up wheel regression. It confirms vertical `PageSlide` faces and adjacent main sheets are ready while distant sheets stay skippable. Full main suite passed again (143 Chromium browser cases).

## Recall
### 2026-10-22T22:29:58+00:00 frontend: RULE-009
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/{Reader,SheetGallery,PlacedSheet,PageSlide}.svelte`
- `frontend/tests/reader.e2e.ts` (16-page bounded readiness regression)
- Local probes: `harness-local/scratch/newspaper-prepaint-probe.log`, `harness-local/scratch/gecko-first-load/` (fixture only)
- Local captures: `892ce0b0-9a62-4f95-9403-c8dc4525aa11`, `9e419bf0-e63f-4729-b371-150bbd6412ed`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: `cd frontend && npx playwright test tests/reader.e2e.ts -g 'newspaper keeps only' --workers=1`
  result: pass (failed first against baseline; passed after change)
- kind: command_ran
  command: `make verify-full`
  result: pass on main (ruff, Pyrefly, import-linter, svelte-check; 932 backend/harness passed, 6 skipped; 465 unit, 143 Chromium browser tests passed)
- kind: criterion_met
  criterion: Current and adjacent spreads and slide faces are ready on both horizontal and vertical turns while distant sheets remain skippable.
  evidence: `frontend/tests/reader.e2e.ts` regression and 16-page Chromium trace. Visual feel on physical trackpad and Firefox is unverified.

## Blockers
- none

## Terminal Status
- **Current state:** Bounded readiness is now on main, but the newly created-paper symptom has not been reproduced or resolved.
- **Next action:** User checks the same paper at localhost:5173. If still blank, trace that paper's first-load DOM and Firefox paint, including the server fallback transition; do not tune the readiness window without evidence.
- **PR:** https://github.com/dkhatod/thedailytea/pull/62
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
