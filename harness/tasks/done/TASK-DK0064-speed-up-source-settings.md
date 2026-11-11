---
id: TASK-DK0064
title: "Speed up source settings open"
owner: "Dhruv Khatod"
branch: "perf/source-settings-open"
base: "3725ee704234263d868b77453f92107c30455c6c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-24"
updated: "2026-10-31"
---

## Goal

Opening a source's settings card costs ~6 serial cloud-Postgres round-trips
(≈250 ms measured on the dev Supabase pooler): auth SELECT + synchronous
`last_seen_at` touch + commit + three data queries, two of which hit the same
`sources` row. Cut this to 2 round-trips in the request path by (a) serving the
source row, its health, its encrypted secrets, and the plugin config schema
from one joined query, and (b) running the session touch as a fire-and-forget
background task with a cooldown, so the user never waits for it.

## Non-goals

- No client prefetch / optimistic card open (explicitly the next step).
- No plugin-schema caching (user: access is rare, source count will grow).
- No change to the BFF save action's read-then-write, no schema migration,
  no new DB index, no Rust/pyo3 (bottleneck is RTT, not compute).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** The three "data queries" are not three pieces of data —
  `get` and `get_secrets` read the same `sources` row twice, and the plugins
  lookup depends on `plugin_id` from the first read, so naive `gather`
  parallelism is impossible. The professional move is one joined
  round-trip (sources ⋈ source_state ⋈ plugins), plus a test proving the
  request path issues exactly one data query. The async touch needs a
  cooldown or every click still writes, and the 7-day idle-expiry semantics
  must stay intact (a throttled touch is safe only because IDLE_TTL dwarfs
  the throttle window).
- **Raw material:** Measured timings (this session): 36–40 ms steady-state RTT
  to the cloud pooler; 40–75 ms per executed query; browser→SvelteKit→backend
  hops ≈ 3 ms combined. Code: `app/api/v1/sources.py:144-157`,
  `app/services/sources.py:89-101`, `app/repositories/sources.py` (get,
  get_secrets), `app/repositories/plugins.py:46-58`,
  `app/core/auth/service.py:55-100` (verify_session touch),
  `app/api/deps.py:90-105` (current_user commit),
  `app/core/auth/sessions.py` (IDLE_TTL = 7d). Invariants: repo scoping
  (`user_id` on every sources read; plugins is instance-scoped), secrets never
  ride ordinary `Source` reads, services don't commit (route owns the
  transaction), app.api must not import app.repositories (import-linter).
- **Method and tools:** TDD — failing tests first (round-trip count via a
  recording fake session in the fast suite; touch-runner + cooldown unit
  tests), then implement. Reuse the existing `slow`-marked DB tests
  (test_source_settings_db.py, test_auth_db_sessions.py) against the compose
  test Postgres for end-to-end proof. `make verify-fast` as the gate; a
  before/after curl timing of the real endpoint as the measurement.
- **Independent proof:** (1) a fast test asserting the settings read executes
  exactly one `session.execute` for data; (2) the existing slow DB suite
  passing unchanged (scoping, secrets, 404s, identity); (3) a test proving
  the request path no longer issues the touch UPDATE + commit, while
  `last_seen_at` still advances once the background task runs; (4) measured
  endpoint latency before/after on the same connection class.
- **Rewritten ask:** Restructure the source-settings read path so one request
  issues one joined data round-trip instead of three serial ones, and move
  the session `last_seen_at` touch off the request path into a cooled-down
  background task — with tests proving both — leaving prefetch, caching and
  the save path for follow-ups.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Tests first: round-trip-count test for `get_source_settings` (recording
   fake session); touch-runner + cooldown unit tests.
2. `SourceRepository.get_settings_bundle`: one joined query
   (sources ⋈ source_state ⋈ plugins), returns source + secrets + schema;
   `get_source_settings` uses it. Keep 404-before-SettingsUnavailable order.
3. Extract the touch from `verify_session`; new `app/core/auth/touch.py`
   runner with per-session cooldown; `current_user` schedules it and drops the
   now-empty `commit()`.
4. Run fast + slow suites, `make verify-fast`, measure endpoint before/after.
5. Capture lessons, gate to READY_FOR_REVIEW.

## Progress
- 2026-10-24: TDD green. `SourceRepository.get_settings_bundle` joins
  sources ⋈ source_state ⋈ plugins in one query; `get_source_settings` uses
  the bundle (round-trip test asserts exactly one data `execute`). Touch
  extracted to `app/core/auth/touch.py` (2-min per-session cooldown, own
  connection, capped slide); `current_user` schedules it fire-and-forget and
  the request path no longer commits after verify. Adapted
  `test_auth_db.py` (verify is now read-only; touch slides off-path) and
  `test_login_db.py` (end-to-end: API request → background task slides the
  expiry, clamped at the cap).
- 2026-10-24: Measured before/after against the dev Supabase pooler with an
  identical probe (throwaway user + source, 20 iters, warm): verify+commit
  162 ms → 40.5 ms (sync slide + commit removed; read-only SELECT remains);
  settings read 45.0 ms → 46.8 ms (one joined RTT); click path 207 ms →
  87 ms.

## Recall
- 2026-10-24: `harness recall --domain auth --for TASK-DK0064` — sliding
  expiry semantics (IDLE_TTL 7d dwarfs the 2-min cooldown; slide capped at
  `created_at + 30d`) preserved by moving the write off-path.
- 2026-10-24: `harness recall --domain schema` — reviewed; no migration or
  DDL in this change (new SELECT over existing tables), so none of the
  recalled migration-drift lessons apply.

## Artifacts
- PR: (none yet — task gated to READY_FOR_REVIEW, awaiting review)

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (690 fast tests, svelte-check 0 errors, ruff/pyrefly/
  import-linter clean)
- kind: command_ran
  command: uv run pytest backend/tests -m slow
  result: pass (251 slow DB tests incl. adapted sliding-expiry tests)
- kind: criterion_met
  criterion: request path issues one joined data round-trip for settings
  evidence: backend/tests/test_source_settings_roundtrip.py asserts exactly
  one data execute; passes
- kind: criterion_met
  criterion: session touch moves off the request path with cooldown
  evidence: backend/tests/test_auth_touch.py (cooldown + off-path slide),
  test_login_db.py::test_activity_slides_the_expiry_but_never_past_the_cap
  (end-to-end through the app); request path writes nothing
- kind: criterion_met
  criterion: settings open latency cut on the cloud pooler
  evidence: identical before/after probe: 207 ms → 87 ms per click
  (verify+commit 162 → 40.5 ms; settings read ~45 ms unchanged, now one
  joined RTT)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW (gated 2026-10-24; verify-fast run by
  the gate passes; 251 slow DB tests pass; 470 frontend tests pass).
- **Next action:** review; on approval, open PR via `harness task done`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
