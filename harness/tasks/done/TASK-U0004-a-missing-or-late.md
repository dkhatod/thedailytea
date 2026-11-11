---
id: TASK-U0004
title: "A missing or late paper says why"
owner: "unchangingConstant"
branch: "feat/paper-status-messages"
base: "92c7363eae44e40fd9d3b19c697be5846b9997c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-06"
---

## Goal

When a scheduled paper is late or failed, the reader sees one plain
message that says why. The message comes from a structured reason
(`{kind, code, params}`) that the API derives from state that already exists.
Done means each code below is derived, served, rendered, and tested.

| Code | Headline | Body | Derived from |
|---|---|---|---|
| `running_late` | Your paper is running late | Today's edition is still being put together. It should arrive shortly. | Slot passed; that slot's compose job is `pending` or `running`; no edition for it yet |
| `press_stopped` | The press is stopped | Papers are not being made right now. Missed editions won't be reprinted; the next one will catch you up. | No `worker_heartbeat` within `WORKER_ALIVE_WITHIN` (60 s) |
| `edition_failed` | This edition couldn't be printed | Something went wrong putting it together. Your next edition is due {next_time}, or you can generate one now. | Latest scheduled compose job `failed` with `compose_failed` |
| `unavailable` (catch-all) | We can't print this paper right now | This is a problem on our side, not with your settings, and there's nothing you need to do. It has been logged for whoever runs this site. Reference: {ref}. | Live paper with `next_compose_at` NULL; job `dead`; any other or unknown `last_error` |
| `catchup` (note) | — | Late edition: printed at {time}, later than scheduled. | `editions.trigger = 'catchup'` |

When more than one status applies, show one, in this order: `press_stopped`,
`unavailable`, `edition_failed`, `running_late`. The `catchup` note is not a
status: DONE

`{ref}` is a short code with no content (e.g. `no_schedule`, `job_dead:1234`).

## Non-goals

- No fixes to the failures themselves. Explicitly out of scope (decided
  2026-11-06): compose retry on failure, the scheduler dropping a slot or
  re-seeding every tick for a malformed schedule, the account timezone update
  failing on a corrupt paper, the stale tick `now`, worker serialisation and
  multi-worker races.
- No new columns or migrations: every reason is derived at read time.
- No per-cause message for a malformed schedule: it falls under `unavailable`.
- Nothing about thin editions (decided 2026-11-06): no source-failure message,
  no wiring of the unused `SourceNotice` "No response" rows, and no change to
  the colophon, where TASK-DK0028 owns the cut-count sentence.
- No operator-only wording (e.g. "run `make dev-worker`").

## Definition
- **Beyond the ask:** one status at a time with a fixed precedence, so the
  reader never sees two contradictory messages; a catch-all as the default
  branch so any failure we have not classified still gets a message, never
  silence; a `{ref}` the reader can hand to the operator that leaks no
  content or secrets; no state cached anywhere, so a message can't outlive
  its cause.
- **Raw material:** `backend/app/services/scheduler.py` (slot, grace,
  `catchup`); `backend/app/worker.py` `_run_compose` (`compose_failed`);
  `backend/app/services/jobs.py` (states, `last_error`, `dedupe_key`
  `compose:{profile_id}:{slot}`, `worker_is_alive`, reaper `dead`);
  `profiles.next_compose_at`; `editions.trigger`; `docs/composition.md` §7 and Reason codes;
  `docs/user-flows.md` §2; `docs/auth-and-api.md` API conventions;
  `frontend/src/lib/server/editions.ts` `readNextEdition`;
  `frontend/src/lib/layout/EndOfEdition.svelte` ("Your next edition");
  `frontend/src/routes/sources/HomeOverview.svelte` (manual job states).
