---
id: TASK-U0003
title: "User-chosen paper schedule: days + local time, next run shown, lead-time ingest, catch-up once"
owner: "unchangingConstant"
branch: "ISSUE#17"
base: "2cd266dbc7cbcde186e7ec06e90d1bd73f4f6fab"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

A user sets a paper's schedule (weekdays + one local time, in their account
timezone) and sees the next compose time on paper settings and on the edition
page. The worker composes on that slot in the owner's local time, across DST
(gap: first valid instant after the gap; overlap: first occurrence). Ingest is
enqueued `ingest_lead_time_minutes` (default 15) before the slot; compose
runs at the slot and does not wait. After downtime the worker composes one
`catchup` edition and schedules the next future slot; no backfill.

## Non-goals

- Push, email or live "new edition" notifications.
- Free intervals, several times per day, per-paper timezones.
- Editing the account timezone.
- Per-source `schedule_override`.
- Full paper settings (name, layout, sources); only the schedule section.

## Definition
- **Beyond the ask:** Property-style tests over many timezones and every 2026
  DST transition, not one hand-picked date. Multi-worker safety: the scheduler
  claims due profiles with `FOR UPDATE SKIP LOCKED` and advances
  `next_compose_at` in the same transaction as the enqueue, so two workers
  cannot double-schedule a slot. Manual compose stops moving the schedule.
  Disabled users and archived papers are skipped. Docs updated where the spec
  was silent or contradicted (DST gap rule, who owns `next_compose_at`).
- **Raw material:** `docs/composition.md` §1, §6, §7, §8;
  `docs/user-flows.md` §2; `docs/data-model.md` (profiles, editions.trigger,
  jobs, Invariants); `docs/decisions.md` #6; `docs/extension-seams.md` item 7;
  `docs/auth-and-api.md` (scoping, 404 rule, disabled users);
  `docs/testing-and-deployment.md` (schedule tests). Code:
  `compute_next_compose_at` (`backend/app/services/compose.py:63`), its
  contradicting docstring, and `test_dst_gap_day_does_not_crash`, which only
  asserts "not None"; `work_tick` (`backend/app/worker.py:110`), which treats
  every job as a manual compose; `enqueue_compose` (`services/jobs.py`).
- **Method and tools:** Tests first (pytest, real Postgres) for the slot
  function, the scheduler tick with an injected clock, and the schedule API.
  `zoneinfo` only, no new dependency. Gap instant found from the fold=0/fold=1
  UTC bounds, which bracket the transition. Vitest for the frontend formatter
  and loaders; Playwright for the settings flow. `make verify-full`.
- **Independent proof:** `zoneinfo`/IANA tzdata transition instants as test
  oracles (gap result == transition instant; overlap result == fold=0);
  Postgres constraints (`editions_trigger_check`, `jobs_dedupe_active_uq`);
  the OpenAPI drift check; `make verify-full`.
- **Rewritten ask:** Add a schedule API (read/update days + time; timezone
  taken from the account; returns `next_compose_at`) and a scheduler tick
  in the worker that, per due paper, enqueues an ingest job at slot minus
  lead time and a compose job at the slot (`trigger=schedule`), or one
  immediate ingest+compose with `trigger=catchup` when the slot already
  passed, then advances `next_compose_at` to the next future slot. Fix the
  DST gap rule. Show the next compose time on a new paper settings page and
  on the edition page.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Slot function: fix DST gap (first valid instant after the gap), keep
   overlap = first occurrence; table tests over zones and transitions.
2. Jobs: add `kind` dispatch (`ingest_profile`, `compose`), payload carries
   `slot` and `trigger`; manual compose keeps its inline refresh.
3. Scheduler tick in `work_tick`: claim due profiles (`next_compose_at - lead
   <= now`), enqueue ingest + compose (or catch-up), advance
   `next_compose_at`, one transaction. Skip disabled users / archived papers.
4. `ComposeService.compose` stops writing `next_compose_at` (scheduler owns it).
5. Ingest skips sources fetched successfully within the lead window.
6. API: `GET`/`PUT /v1/profiles/{id}/schedule`; regenerate OpenAPI + TS client.
7. Frontend: `/papers/[slug]/settings` schedule form + next-run line; next-run
   line on the edition page.
8. Docs: composition.md §6/§7, user-flows.md §2.
9. `make verify-full`, captures, READY_FOR_REVIEW.

