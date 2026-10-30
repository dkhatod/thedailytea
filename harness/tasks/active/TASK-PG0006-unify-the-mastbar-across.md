---
id: TASK-PG0006
title: "Unify the mastbar across routes"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "aebfba690f9eb5384005566b4e3f18aa27d2721c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-28"
updated: "2026-10-28"
---

## Goal

Render one shared masthead and primary navigation from the root layout on every route, matching the structure and typography in `docs/mockups/homepage/homepage.html`: large centered Playfair Display wordmark, thick rule, issue/date/weather row, and centered navigation. Remove conflicting route-level brand/navigation headers while retaining page-specific headings and actions.

## Non-goals

Do not change route access rules, page content, reader controls, or authentication behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve route-specific content, accessible page headings and keyboard focus, responsive behavior, and links while consolidating the shared shell.
- **Raw material:** Existing root layout, `Mastbar.svelte`, page headers on Home, Archive, Profile, Onboarding, Paper settings and Sources, plus their Vitest and Playwright assertions.
- **Method and tools:** Use the homepage mockup's masthead markup and CSS as the raw visual reference, render it from the root SvelteKit layout, remove duplicate page navigation, update tests to separate shell integration from page-component rendering, and run Svelte checks, frontend unit tests and Playwright.
- **Independent proof:** `make verify-fast`, 600 frontend unit tests, and all 210 Playwright tests pass; browser assertions confirm the shared mastbar font and navigation.
- **Rewritten ask:** Show the mockup-style masthead on every route, keep route-specific content below it, and verify the full frontend behavior.

### Approved greeting/count follow-up definition
- **Beyond the ask:** Avoid truncated pagination, misleading zero counts and hydration mismatches; preserve delivery focus and the approved masthead.
- **Raw material:** Home loader, edition-list endpoint/cursor contract, backend empty-ready-edition test, Home SSR and browser tests.
- **Method and tools:** Follow all edition cursors for the default paper, compute calendar-day counts with Intl, use a neutral SSR greeting and explicitly labeled UTC summary until the reader clock mounts, and test with Vitest and Playwright.
- **Independent proof:** Pagination/failure unit tests, local-date and DST boundary tests, fixed-timezone browser assertions, delivery focus regression tests, Svelte check and fast gate.
- **Rewritten ask:** Show a local-time greeting above today’s default-paper edition totals: nonempty editions are new, empty editions are quiet; never substitute unread state or partial totals.

### Approved delivery lifecycle follow-up definition
- **Beyond the ask:** Consume entrances before playback so interruption, reduced motion and cached Home data cannot replay them; retain focus and weather inertness.
- **Raw material:** Home loader and DeliveryScene, server delivery cookie, login/onboarding redirects, real-loader Home E2E regressions.
- **Method and tools:** Layout-instance delivery controller with guarded sessionStorage, Home mount claim, Vitest and Playwright lifecycle coverage.
- **Independent proof:** First signed-in Home entry, delayed first Home entry, reload/back/Home, new tab and repeated post-auth browser regressions; frontend checks and suites.
- **Rewritten ask:** Play on the first Home visit of each tab (even if entry was another route), and once per successful auth/onboarding delivery; never on ordinary return or reload. Preserve reduced motion and keyboard focus.

### Approved masthead delivery reveal definition
- **Beyond the ask:** Prevent pre-hydration masthead flashes without blocking no-JS/reduced-motion reading; retain inertness, focus restoration and tab/auth consumption.
- **Raw material:** Mockup scene opacity/visibility fade, actual DeliveryScene phase and CSS, Home isolation and root Mastbar stacking.
- **Method and tools:** Move the existing overlay outside the isolated Home surface so one fade reveals masthead and content together; gate pending hydration visibility with scripting/motion media queries; Playwright stacking, phase and hydration tests.
- **Independent proof:** Browser paint-order assertions, existing natural/skip/focus/lifecycle regressions, pending hydration and reduced-motion/no-JS tests, Svelte check and full frontend suites.
- **Rewritten ask:** Fully cover the masthead during delivery and reveal it with Home through the existing overlay fade, without new timing or lifecycle changes.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Centralize the shared masthead in the root layout using the homepage mockup's title, rule, dateline and navigation typography.
2. Remove duplicate site headers and navigation from route content; retain route-specific content and settings links.
3. Update component and browser tests, then run fast, unit and Playwright verification.

