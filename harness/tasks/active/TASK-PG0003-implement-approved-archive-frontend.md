---
id: TASK-PG0003
title: "Implement approved archive frontend"
owner: "Prajakta Gadhamsetty"
status: READY_FOR_REVIEW
subproject: frontend
created: "2026-10-26"
updated: "2026-10-26"
---

## Goal
Authenticated finite archive with dashboard/list URL views and cursor navigation.

## Non-goals
No backend/profile changes, paper switcher, infinite scroll, commits, or changes to existing homepage work beyond nav additions.

## Definition
- **Beyond the ask:** Check native SSR navigation, cursor escaping, unavailable versus empty states, and private cache headers.
- **Raw material:** User-approved request; homepage shelf CSS and existing edits; backend list_editions contract; API helper and home tests; docs/ARCHITECTURE.md.
- **Method and tools:** Svelte 5 SSR, existing apiFetch and readerPath, Vitest server render and loader tests, Svelte autofixer and checks, practical Playwright coverage.
- **Independent proof:** Automated assertions on API paths, auth redirects, cache headers, rendered links, empty/error distinctions and native navigation.
- **Rewritten ask:** Build the approved archive within the owned routes; preserve homepage edits and validate finite native navigation and private authenticated responses.

## Progress
- Read architecture, harness contract and Svelte skills; inspected current homepage diff before editing.

## Recall
### frontend
- Ran frontend recall before implementation.

## Artifacts
- frontend/src/routes/archive/+page.server.ts
- frontend/src/routes/archive/+page.svelte
- frontend/src/routes/archive/archive.test.ts
- frontend/src/routes/archive/archive.e2e.ts
- Homepage Primary nav additions and focused nav assertions.

## Claims
- make verify-fast: passed; 708 fast Python tests passed, 6 skipped; Svelte check zero errors/warnings.
- npm run test:unit -- --run: 578 tests passed in 52 files.
- Archive loader/render tests: 12 passed; focused home/archive run: 23 passed.
- npx playwright test src/routes/archive/archive.e2e.ts: 2 Chromium cases passed with JavaScript disabled.
- make verify-full: passed, including 202 Chromium Playwright cases. Target defers Docker boot and OpenAPI drift to CI.
- Archive Svelte autofixer: no issues or suggestions. Homepage has only pre-existing bind:this suggestion, left unchanged to preserve user work.
- No profile/backend code edited and no commits created. Other concurrent workspace edits were not modified.

## Blockers
- none

## Terminal Status
- **Current state:** Implementation and full validation complete; gate to READY_FOR_REVIEW.
- **Next action:** Human review; no commit requested.

## Verification
- Archive browser evidence is Chromium only, including native no-JS navigation. Firefox was not run.
- Initial render fixture union type issue resolved by an explicit loader return contract; svelte-check passes.
- Initial exact SSR nav assertion failed on scoped class attributes; corrected assertion and full suite passes.
- Harness entry point is uv run python harness/bin/harness.py; bare uv run harness and python -m harness were unavailable.