## Progress
- 2026-10-21: Interpretation agreed with user. Open decision 2 is settled in
  the repo (data-model.md:40, onboarding.md:19, slot function): days + local
  time, no interval. DST gap = first valid instant after the gap (user).
  One schedule per paper, account timezone (user). Next run shown on edition
  page and settings (user).
- 2026-10-21: User decisions: new /papers/[slug]/settings page (schedule
  only); DST gap fix stays under schedule schema 1 (bug fix, documented, no
  migration); scheduler alone owns next_compose_at; a scheduled compose that
  starts more than the lead time after its slot is labelled `catchup`.
- 2026-10-21: Implemented. Slot logic moved to pure `app/core/schedule.py`
  (DST gap -> transition instant; overlap -> first occurrence; UTC out).
  Scheduler tick `app/services/scheduler.py`; job kinds `ingest`/`compose` in
  `services/jobs.py`; worker dispatch in `worker.py`. One ingest job per paper
  (reuses bounded concurrent refresh) instead of the per-source jobs the docs
  sketched; docs updated. Catch-up grace = max(lead, 5 min) so lead 0 does
  not label every edition late. Schedule API GET/PUT; settings page; next
  edition line on the edition back page; home links to settings.
- 2026-10-21: Env repairs (no repo change): migrated test DB to head, `npm
  ci`, `playwright install chromium`. Dev DB left at migration 3.
- 2026-10-21: Issue #18 does not forbid a next-run line (only live widgets,
  counters, badges). The "no next-edition line" checks in edition.e2e.ts and
  EditionPage.render.test.ts meant "no link to a newer edition" (spec §6
  lists previous/next links). With user approval, narrowed both to assert no
  link to edition 43 and renamed them.

## Recall
### 2026-10-21T04:02:36+00:00 composition: none
### 2026-10-21T04:02:36+00:00 editions: none
### 2026-10-21T04:02:36+00:00 ingestion: none
### 2026-10-21T04:02:36+00:00 api: none
### 2026-10-21T04:02:36+00:00 frontend: none
### 2026-10-21T04:02:36+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- backend/app/core/schedule.py, backend/app/services/scheduler.py,
  backend/app/services/schedules.py, backend/app/api/v1/schedules.py
- backend/tests/test_next_compose_at.py (DST oracle over 7 zones),
  backend/tests/test_scheduler_db.py, backend/tests/test_schedule_api_db.py
- frontend/src/routes/papers/[slug]/settings/, frontend/src/lib/paper/schedule.ts,
  frontend/src/routes/papers/settings.e2e.ts
- openapi.json, frontend/src/lib/api/generated/client.ts (regenerated, no drift)
- docs/composition.md §1 §6 §7, docs/user-flows.md §2

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: 610 passed, 1 failed (test_readyz_reports_200_against_a_real_database: dev DB at migration 3, unrelated)
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (180 vitest, 43 playwright)
- kind: command_ran
  command: make docs-openapi (twice, cmp)
  result: no drift
- kind: criterion_met
  criterion: DST gap fires at the transition instant; overlap at first occurrence
  evidence: test_every_2026_transition (oracle bisects IANA offsets), 7 zones
- kind: criterion_met
  criterion: ingest at slot - lead; compose at slot, does not wait
  evidence: test_on_time_paper_ingests_early_and_composes_at_the_slot
- kind: criterion_met
  criterion: downtime gives one catchup edition, next future slot, no backfill
  evidence: test_missed_slots_give_one_catchup_and_the_next_future_slot, test_worker_down_for_days_composes_one_catchup
- kind: criterion_met
  criterion: next run shown on settings and edition page
  evidence: settings.e2e.ts, EditionPage.render.test.ts "the next scheduled edition"

## Blockers
- `make verify-full` stops on test_readyz_reports_200_against_a_real_database:
  the local dev DB is at migration 3. Needs `uv run python scripts/migrate.py`
  on the dev DB (user decision; not run).

## Terminal Status
- **Current state:** READY_FOR_REVIEW (gated on verify-fast). verify-full not
  gated: only test_readyz_reports_200_against_a_real_database fails, because
  the local dev DB is at migration 3 (see Blockers). Frontend unit + e2e and
  every other backend test pass.
- **Next action:** user opens the PR in the GitHub UI; then
  `harness task done TASK-U0003 --pr <URL>` and commit the task file.
- **PR:** https://github.com/dkhatod/thedailytea/pull/49
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
