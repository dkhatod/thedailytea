---
id: TASK-PG0042
title: "Archive real data discovery and implementation"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "54bad31fff06cd1650d066ebca30a3bdd657d339"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Build the requested Archive from real editions with calendar, shelf, list, local unread state and optional historical weather. Meet the requested accessibility, responsive and verification criteria.

## Non-goals

No saving, sharing, exporting, delivery animation, other page changes, unapproved contracts, migrations or database changes.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The mockup defines appearance and interactions, not production data. Current repository contracts, rather than the cited ADR number, determine availability.
- **Questions asked:** The owner approved the contract direction, loaded-edition-only unread counts and filtering, and backend/API and reader lookup changes. Schema changes, migrations, new dependencies and development database access still require approval.
- **Beyond the ask:** Preserve honest, bounded data access and verify accessible behavior on real rendered surfaces.
- **Raw material:** Archive mockup, route and API implementations, schemas, weather client, tests and theme tokens.
- **Method and tools:** Trace contracts and state, implement in the requested sequence after approval, and exercise browser interactions and contrast.
- **Independent proof:** Unit and Playwright tests, npm check, and inspected screenshots at the requested sizes and themes.
- **Rewritten ask:** Build the Archive against real data without invented metadata or unbounded history loads, with the specified interactions and independently verified accessibility.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Discover existing routes and contracts; propose an ADR and pause if needed.
2. After approval, implement the requested stages using accepted contracts.
3. Run the requested checks and capture the requested screenshots.
Classes at risk: boundary off-by-one, stale record, silent omission. Test date boundaries, changed local read state, and fetch failures at the consuming surface.

## Progress
- Discovery found that the papers collection described in the request is absent from this checkout. The current list has no date filter, archive totals, headline/source search, or preview metadata.
- The owner approved the contract direction in `docs/adr/0079-account-archive-discovery.md`.
- The owner chose browser-local unread counts and filtering limited to loaded editions, with clear scope; markers must not leave the browser.
- The owner authorized backend/API changes and the old-reader lookup outside the original path restriction.
- Historical weather uses the currently saved location, not the location where an edition was read or printed.
- Stages (a) and (b): bounded initial/month loading, empty/loading/error views, calendar, and drawer implemented and exercised.
- Stages (c)–(e): list, search, filters, shelf, bounded catch-up, and local unread handling implemented and exercised.
- Stage (f): optional historical weather fetches use the saved location and cache by month and coordinates during the preference session; unavailable weather is omitted.
- Stage (g): shared paper tokens, responsive calendar, keyboard controls, focus restoration, and reduced-motion CSS added. The fixture browser audit found no automated contrast violations.
- The reader-number lookup and the shared summary query were extracted into focused modules. The Archive route delegates its surface to `ArchiveView.svelte` to respect the recorded file budgets.
- The browser caches complete month results for the page lifetime. It caches historical weather by coordinates and month until weather preferences are invalidated. List pages are fetched on demand.
- The isolated Playwright fixture exercises the app without touching the development database. The disposable test database covers ownership, date boundaries, literal search, printed metadata, and reader lookup beyond 500 editions.

## Recall
### 2026-12-02T04:34:13+00:00 layout: none
### 2026-12-02T04:34:13+00:00 api: INBOX, INBOX, INBOX
### 2026-12-02T04:44:22+00:00 schema: INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0079-account-archive-discovery.md` (accepted contract direction and loaded-edition unread scope).
- Screenshots are in `frontend/test-results/archive.e2e.ts-capture-arc-73d47--requested-sizes-and-themes/`; they use test fixture data.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Archive loading, search, local unread, weather ranges, and reader lookup have focused unit coverage | `cd frontend && npm run test:unit -- --run src/routes/archive/archive.test.ts src/routes/archive/weather.test.ts src/lib/server/editions.test.ts` | 42 passed | Does not prove a live backend or visual appearance |
| Owned archive queries and an old reader URL work against the disposable database | `uv run pytest backend/tests/test_archive_api.py backend/tests/test_archive_printed_api.py backend/tests/test_edition_lookup_api.py -q` | 3 passed | Does not measure production-scale query performance |
| Calendar, drawer, search, unread, catch-up, empty, loading, error and no-location flows work in Chromium | `cd frontend && npx playwright test --config src/routes/archive/playwright.config.ts` | 12 passed with a locally supplied axe-core script | Fixture data, not a production account |
| Archive text contrast is checked on the rendered day and night surfaces | `cd frontend && npx playwright test --config src/routes/archive/playwright.config.ts` with `ARCHIVE_AXE_JS` set | No axe color-contrast violations at 375, 768, or 1280px. Manual screenshot samples for indeterminate cases: 11.16:1 to 15.92:1 | Automated checks do not prove contrast for every possible future weather backdrop or paper accent |
| Changed backend boundaries satisfy import rules | `uv run lint-imports` | 5 import contracts kept | Does not prove unrelated modules pass the full gate |
| Frontend types check | `cd frontend && npm run check` | 0 errors and 0 warnings | Does not prove browser behavior |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- `scripts/check_sizes.py` reports eight over-budget files outside this work in source and Substack areas. Do not change those unrelated files. The task cannot pass the repository-wide gate until those existing budgets are resolved.
- Stop before any schema change, migration, dependency addition, or development database access.

## Terminal Status
- **Current state:** Implementation, requested screenshots, and focused checks complete. Repository-wide gate blocked by unrelated size-budget failures.
- **Next action:** Resolve the eight unrelated size budgets separately, then run the required full gate.
- **PR:** None.
- **Merge commit:** None.

## Verification

Focused checks are recorded above. `make verify-full` has not passed; `uv run python scripts/check_sizes.py` reports eight unrelated budget failures.
