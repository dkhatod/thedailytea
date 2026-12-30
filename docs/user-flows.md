---
governs: backend/app/api/v1/onboarding.py backend/app/api/v1/onboarding_shapes.py backend/app/services/onboarding.py backend/app/services/onboarding_prepare.py backend/app/services/onboarding_setup.py backend/app/services/job_enqueue.py backend/app/services/jobs.py backend/app/core/job_keys.py backend/app/worker.py backend/app/api/v1/sources.py backend/app/api/v1/source_shapes.py
verified: 2026-12-30
---

# Request flows

How a reader action moves through SvelteKit, FastAPI, the worker and the database. Publication and reading live in [composition engine](composition-engine.md); invariants live in [data model](data-model.md).

## Onboarding

Opening `/onboarding` calls the idempotent `GET /v1/onboarding/paper`, which creates the default paper and its starter sources only when the account has no live paper; an existing, restored or cleared paper is returned untouched. Each followed source is filed under its declarative default section home and the paper's sections derive from those followed homes ([onboarding](onboarding.md#default-sections-and-source-routing)). Each creating call captures one UTC instant from `app.services.clock` for the schedule, next slot and source follows ([Time and the press clock](composition-engine.md#time-and-the-press-clock)). `POST /v1/onboarding` saves the reader's selection, sets `users.onboarded_at` and reuses or queues the first compose with dedupe key `compose:{user}:{profile}:onboarding` and `first_edition: true`. A selected id outside `shown`, or a shown id not on the paper, is 404. Login sends accounts with no live paper to onboarding; once a paper exists, login opens Home. Full contract: [onboarding](onboarding.md).

## Add a source and press

Stopping a follow deletes only one paper's link; stale delete 404 reconciles as already removed, and Undo or following an existing source restores the link through `POST /v1/papers/{paper_id}/sources/{source_id}`, which requires a live owned source and answers 404 otherwise.

Adding a source writes configuration only through one of the per-type add routes: `POST /v1/sources/substack`, `POST /v1/sources/feed`, `POST /v1/sources/plugin` or `POST /v1/sources/recipe` (each takes its own body plus optional `paper_id`, `verify` and `tags`; there is no collection-wide add route); a new link's empty home is seeded from its source taxonomy path; the API process never fetches. With `verify` on (the default), the route asks the worker to fetch the new source once before keeping it. A manual fetch queues `fetch_source_now` with `trigger: "manual"`. The worker fetches: on an empty pool a manual press refreshes before composing; on a non-empty pool it composes the pool as it stands and queues a background `ingest` job. Sources whose stories or pictures are still owed are named in the edition's `source_snapshot`. A failing source records its own run row and never fails the edition or another source. `work_tick` resolves one UTC instant (`app.services.clock`) and reads one `SchedulerPolicy` (`app.core.scheduler_policy`) per tick; scheduled slots, catch-up grace and `next_compose_at` are in [Time and the press clock](composition-engine.md#time-and-the-press-clock).

## Read an edition

The reader route `/papers/{slug}/editions/{number}` loads the edition and its projected plan. `GET /v1/editions/{id}/plan?frame=a4[&page=n]` and `/plan/wire` serve the reader projection from the stored manifest-bound wire slice for both gzip and identity, and the frontend proxy buffers that representation and answers it with its strong ETag and 304 only after the complete non-empty bytes match the declared encoding and ETag; an empty, aborted or mismatched upstream body is a non-cacheable 502, never an immutable 200. The stored plan row is the judge's record; the reader never draws judge fields.

## Scope and errors

See [auth and API](auth-and-api.md) for scoping, 404 responses and the admin boundary.