## Progress
- 2026-10-28: Matched the shared masthead to the source mockup: large centered Playfair wordmark, thick divider, issue/date/weather row and centered five-link navigation. Retained the Home weather control and linked the shared chip to it. The frontend unit suite (600 tests), Playwright suite (210 tests), and `make verify-fast` pass. `make verify-full` remains blocked by unavailable PostgreSQL; its DB-dependent backend tests cannot connect.

- 2026-10-28 follow-up: Removed My Newspapers and the masthead Local weather link. Corrected the actual background gap by reserving masthead space inside Home, Archive and Profile surfaces rather than outside their backgrounds. Masthead now scrolls with the page; dark surfaces use light masthead ink. Added browser assertions for Home's surface starting at viewport y=0, transparent masthead, and four navigation links. `npm run check`, both Svelte autofixers, `git diff --check`, and six focused Playwright tests pass. Earlier full-suite results above predate this follow-up; full verification remains blocked as noted below.

- 2026-10-28 compact-home follow-up: Moved Paper settings from Home into the shared primary navigation using the available paper ID or paper route slug. Removed the introductory heading and paragraph, placed New today and view controls in a compact toolbar, and reduced Home top padding. Preserved delivery focus restoration on the new h1. Svelte check and both autofixers pass; 11 Home unit tests and four focused Playwright tests pass (navigation, no-JS Archive, mobile views and delivery keyboard focus). Full verification remains blocked; prior full-suite results do not cover this follow-up.

- 2026-10-28 approved Option A: Extracted the existing weather details/chip into `WeatherControl.svelte`, rendered once on Home by the root layout through a Mastbar snippet. Layout-instance context shares theme and delivery inertness with Home; no module-global mutable state or duplicate WeatherPanel controller. Removed Home's weather header/row, added the matching thin rule below primary navigation, and retained the compact New today + Covers/List toolbar and Paper settings link. Mobile wraps weather within the masthead. Delivery cleanup clears shared inertness when navigating away.
- Verification for Option A: `make verify-fast` passes (708 backend/harness tests, 6 skipped, 255 deselected; Svelte check has zero errors/warnings). All 600 frontend unit tests and the final 45-test Home/Archive browser run pass on the final implementation, including delivery-unmount cleanup. All four changed Svelte components passed autofixer issue checks; Home retains an advisory suggestion about its existing `bind:this`, intentionally used for delivery focus restoration. `git diff --check` passes. Browser regressions cover matching dividers, one masthead weather control, no Home weather row, mobile popover bounds, keyboard opening, SSR/no-JS placement, location/unit persistence, cancellation, backdrop themes, delivery focus/inertness and navigation cleanup. Home tests use Chromium; Archive shelf tests also use WebKit. No Firefox evidence; manual Firefox verification remains needed. Full verification was not rerun because the known PostgreSQL blocker remains.

- 2026-10-28 full test rerun: `make verify-full` again stopped in backend tests because PostgreSQL is unavailable (223 failed, 720 passed, 8 skipped, 122 errors). The gate therefore did not reach frontend commands. Ran frontend full suite separately: 627 unit tests and 217 Playwright tests passed. `make verify-fast` passed (708 backend/harness fast tests, 6 skipped, svelte-check clean). Full verification remains blocked by PostgreSQL.

