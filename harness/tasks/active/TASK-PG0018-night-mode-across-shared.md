---
id: TASK-PG0018
title: "Night mode across shared layout and home"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Provide persistent Auto/Day/Night appearance with solar switching and the reference night dashboard, while preserving all weather behavior and daytime appearance.

## Non-goals

No page-specific redesign outside Home, no lab panel, no changes to notebook appearance.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Apply shared background and navigation globally; preserve cream content and existing weather location and behavior.
- **Questions asked:** Owner confirmed shared-only treatment elsewhere and account persistence using existing weather location.
- **Beyond the ask:** Guard weather lifecycle, accessibility, transition boundaries and the unchanged day experience.
- **Raw material:** Prototype, existing weather provider, profile persistence, layout and delivery implementation.
- **Method and tools:** Extend existing contracts and use targeted unit, integration and browser tests with contrast and reduced-motion checks.
- **Independent proof:** Automated tests and browser verification of all 18 weather/time combinations at three widths.
- **Rewritten ask:** Implement the reference night treatment with persistent solar-aware appearance, preserving weather and day behavior, and verify the complete matrix and accessibility.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Implement independent solar theme state and persistent profile selection.
2. Port shared, dashboard, weather, delivery and copy treatments without changing day mode.
3. Verify timing, accessibility, persistence and the weather/viewport matrix.

## Progress
- 2026-11-09: Implemented solar theme, shared and Home night styles, weather and delivery variants, night copy, and browser-local Profile choice. Owner deferred account persistence until ADR acceptance.
- 2026-11-09: A combined delivery test exposed a non-fog accessory regression; fixed the selector and reran the combined frontend browser suite.
- 2026-11-09: Owner accepted ADR 0063. Implemented account appearance persistence, atomic opt-in import, client cache and optimistic updates. Independent review found an unresolved session-switch race between identity and preference requests.
- 2026-11-09: Owner approved a session-bound write precondition. GET returns an opaque token; PUT rejects missing or mismatched tokens before writing. Client discards stale intent and reloads without retry. Real PostgreSQL regression tests passed after the owner approved resetting the disposable test database.

## Recall
### 2026-11-09T15:18:28+00:00 api: none
### 2026-11-09T15:18:28+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-09T15:19:12+00:00 schema: INBOX, INBOX
### 2026-11-09T22:28:31+00:00 all: RULE-016, RULE-015, RULE-014, RULE-013, RULE-012
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Accepted ADR: docs/adr/0063-account-appearance-preference.md.
- Account appearance migration: backend/migrations/versions/20261109_0900_0020_appearance_prefs.py.
- Frontend theme and weather implementation: frontend/src/lib/weather/ and frontend/src/routes/+layout.svelte.
- Home and delivery: frontend/src/routes/home/.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npm run check
  result: pass, zero errors or warnings
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass, 1216 tests
- kind: command_ran
  command: npx playwright test src/routes/home/weather-matrix.e2e.ts src/routes/home/delivery-matrix.e2e.ts src/routes/home/shared-night.e2e.ts src/routes/home/night-visual.e2e.ts tests/solar-time.e2e.ts src/routes/profile/profile.e2e.ts --workers=2 --reporter=line
  result: pass, 96 tests including 54 weather/time/viewport cases and 18 normal-motion delivery cases

## Blockers
- Session-switch regression tests passed against the migrated PostgreSQL test database: 18 appearance tests passed.
- Real-backend cross-context login test requires a disposable account and a running real-backed server; only the fake-backend cross-context test was run.
- Latest make verify-full completed with 647 Playwright tests passed, 6 failed and 1 skipped. Three failures compare Sources scroll positions against non-equivalent historical captures; two Sources tests also fail on the previous commit. One shared-weather Home entry failure recurred while the delivery scene hid navigation.
- Matrix screenshots were not individually visually reviewed; automated tests do not establish complete WCAG contrast or pixel-identical day rendering across every route.

### Separate preexisting Sources follow-ups
- Navigation weather control: investigate the Sources navigation failure involving the weather control. It reproduced in 3 of 3 runs on both revisions; track and fix it separately from night mode.
- No-JS settings checkbox: investigate the Sources no-JavaScript settings failure where the checkbox click is intercepted. It reproduced in 3 of 3 runs on both revisions; track and fix it separately from night mode.

### Ready for manual verification
- Run the real-backend cross-context login test with a disposable account and a running real-backed server; record the result.
- Apply the account appearance migration to the development database before checking account persistence.
- Manually check appearance persistence with the same account in two browsers: change the appearance in one browser, then load or refresh the app in the other and confirm the saved choice appears. Record both browser names and results.
- These steps are outstanding. They do not establish that the full gate passed or that this task is ready for review.

## Terminal Status
- **Current state:** Session-switch tests passed against PostgreSQL; full gate completed with 6 Playwright failures; real-login cross-context verification remains outstanding.
- **Next action:** Resolve the classified browser failures and rerun the full gate and real-login cross-context test.
- **PR:**
- **Merge commit:**

## Verification

uv run pytest backend/tests/test_appearance_prefs.py backend/tests/test_appearance_contract.py -q: 18 passed on real PostgreSQL. Latest make verify-full failed: Playwright 647 passed, 6 failed, 1 skipped. Real-login Playwright remains outstanding.