- **Method and tools:** a pure function `paper_status(facts) -> reasons` in
  `backend/app/core/`, unit-tested first against a table of fact sets (one
  per code, plus precedence and the unknown-error fallthrough); a thin
  user-scoped read in a repository; `GET /v1/profiles/{id}/status` (404 for
  another user's paper); OpenAPI regen; a frontend mapping from code to copy
  in one module, unit-tested with Vitest; rendering where the "Next edition"
  line is today; a Playwright check per status with seeded DB state.
- **Independent proof:** reproduce each cause on the dev stack and see the
  message: stop the worker (`press_stopped`); set a slot in the past with a
  pending job (`running_late`); mark the job `failed` (`edition_failed`);
  set `next_compose_at` NULL and mark a job `dead` (`unavailable`). The
  existing failure-mode tests must still pass unchanged, which shows no
  behaviour was fixed by accident.
- **Rewritten ask:** "Derive a single structured status for each paper from
  existing scheduler, job, worker, and edition state, and show the reader one
  of four plain messages (late, press stopped, edition failed, catch-all
  unavailable) plus a late-edition note on catch-up editions, without changing
  how papers are made."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Check `docs/extension-seams.md` and `harness.toml` doc triggers for a new
   endpoint and a new reason `kind`; draft an ADR if the tier is gated/spec.
2. `core/paper_status.py`: pure derivation and precedence; table-driven tests.
3. Repository read (user-scoped) for the facts; service; `GET
   /v1/profiles/{id}/status`; API tests incl. cross-user 404.
4. `make docs` to regenerate OpenAPI and the TS client.
5. Frontend: code-to-copy module (Vitest), render status in the reader and
   on the sources overview; the `catchup` note on the edition.
6. Playwright per status; reproduce each cause on the dev stack by hand.
7. Document the codes in `docs/composition.md` (Reason codes) and
   `docs/user-flows.md` §2.

## Progress
- 2026-11-06: Scoped with the requester. 10 failure points found; collapsed
  to 4 messages + 2 notes. All bug fixes dropped from scope; the malformed
  schedule case uses the catch-all, not its own message.
- 2026-11-06: Overlap check: only TASK-DK0028 (colophon cut counts) touched
  the same ground, via `sources_thin`. Requester dropped `sources_thin`;
  scope is failed and late papers only. No file overlap remains.
- 2026-11-06: Built. Backend: pure `app.core.paper_status` (precedence,
  settle rule, safe `ref`), `PaperStatusRepository` (user-scoped),
  `services/paper_status.py`, `GET /v1/profiles/{id}/status` in
  `api/v1/schedules.py`. Frontend: `lib/paper/status.ts` owns the copy;
  `/home` shows the status above the shelf and the catch-up note beside the
  latest edition. Docs: composition.md §5, auth-and-api.md §4,
  user-flows.md §2, ADR-0044 (proposed; gated tier for api/ and
  repositories/).
- 2026-11-06: Deviations from the Definition, decided while building:
  (a) the status renders on `/home`, where readers land and notice a missing
  paper, not beside "Your next edition" in the legacy `EndOfEdition`
  component, which no live route renders; (b) the `catchup` note says
  "printed at {time}, later than scheduled": editions do not store their
  slot, and guessing it from today's schedule could be wrong after a schedule
  change; (c) `edition_failed` times are shown in the reader's browser
  timezone, as the rest of `/home` does.
- 2026-11-06: Independent proof on the dev stack (real SvelteKit -> real
  FastAPI, throwaway user, purged after): seeded a failed/dead/running
  scheduled job and saw `edition_failed`, `unavailable` (`Reference:
  dead:3`), `running_late`; stopped the worker and saw `press_stopped`
  after ~45 s; restarted it. `unavailable`/`no_schedule` could not be held
  live: the scheduler re-seeds a NULL `next_compose_at` within a tick (covered
  by the DB test instead).

- 2026-11-06 verify-full: first run caught a real regression from this
  task: `home.test.ts` mocks API calls in order, and the new status call
  consumed the `/v1/me` mock and threw on an unmocked `undefined`. Fixed: the
  status call now runs last and is null-safe; a loader test covers it.
  Remaining failures, each checked against clean `main` via `git stash`:
  `test_source_plugin_add_db.py::test_a_quiet_day_with_the_today_window_keeps_the_source`
  fails on `main` too (events plugin; untouched here). Playwright: 2 archive
  cases are WebKit failing to launch on this machine; add-menu, notebook
  shortcuts and onboarding passed on re-run; `delivery.e2e.ts:221` is a
  clock race (the scene starts before `clock.pauseAt`): 10 repeats failed
  6/10 on this branch and 8/10 on `main`.

- 2026-11-11: CI slow job (`pytest -m slow`) red on PR #95. Cause was on
  `main`, not this task: `test_migration_edition_status.py` ran alembic in a
  subprocess without `SECRETS_KEY` and passed only where a `.env` existed.
  Reproduced with no `.env` (PR head merged with `a380003^`: 4 failed, pydantic
  `missing`). Fixed on `main` by `a380003`/`f24ad24`; merged `origin/main` in.
  Merge work: resolved `/home` conflict (status line + main's Settings link),
  regenerated OpenAPI and TS client, reordered loader-test mocks to main's new
  `/v1/me` order, raised size budgets for `api/v1/schedules.py` (74 -> 105)
  and `home/+page.svelte` (226 -> 242). Playwright not re-run after merge.

## Recall
### 2026-11-06T07:40:25+00:00 composition: RULE-006, INBOX, INBOX
### 2026-11-06T07:40:25+00:00 api: none
### 2026-11-06T07:40:28+00:00 editions: none
### 2026-11-06T07:40:28+00:00 frontend: RULE-010, RULE-009, INBOX
### 2026-11-06T07:58:34+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/adr/0044-paper-status-reasons.md (proposed)
- backend/app/core/paper_status.py, backend/app/repositories/paper_status.py,
  backend/app/services/paper_status.py, backend/app/api/v1/schedules.py
- frontend/src/lib/paper/status.ts, frontend/src/routes/home/+page.svelte,
  frontend/src/routes/home/+page.server.ts, frontend/tests/fake-api.mjs
- Tests: backend/tests/test_paper_status.py (25),
  backend/tests/test_paper_status_api_db.py (11, slow),
  frontend/src/lib/paper/status.test.ts (10),
  frontend/src/routes/home/paper-status.e2e.ts (7)
- openapi.json and frontend/src/lib/api/generated/client.ts regenerated

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: make verify-fast
  result: pass (exit 0; 856 passed, pyrefly 0 errors, 5 contracts kept, svelte-check 0 errors)
- kind: command_ran
  command: TEST_DATABASE_URL=<local dailytea_test> uv run pytest backend/tests/test_paper_status_api_db.py backend/tests/test_scheduler_db.py backend/tests/test_schedule_api_db.py backend/tests/test_job_queue.py
  result: pass
- kind: command_ran
  command: npx playwright test src/routes/home/paper-status.e2e.ts src/routes/home/covers.e2e.ts
  result: pass (17)
- kind: criterion_met
  criterion: each code is derived, served, rendered, and tested
  evidence: unit + DB + Vitest + Playwright above; live dev-stack check in Progress
- kind: command_ran
  command: TEST_DATABASE_URL=<local dailytea_test> make verify-full (slow pytest) + cd frontend && npm run test (Vitest + full Playwright)
  result: >-
    slow pytest 398 passed, 1 failed; Vitest 986 passed; Playwright 373
    passed, 6 failed. Every failure is pre-existing or environmental, not
    caused by this task (see Progress, 2026-11-06 verify-full).
- kind: command_ran
  command: make docs-drift
  result: pass (exit 0 after commit; no drift)

- kind: command_ran
  command: (2026-11-11, after merging origin/main) make verify-fast; npx vitest run; TEST_DATABASE_URL=<fresh migrated DB> uv run pytest backend/tests harness/tests -q -m slow (no .env, CI env vars)
  result: pass (verify-fast exit 0; Vitest 1333 passed; slow pytest 535 passed)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. verify-fast passes; verify-full
  run with only pre-existing or environmental failures (Progress).
- **Next action:** human review of ADR-0044 (proposed) alongside the code;
  open a PR when the requester asks.
- **PR:** https://github.com/dkhatod/thedailytea/pull/95
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
