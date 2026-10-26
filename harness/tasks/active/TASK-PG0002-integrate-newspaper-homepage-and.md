---
id: TASK-PG0002
title: "Integrate newspaper homepage and browser weather"
owner: "Prajakta Gadhamsetty"
status: BLOCKED
subproject: frontend
created: "2026-10-26"
updated: "2026-10-26"
---

## Goal
Integrate the approved newspaper homepage design and move existing controls to /sources.

## Non-goals
Backend changes, account location storage, continuous tracking, reader layout changes.

## Definition
- **Beyond the ask:** Preserve progressive enhancement, old settings links, privacy, request cancellation, and reduced-motion accessibility.
- **Raw material:** docs/mockups/homepage/homepage.html, existing home route and tests, docs/ARCHITECTURE.md, docs/homepage-design.md approved in chat.
- **Method and tools:** Svelte 5 components, existing API client, browser storage adapter, Vitest, Playwright, Svelte autofixer, make verify-full.
- **Independent proof:** Route/action regression tests, server render tests, mocked weather browser tests, repository gates.
- **Rewritten ask:** Deliver the approved mockup-backed /home with real editions and opt-in remembered browser weather, preserving all current controls under /sources.

## Progress
- 2026-10-26: User approved design and browser-only persistence. Implementation started.
- 2026-10-26: Requester corrected delivery sequence: original mockup full-screen entrance on every /home entry, bottom Skip, throw/unfold reveal. Replaced inline approximation with source SVGs/keyframes, inert background, reduced-motion bypass and keyboard restoration. Collapsed weather setup. Signup setup completion now routes to /home.
- 2026-10-26: Final Chromium visual smoke confirmed full viewport rider, centered unfold and bottom Skip; screenshots under frontend/test-results/.
- 2026-10-26: Latest requester correction supersedes repeat-on-home: show delivery only after login or completed setup via consumed one-time cookie. Ordinary navigation/reloads bypass it. Added top-right masthead weather chip with observation callback, expandable settings and responsive placement.

- 2026-10-26: Minimized weather popover at requester direction: 21rem width, compact text actions/search, muted type, fine borders and subtle shadow. Touch/coarse-pointer target sizes retained. Svelte check/autofixer clean of issues, 519 unit tests and all 17 homepage browser tests pass in Chromium/WebKit. Visual captures under frontend/test-results/weather-popover*.png.

- 2026-10-26: Added Fahrenheit-default display and compact °F/°C segmented control. Independent browser preference persists across reloads and clearing location; masthead and panel share conversion with no provider fetch on toggling. Svelte check passes, 521 unit tests and 19 homepage tests pass in Chromium/WebKit.

- 2026-10-26: Removed the visible location label from the masthead chip per request; icon, temperature and conditions remain. Location remains inside the popover. Added regression asserting no chip location text and visible expanded location. Svelte check/autofixer and all 19 Chromium homepage tests pass. Prior full-gate blocker unchanged.

- 2026-10-26: Restored mockup-style full-viewport weather background: original sunlight palettes, clouds, rain/snow particles and drifts, fog, wind/leaves. Fixed backdrop stays behind readable page; pause control no longer shifts layout. Added nine theme/layer/pause/reduced-motion regression cases. All 28 homepage tests pass Chromium/WebKit, 521 unit tests pass, Svelte check/autofixer report no issues. Chromium clear/rain/snow screenshots inspected.

- 2026-10-26: Matched full mockup weather counts/intensity (140 thunder drops, 170 fast diagonal blizzard flakes, deep drifts, three fog bands, 26 gusts/12 colored leaves) and all nine original header icons. Thunder uses a gentle nine-second lightning glow instead of rapid flashes. Verified pause/reduced-motion and weather-specific raft/plow delivery. All 31 homepage tests pass Chromium/WebKit; 521 unit tests and Svelte check/autofixer pass. Storm screenshots inspected in Chromium; performance not profiled.

## Recall
### 2026-10-26T20:02:05+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
- frontend recall completed; preserve source-settings controller during route migration.

## Artifacts
- docs/homepage-design.md
- frontend/src/routes/home/: real newsstand, delivery scene, loader and integrated regression tests
- frontend/src/routes/sources/: migrated controls, actions, popup and tests
- frontend/src/lib/weather/: storage/provider adapters, accessible weather UI and effects, tests
- frontend/test-results/homepage.png: local preview (gitignored)

## Claims
- kind: gate_passed
  command: make verify-fast
  result: pass; 690 backend/harness tests passed, 6 skipped; Svelte check zero errors/warnings
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass; 521 tests in 49 files
- kind: criterion_met
  criterion: Homepage covers/list navigation, remembered opt-in weather, race cancellation, pause and keyboard focus
  evidence: 31 integrated Playwright tests passed in Chromium and WebKit after complete mockup weather-variant restoration; 19 migrated settings tests passed in Chromium during initial migration
- kind: command_ran
  command: make verify-full
  result: timed out at 200 seconds during browser tests; full suite NOT proven
- kind: command_ran
  command: Svelte autofixer on new and migrated components
  result: no issues; optional suggestions on existing draft effect and focus refs

## Blockers
- Full verification exceeded the 200-second execution bound during Playwright. Needs an approved longer rerun; READY_FOR_REVIEW not set and no bypass used.
- Manual Firefox validation remains necessary; Chromium/WebKit are not Firefox evidence.
- Live weather service availability and deployment terms were not independently validated; provider behavior tested with mocks.

## Terminal Status
- **Current state:** BLOCKED on full verification; corrected full-screen implementation complete and focused checks passed
- **Next action:** Run make verify-full with a longer approved timeout, then gate READY_FOR_REVIEW; manually check Firefox.
- **PR:** not requested
