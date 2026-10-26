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
  result: pass; 514 tests in 48 files
- kind: criterion_met
  criterion: Homepage covers/list navigation, remembered opt-in weather, race cancellation, pause and keyboard focus
  evidence: 16 integrated Playwright tests passed in Chromium and WebKit after full-screen correction; 19 migrated settings tests passed in Chromium during initial migration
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
