---
id: TASK-DK0066
title: "Prevent full route preloads when opening source settings"
owner: "Dhruv Khatod"
branch: "fix/settings-route-preload"
base: "c0ee8e9e87a78812073551509101c0945016f508"
status: DONE
subproject: ""
depends_on: []
created: "2026-10-24"
updated: "2026-10-24"
---

## Goal

Hovering and pressing a source settings gear must use only the existing
settings-specific prefetch, with no speculative `/home/__data.json` read.
Preserve keyboard activation, shallow opening, saves, draft/scroll/focus, and
native no-JavaScript navigation.

## Non-goals

No global preload policy changes, cache redesign, workflow changes, new
animation, backend changes, dependency additions, or weaker route-read oracle.

## Definition
- **Beyond the ask:** Distinguish a speculative preload from a full navigation;
  force the hover dwell in the regression so runner speed cannot hide it.
- **Raw material:** The supplied CI failure at `settings.e2e.ts:205`,
  `frontend/src/app.html` body-level `data-sveltekit-preload-data="hover"`,
  `HomeOverview.svelte` gear links, and installed SvelteKit `setup_preload`
  (20 ms hover timer). Local hover-only browser probe emitted exactly the
  reported home data URL plus the settings API URL, with no click/navigation.
- **Method and tools:** Playwright clock-driven hover test, then one native
  SvelteKit link attribute. Svelte autofixer, active LSP diagnostics,
  repeated focused e2e, CI-eligible e2e, and `make verify-full`.
- **Independent proof:** The strengthened hover test fails before the attribute
  and passes afterward; original DOM/scroll/draft/focus test remains strict;
  keyboard and no-JS tests remain unchanged.
- **Rewritten ask:** Stop redundant full-route preloads on settings gear links
  while retaining the custom settings prefetch and every existing interaction.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Approved design

User selected **Apply targeted fix (recommended)** after the hover-only repro.
Set `data-sveltekit-preload-data="off"` on source gear anchors only.
The custom settings cache remains the owner of hover/press reads. Ordinary href
navigation remains available for modified clicks and without JavaScript.
Do not loosen the existing route-read assertion or disable preloading globally.
This task file is the repository's single design/plan artifact.

## Plan

**Goal:** Eliminate the gear's redundant full-route preload.
**Architecture:** Opt the gear out of inherited SvelteKit data preloading;
keep the existing pointer/keyboard handlers and settings cache unchanged.
**Tech stack:** Svelte 5, SvelteKit 3, Playwright.

- [x] Strengthen `frontend/src/routes/home/settings.e2e.ts` hover test: install
  Playwright's clock, collect home data requests, hover, run 200 ms (past both
  framework/custom dwell thresholds), await the settings request, and assert
  `expect(routeReads).toEqual([])` both before and after the click.
- [x] Run `CI=true npm --prefix frontend run test:e2e:local --
  src/routes/home/settings.e2e.ts --grep 'starts the settings read'`.
  Expect failure showing `/home/__data.json`.
- [x] Add `data-sveltekit-preload-data="off"` to the gear anchor in
  `frontend/src/routes/home/HomeOverview.svelte`, with a short ownership comment.
- [x] Run focused settings suite and 20 four-worker hover repeats. Original
  preservation passes in fresh full-suite runs; repeating its fixed-value saves
  against shared mutable fixtures causes submit timeouts (see Progress).
  Run CI-eligible suite.
- [x] Run Svelte autofixer, active LSP and `make verify-full`; record measured
  results and captures, update local WORK.md, then gate READY_FOR_REVIEW.
  User subsequently requested a PR; publish and close the task after the gate.

## Progress
- 2026-10-24: Reproduced the CI URL from hover alone. Four of five original
  preservation repeats passed; one timed out later during submit while running
  four copies against the same mutable fixture source. That is not evidence of
  the reported route-read failure. Dedicated hover reproduction is independent
  of saves and shared fixture writes.
- 2026-10-24: Clock-driven hover regression failed before implementation with
  the exact reported URL, then passed after the link-local opt-out. Hover
  repeated 20/20 with four workers. Settings passed 19/19 in Chromium and
  19/19 in WebKit. CI-mode suite passed 93/93 with four workers.
- 2026-10-24: Ten-copy serial preservation stress run passed its first case,
  then timed out on submit and was stopped at 180 seconds. Tests save the same
  baseline into one shared fixture; no application changes were made for this
  stress setup. Used fresh session-owned fixture servers for full verification.
- 2026-10-24: `make verify-full` passed: 941 backend/harness tests (6 skipped),
  492 Vitest tests, and both 162-case Chromium browser runs. Docker boot and
  OpenAPI drift are CI-only checks in the current Makefile, not run locally.
  Svelte compiler: zero errors/warnings. Autofixer: no issues, existing draft
  restoration effect advisory unchanged. Active LSP: no errors; pre-existing
  test hints/auxiliary warnings and one push-only component check unconfirmed.
- 2026-10-24: User requested PR creation after completion.

## Recall
### 2026-10-24T15:33:30+00:00 testing: RULE-007, RULE-005, INBOX, INBOX, INBOX
### 2026-10-24T15:33:30+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX

## Artifacts
- `frontend/src/routes/home/HomeOverview.svelte`
- `frontend/src/routes/home/settings.e2e.ts`
- Memory captures: `06987463-6320-49b6-b6fc-5a3efe8cb466` (preload ownership),
  `eba2915d-3406-4401-93f7-30e980ff1c3f` (shared-fixture stress failure).
- Local evidence: `/tmp/tdt-preload-red.log`, `/tmp/tdt-preload-settings.log`,
  `/tmp/tdt-preload-hover-repeat.log`, `/tmp/tdt-preload-full.log`,
  `/tmp/tdt-preload-ci.log`, `/tmp/tdt-preload-webkit.log`.

## Claims
- kind: gate_passed
  command: harness task update TASK-DK0066 --status READY_FOR_REVIEW
  result: pass (automatic make verify-fast)
- kind: command_ran
  command: make verify-full
  result: pass (941 backend/harness, 6 skipped; 492 Vitest; 162 Chromium twice)
- kind: command_ran
  command: CI=true npm --prefix frontend run test:e2e:local
  result: pass (93 Chromium cases, four workers)
- kind: command_ran
  command: npm --prefix frontend run test:e2e:local -- src/routes/home/settings.e2e.ts --browser=webkit
  result: pass (19 WebKit settings cases)
- kind: criterion_met
  criterion: hover/press uses one settings read and zero full-route data reads
  evidence: clock-driven regression red before attribute, green after; 20 four-worker repeats
- kind: criterion_met
  criterion: preserve DOM, scroll, draft, focus, keyboard and no-JavaScript fallback
  evidence: unchanged settings interaction assertions pass in Chromium and WebKit

## Blockers
- none

## Terminal Status
- **Current state:** DONE; PR created after full verification and automatic fast gate.
- **Next action:** Review PR #70 and monitor CI. Manual Firefox verification
  remains outstanding (Playwright Firefox cannot launch here); no Firefox or
  motion-performance claim.
- **PR:** https://github.com/dkhatod/thedailytea/pull/70
- **Merge commit:** Not merged.

## Verification

```bash
CI=true npm --prefix frontend run test:e2e:local -- src/routes/home/settings.e2e.ts
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