## Recall
### 2026-10-28T02:31:26+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/layout/Mastbar.svelte`
- `frontend/src/routes/+layout.svelte`
- `frontend/src/lib/weather/WeatherControl.svelte`
- `frontend/src/lib/weather/context.ts`
- `frontend/src/routes/home/+page.svelte`
- `frontend/src/routes/home/homepage.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
The original 210-test browser result below predates the follow-ups. Current Option A evidence is recorded in Progress and the focused claim below.
- kind: command_ran
  command: FAKE_API_PORT=4194 npm run test:e2e:local -- src/routes/home/homepage.e2e.ts src/routes/archive/archive.e2e.ts
  result: pass (45 tests, final Option A implementation)
- kind: criterion_met
  criterion: Functional Home weather lives once in the shared dateline, with matching thin dividers above and below navigation.
  evidence: Mastbar snippet, layout-instance weather context, updated Home browser assertions including SSR and mobile keyboard access
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass (600 tests)
- kind: command_ran
  command: FAKE_API_PORT=4194 npm run test:e2e:local
  result: pass (210 tests)
- kind: command_ran
  command: make verify-full
  result: blocked by PostgreSQL connection failures (223 failed, 720 passed, 8 skipped, 122 errors; backend suite stopped before frontend stages)
- kind: command_ran
  command: FAKE_API_PORT=4201 npm test -- --run
  result: pass (627 frontend unit tests and 217 Playwright tests)
- kind: command_ran
  command: make verify-fast
  result: pass (708 backend/harness tests, 6 skipped; svelte-check clean)
- kind: criterion_met
  criterion: The shared masthead follows the homepage mockup on every route.
  evidence: `frontend/src/routes/+layout.svelte`, `frontend/src/lib/layout/Mastbar.svelte`, Playwright suite

## Homepage greeting/count follow-up investigation
- Requested: local-time greeting at left, Covers/List at right, and a separate Today’s editions summary with real new/quiet counts; preserve approved Option A and delivery focus restoration.
- Raw evidence: Home loader fetches only `/v1/profiles/default` and the first page of that paper’s editions, then retains only the newest row. Edition list API exposes `composed_at`, `status`, `item_count`, and cursor pagination. Backend `test_quiet_day_writes_an_empty_ready_edition` establishes a quiet edition as a ready edition with no included items. Browser read status is not evidence of new composition.
- Scope blocker: no all-papers list endpoint was found in the current API routes. A count across all papers cannot be derived from the Home payload. Counting all issues composed today for the default paper is possible with existing paginated data, but is a different scope from counting papers on a multi-paper shelf. Need the user to choose that scope before implementing the summary; do not silently pick latest-only 0/1 counts.
- No product code or tests changed in this investigation. Greeting/layout implementation paused with the count semantics rather than shipping a fabricated summary. Existing validation results above remain historical, not new evidence.

### Approved scoped implementation
- User approved counting all editions composed today for the default/current paper, not all papers or unread editions. Scope question resolved.
- Loader follows every cursor, rejects malformed/cyclic pagination, preserves the latest edition on later-page failure and marks totals unavailable. It fetches the complete history because reader timezone is unknown during SSR; this is correct but adds requests for long archives.
- `summary.ts` counts nonempty/empty editions by calendar date. Missing dates or unknown counts yield unavailable, never zero. Greeting periods: morning 05–11, afternoon 12–16, evening 17–21, night 22–04.
- Home shows Welcome plus explicitly labeled UTC counts on SSR/initial hydration, then reader-local greeting/day on mount; a cleaned-up minute timer handles day/period rollover. Greeting retains the existing h1 focus target. Masthead/weather/navigation untouched.
- Verification: final frontend unit suite passed all 623 tests; git diff --check passed. make verify-fast passed (708 backend/harness tests, 6 skipped, 255 deselected; Svelte check zero errors/warnings). Home Playwright suite passed 40 tests in Chromium, including fixed reader timezone, calendar rollover, pagination through the real loader, delivery focus and no-JS access. Svelte autofixer found no issues, only the existing bind:this advisory retained for focus restoration. No Firefox evidence. Full verification remains blocked by the existing PostgreSQL prerequisite.
- Artifacts added: `frontend/src/routes/home/summary.ts`, `frontend/src/routes/home/summary.test.ts`. Updated Home loader, component, unit and browser tests.

## Delivery lifecycle follow-up results
- Implemented first Home entry per tab plus the existing one-shot post-auth/onboarding trigger. Opening another route first reserves the entrance until Home. Consume before playback, including reduced motion and interrupted delivery. Cached auth payloads are identified by the Home loader timestamp and retained in the tab record.
- Added layout-instance controller with guarded sessionStorage; no mutable server-global state. Existing server cookie, auth/onboarding flows, DeliveryScene timing, weather context and keyboard focus remain unchanged. Preserved the pre-existing username changes.
- Artifacts: `frontend/src/lib/delivery.ts`, `frontend/src/lib/delivery.test.ts`, root layout, Home component and `homepage.e2e.ts`.
- Final verification: `npm run check` passes; 627 frontend unit tests and all 214 Playwright tests pass after the final persistence adjustment. Home lifecycle/motion coverage is Chromium; the suite also includes existing WebKit cases, not Firefox. Both changed Svelte components pass autofixer issue checks; Home retains its existing focus-related bind:this advisory. `git diff --check` passes.
- `make verify-full` was rerun: fast prerequisite passed, then database tests failed with PostgreSQL connection errors (223 failed, 720 passed, 8 skipped, 122 errors). Final persistence adjustment was rechecked with the full frontend suites, not another DB gate.
- Limitations: blocked sessionStorage falls back to layout-instance memory, so hard reload cannot retain consumption. Browser-duplicated/restored tabs can inherit sessionStorage and are treated as the existing tab session. New independent tabs replay. Post-auth E2E injects the actual server marker; existing passing login/onboarding unit tests prove marker production, not a live PostgreSQL-backed signup journey.

## Masthead delivery reveal follow-up results
- Root cause: `.newsstand` isolation trapped the fullscreen delivery scene below the root masthead. Moved DeliveryScene immediately outside that surface while retaining its Home ownership, weather props and lifecycle callbacks. Its existing opaque scene and 700 ms opacity/visibility fade now cover and reveal both masthead and homepage; no independent timer or guessed transition was added.
- Added a Home hydration-decision attribute and root-layout CSS visibility guard for scripting-enabled, no-preference motion only. Delayed-hydration tests prove masthead/content are hidden before the decision; reduced-motion and no-JS content remain visible. This guard waits for successful hydration when scripting is enabled; it is not a JS-load-failure recovery mechanism.
- Existing tab/auth controller, server/auth code, DeliveryScene phase/timing, focus restoration and weather inertness unchanged. Username work untouched.
- Artifacts: `frontend/src/routes/home/+page.svelte`, `frontend/src/routes/+layout.svelte`, `frontend/src/routes/home/homepage.e2e.ts`.
- Claims: 23 targeted Chromium tests passed, then the final full frontend Playwright suite passed all 217 tests. All 627 unit tests passed. `make verify-fast` passed (708 backend/harness tests, 6 skipped, 255 deselected; Svelte check zero errors/warnings). Both changed Svelte components passed autofixer issue checks (existing Home bind:this focus advisory only); `git diff --check` passed.
- Paint-order probe explicitly includes the masthead in hit testing, proving the scene paints above it rather than relying on inertness to disguise stacking. Natural completion and keyboard skip preserve masthead inertness through the existing fade, then restore access/focus. Delayed script delivery covers the SSR/hydration boundary in normal and reduced motion.
- Engine evidence: new reveal/motion tests run in Chromium. Existing suite includes WebKit tests; no new WebKit reveal claim and no Firefox evidence. Manual Firefox check still required. Full repository verification was not rerun for this follow-up because the previously reproduced PostgreSQL blocker remains.

## Blockers

- PostgreSQL is unavailable; `make verify-full` cannot complete DB-dependent backend tests.

## Terminal Status
- **Current state:** BLOCKED — PostgreSQL is unavailable, so `make verify-full` cannot complete.
- **Next action:** Manually check delivery, greeting/summary and Option A in Firefox and rerun `make verify-full` when PostgreSQL is available. Delivery lifecycle and masthead reveal implementations pass full frontend suites and the fast gate; full repository verification remains blocked by PostgreSQL.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
