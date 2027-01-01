---
governs: backend/app/services/job_claims.py backend/app/services/job_completion.py backend/app/services/compose_publication.py backend/app/services/job_failures.py backend/app/services/job_cancel.py backend/app/services/worker_health.py backend/app/core/job_retry.py backend/migrations/baseline_indexes.py
verified: 2026-12-31
---

# Jobs, worker queue, and crash-safe publishing

The Daily Tea uses **PostgreSQL 17** as both its durable job queue and its publication store so self-hosting stays to a single database with transactional atomicity across queue claims, idempotency keys, and edition inserts.

The operating contract for worker ticks, fair claims, leases, retries, stale publication, typed failures, `job_requests` replay, cancellation, admission and the job-health snapshot is owned by [operating the engine](composition-engine-operating.md#workers-retry-and-stale-publication). This page covers the storage and publication design behind it. For API error shapes and request fields, see [auth and API](auth-and-api.md) and [API errors](api-errors.md). For table definitions and constraints, see [data model](data-model.md) §5 and [schema](schema.md).

## Why Postgres instead of a separate broker

Keeping the queue in Postgres avoids running Redis or Celery alongside the database and allows the worker to commit an edition bundle, record its `publication_requests` idempotency row, and enqueue follow-up ingest work inside **one ACID transaction**. The trade-off is scope: the design assumes **one worker process per database** (`RUN_WORKER=1` is required to start). `backend/app/services/job_claims.py` uses a global `pg_advisory_xact_lock(hashtext('dailytea.jobs.claim'))`, which keeps fairness exact at self-hosted scale but would become a contention point under heavy multi-worker fan-out.

## Optimistic, crash-safe publishing

Layout and rendering are CPU-heavy, so holding database locks during composition would block readers and writers. `backend/app/services/compose_publication.py` splits publishing into three phases:

```mermaid
sequenceDiagram
    participant W as Worker (compose_once)
    participant DB as PostgreSQL 17
    W->>DB: 1. BEGIN REPEATABLE READ READ ONLY
    DB-->>W: Owned paper, sources, pool, history, slot, proposed number
    W->>W: 2. Compose PagePlan, reader wire, artifact manifest (no DB lock)
    W->>DB: 3. Lock papers & jobs FOR UPDATE
    alt Fence & decision fingerprint match
        DB-->>W: Insert edition bundle + publication_requests + ingest job (atomic)
    else Stale input, number conflict (23505), or lost lease
        DB-->>W: Roll back cleanly; publication retries under the operating contract
    end
```

The final transaction verifies the fence and decision fingerprint before writing, so stale work never leaves a partial edition: unique conflicts on `editions_paper_id_number_key` or `publication_requests_pkey` and stale-input or lease-loss paths roll back without inserting an edition bundle. The retry bound, stale-publication reason codes and lease-loss behavior are owned by [operating the engine](composition-engine-operating.md#workers-retry-and-stale-publication).

## Database-enforced append-only history

Rather than relying on application conventions, `backend/migrations/baseline_indexes.py` installs a `BEFORE UPDATE ... EXECUTE FUNCTION guard_append_only()` trigger on **10 publication and history tables**:

- `editions`
- `item_versions`
- `edition_cuts`
- `edition_items`
- `edition_page_plans`
- `edition_plan_wire`
- `edition_pictures`
- `publication_requests`
- `qualifications`
- `qualification_matches`

Every `UPDATE` is rejected except explicitly allowed null-pointer transitions verified with `to_jsonb(OLD) - ... IS NOT DISTINCT FROM to_jsonb(NEW) - ...`. Corrections always append a new `item_versions` row or a new `editions` row.

## Limits

- Assumes one worker per database; scaling to multiple workers requires revisiting the global advisory lock on claim.
- Operational limits (such as the missing `job_requests` pruner) are owned by [operating the engine](composition-engine-operating.md#workers-retry-and-stale-publication).
- Key proof tests: `backend/tests/test_worker_fair_claims.py`, `test_job_queue.py`, `test_job_retry_db.py`, `test_publication_atomicity*.py`, `test_job_cancel_db.py`, and `test_job_contract.py`.
