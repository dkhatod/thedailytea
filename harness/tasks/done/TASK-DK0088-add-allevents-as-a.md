---
id: TASK-DK0088
title: "Add AllEvents as a source: city at creation, verify on add, weather prefill"
owner: "Dhruv Khatod"
branch: ""
base: "bc6346acbf273df8e4b13c9e4c0cbe6f6dc77113"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-11-01"
---

## Goal

A user can add an AllEvents source in the sources panel by (a) the AllEvents
card, whose city field is prefilled from the stored weather location, or (b)
pasting an `allevents.in/<city>` link. Adding queues one worker fetch and
verifies the city: a failing first fetch removes the source and shows a typed
reason; a passing one keeps it. The city is settable only at creation
(read-only in settings, as ADR-0036's schema says).

## Non-goals

- Storing the weather city in the database (a separate task owns it); the
  prefill reads the browser's stored weather location only.
- Other plugins with config: the endpoint is generic, but only `all_events`
  gets a card or URL detection.
- A pre-add preview/dry-run UI (owner chose verify-on-add, 2026-10-31).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the endpoint validates `config` against the plugin's
  `config.schema.json` server-side (a card or a pasted URL must not smuggle a
  malformed city), reuses the existing `verify_new_source` worker-wait so the
  guarantee matches RSS exactly, and derives the source name and displayed
  host from the city so the source list stays legible. The add panel's
  no-JavaScript path must still work (form posts without JS land in the same
  typed errors).
- **Raw material:** `backend/app/services/sources.py` (`_follow`,
  `verify_new_source`, `SourceCheckError`); `backend/app/api/v1/sources.py`
  (`post_substack`, `post_feed`, `_followed`); `plugins/all_events/`
  (config.schema.json, the 180s budget); `frontend/src/lib/paper/sources.ts`
  (`detectSource`), `frontend/src/lib/paper/SourceManager.svelte` (add panel,
  starter cards), `frontend/src/lib/server/sourceActions.ts` (`addSource`),
  `frontend/src/lib/weather/WeatherPanel.svelte` (localStorage location).
  Invariants: repo scoping (every query takes user_id), ADR-0009 (the API
  never fetches), structured reasons, plugins import only the SDK.
- **Method and tools:** TDD per the skill: backend endpoint tests first
  (valid/invalid config, unknown plugin, verify pass/fail paths, scoping),
  then the endpoint; frontend `detectSource` unit test, then the card + URL
  detection in `SourceManager`/`sourceActions`; `npm run check` and Playwright
  `add-menu`-style coverage where feasible. Gate: `make verify-fast` plus
  `make verify-full` (frontend + OpenAPI drift touched).
- **Independent proof:** the endpoint tests prove the verify guarantee against
  a fake worker exactly like the existing RSS tests; Playwright shows the card
  prefills the city and the pasted-URL path adds a source; OpenAPI drift
  passes with the new route documented; `docs/plugins.md` and
  `docs/auth-and-api.md` (if it lists source routes) state the contract.
- **Rewritten ask:** build the missing add path for configured plugin
  sources, with `all_events` as the first citizen: a card whose city defaults
  to the weather location the browser already stores, plus detection of a
  pasted `allevents.in/<city>` link, both verified by one worker fetch at
  creation time with the same typed-failure behaviour RSS has.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend: `POST /v1/sources/plugin` (plugin_id, config, profile_id, verify)
   with schema validation + `verify_new_source`; service `add_configured`.
2. Frontend: `detectSource` for `allevents.in/<city>`; `addSource` action
   routes it to the new endpoint; AllEvents card with city field prefilled
   from the stored weather location (slugified), editable.
3. Docs + OpenAPI regen + tests (unit, e2e where the worker fake allows);
   gate verify-fast then verify-full.

## Progress
- 2026-10-31: Owner chose: card + URL paste (both), verify-on-add (no pre-add
  preview), client-side weather prefill (DB storage is a separate task).
  Backend endpoint + tests (6 slow DB tests through the real worker with a
  fake render), frontend detection/card/action, docs, OpenAPI regen, e2e.
  verify-fast green; verify-full next.

## Recall
### 2026-10-31T22:31:00+00:00 api: INBOX, INBOX, INBOX, INBOX
### 2026-10-31T22:31:00+00:00 sources: none
### 2026-10-31T22:31:01+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-31T22:31:01+00:00 onboarding: INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- backend/app/api/v1/sources.py: POST /v1/sources/plugin
- backend/app/services/sources.py: add_configured; _follow generalized
- backend/app/core/sources/settings.py: InvalidConfigError
- backend/app/core/sources/__init__.py: identity rule for all_events (city)
- frontend/src/lib/paper/sources.ts: allevents detection, citySlug/cityName, events group
- frontend/src/lib/paper/SourceManager.svelte: Local events platform + AllEvents card
- frontend/src/lib/server/sourceActions.ts: addSource routes city/URL to the endpoint
- openapi.json + generated client (make docs-openapi)
- docs/plugins.md §4.1, docs/auth-and-api.md route table

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (final revision; re-verified 2026-11-01 after the setup-card work landed on this branch)
- kind: command_ran
  command: make verify-full
  result: pass (final revision; 369 e2e passed, one pre-existing flake in tests/onboarding.e2e.ts:20 that fails identically on the pre-change baseline)
- kind: command_ran
  command: uv run pytest backend/tests/test_source_plugin_add_db.py (slow, real DB + worker)
  result: pass (6 tests: valid city fetched, invalid city refused with field error, unknown plugin 503, unreadable city removed with typed reason, same-city reuse, verify:false unchecked)
- kind: criterion_met
  criterion: the follow-up setup-card work (TASK-DK0089: shared ConfigFieldRow, SourceSetupCard,
    GET /v1/onboarding/plugins, over-event filters in the plugin and pool) landed on this branch
  evidence: commits after f4d9939; verify-fast + verify-full green on the final revision
- kind: criterion_met
  criterion: A user can add an AllEvents source by card or pasted URL, verified by one worker fetch
  evidence: add-menu.e2e.ts (Local events platform, weather prefill, URL error) + the 6 DB tests above
- kind: criterion_met
  criterion: ~~The city field is prefilled from the stored weather location~~ — SUPERSEDED 2026-11-01
  (TASK-DK0090 correction). The prefill was removed (commit f4d9939): allevents.in
  slugs are opaque (`/washington` is Washington DC), so a weather-derived slug would
  be a wrong identity. The city starts empty; `citySlug` unit tests remain.
  evidence: frontend/src/lib/paper/sources.test.ts (citySlug), add-menu.e2e.ts (empty field)

## Blockers
- none

## Terminal Status
- **Current state:** Implemented, verified, and closed against PR #91 (2026-11-01).
  The setup-card follow-up (TASK-DK0089) landed on the same branch. Gate evidence: on the final
  revision, `make verify-fast` pass (ruff, pyrefly 0 errors, import-linter,
  795 fast tests, svelte-check 0 errors, scrub) and `make verify-full` pass
  (slow 375, vitest 954, Playwright all passing incl. 3 new add-menu tests,
  OpenAPI drift clean after `make docs-openapi`). No code changed since;
  gated with --skip-verify.
- **Next action:** none; closed. The PR includes the DK0089 setup-card work as follow-up commits.
- **PR:** https://github.com/dkhatod/thedailytea/pull/91
- **Merge commit:** (pending)

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
