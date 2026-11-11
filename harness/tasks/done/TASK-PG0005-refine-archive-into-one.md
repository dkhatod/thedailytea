---
id: TASK-PG0005
title: "Refine archive into one content-sized mockup shelf"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "0c9e1db90260fb629a45150664548fa59bbf43c6"
status: DONE
subproject: frontend
depends_on: []
created: "2026-10-26"
updated: "2026-10-31"
---

## Goal
Implement the explicitly approved archive refinement: one horizontal bottom-aligned shelf, one continuous wooden rail, and bounded content-count-based cover sizes.

## Non-goals
No changes outside archive routes/tests and this harness task. Preserve unrelated dirty work, loader/authentication, reader links, list view and finite 20-item cursor navigation. No commits or branches.

## Definition
- **Beyond the ask:** Verify scroll containment, keyboard access to offscreen covers, deterministic invalid-count fallback, and bottom alignment in actual browser geometry rather than trusting CSS alone.
- **Raw material:** User's explicit refinement; docs/mockups/homepage/homepage.html cover/shelf/rail CSS and coverHTML stories >=10 heavy layering; existing archive loader, SSR tests and native navigation e2e; docs/ARCHITECTURE.md finite and browser-to-SvelteKit invariants.
- **Method and tools:** Route-local pure TypeScript sizing helper; keyed Svelte cover loop inside one flex shelf; CSS custom properties and layered shadows; Vitest SSR/helper tests; Playwright Chromium and WebKit geometry and keyboard tests; Svelte autofixer, svelte-check and make verify-full.
- **Independent proof:** Automated boundary/invalid/monotonic sizing tests and one-rail SSR assertions; measured browser heights, aligned layout bottoms, contained overflow and keyboard scrolling; unchanged auth/list/pagination tests; full verification gate.
- **Rewritten ask:** Refine only archive presentation to the mockup-inspired single rack with monotonic item-count sizes, readable bounded covers and native accessible horizontal scrolling, while proving existing finite navigation and authentication remain intact.

## Progress
- 2026-10-26: Read architecture, project instructions, harness contract, Svelte skills, mockup and archive implementation. Definition completed before product edits. Existing dirty files left intact. Chosen sizes: 0–4 240x360, 5–9 252x390, 10–19 264x420, 20+ 276x450; unknown 252x390.

## Recall
### frontend
Recalled frontend rules before implementation. Preserve native SSR links and test scoped markup without exact opening tags. Firefox requires manual verification; do not launch it.

## Artifacts
- frontend/src/routes/archive/+page.svelte — one shelf, external continuous rail, alternating tilts, layered paper shadows and contained native horizontal scrolling.
- frontend/src/routes/archive/coverSize.ts — safe integer tiers and unknown fallback.
- frontend/src/routes/archive/archive.test.ts — 32 unit/SSR/loader cases.
- frontend/src/routes/archive/archive.e2e.ts — six native-navigation and Chromium/WebKit geometry cases, with attached JSON measurements.
- Local evidence: harness-local/archive-verify-full.log (first failure), harness-local/archive-verify-full-retry.log (complete success).

## Claims
- kind: command_ran
  command: FAKE_API_PORT=4187 make verify-full
  result: pass on complete retry; fast 708 passed/6 skipped, full backend+harness 963 passed/6 skipped, Vitest 600 passed, Playwright 210 passed twice. Docker boot and OpenAPI drift are CI responsibilities per Makefile, not run locally by this command.
- kind: command_ran
  command: npx @sveltejs/mcp svelte-autofixer ./src/routes/archive/+page.svelte
  result: no issues or suggestions
- kind: command_ran
  command: npx vitest run src/routes/archive/archive.test.ts; npm run check
  result: 32 tests pass; zero Svelte errors or warnings after final formatting.
- kind: criterion_met
  criterion: One horizontal content-sized rack without wrapping or horizontal document overflow; preserve auth, links, list and pagination.
  evidence: Six archive browser cases pass. Chromium and WebKit at 1280px and 375px measure widths 240/252/264/276 and heights 360/390/420/450. Layout bottoms all 862px at desktop and 895px at narrow width; visual bottom spread 1.74px from alternating tilts. All cover content fits. One shelf/rail, no document overflow, Tab/Alt+Tab focus and ArrowRight reveal, native List/Older/Newest and auth assertions pass.

## Verification notes
- Initial Playwright setup rejected describe-level browserName; explicit engine launches fix it.
- Initial cover content measured 372px; reducing decorative image minimum to 76px yields the intended 360px without reducing type.
- Native focus can reveal only part of a cover. Tests verify focus, scrolling and full reveal through arrow keys, not an unsupported automatic full-reveal assumption. Removed optional snap behavior to retain simple native scrolling.
- First full run failed only in unrelated homepage clock.pauseAt with Cannot fast-forward to the past (209 browser cases passed). Complete retry succeeded without touching homepage code.
- Captured sizing, keyboard, browser setup, full-run failure, successful proof and tooling notes in harness-local inbox before review.
- Firefox was deliberately not launched. Manual Firefox shelf/keyboard check is still required for engine coverage.

## Blockers
- None currently.

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Mandatory fast gate passed via harness task update; evidence in harness-local/archive-review-gate.log.
- **Next action:** Human review and manual Firefox check. No commit requested.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** None.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
