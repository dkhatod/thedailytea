---
governs: backend/app/services/job_claims.py backend/app/services/job_completion.py backend/app/services/compose_publication.py backend/app/services/job_failures.py backend/app/services/job_cancel.py backend/app/services/worker_health.py backend/app/core/job_retry.py backend/migrations/baseline_indexes.py
verified: 2026-12-31
---

# Jobs, worker queue, and crash-safe publishing

The Daily Tea uses **PostgreSQL 17** as both its durable job queue and its publication store so self-hosting stays to a single database with transactional atomicity across queue claims, idempotency keys, and edition inserts. This page documents how jobs are claimed fairly, how crashes and retries are handled, and how published editions stay immutable.

For API error shapes and request fields, see [auth and API](auth-and-api.md) and [API errors](api-errors.md). For table definitions and constraints, see [data model](data-model.md) §5 and [schema](schema.md).

## Why Postgres instead of a separate broker

Keeping the queue in Postgres avoids running Redis or Celery alongside the database and allows the worker to commit an edition bundle, record its `publication_requests` idempotency row, and enqueue follow-up ingest work inside **one ACID transaction**. The trade-off is scope: the design assumes **one worker process per database** (`RUN_WORKER=1` is required to start). `job_claims.py` uses a global `pg_advisory_xact_lock(hashtext('dailytea.jobs.claim'))`, which keeps fairness exact at self-hosted scale but would become a contention point under heavy multi-worker fan-out.

## Fair job claiming

Each worker tick claims at most `MAX_JOBS_PER_TICK = 32` jobs in bounded batches (`services/job_claims.py`):

- **Per-user fairness:** `DISTINCT ON (j.user_id)` with `CLAIM_PER_USER_LIMIT = 1` and `CLAIM_BATCH_LIMIT = 4` ensures a bursting user delays only their own queue, not other readers.
- **Least-recently-served ordering:** Candidates are ordered by `s.last_seen ASC NULLS FIRST` so quiet accounts are not starved behind frequent refreshes.
- **Non-blocking row locks:** `FOR UPDATE OF j SKIP LOCKED` prevents double-claiming the same row across concurrent transactions.

## Leases, retries, and crash recovery

| Constant / mechanism | Value / rule | Owner |
|---|---|---|
| Stale running timeout | `STALE_RUNNING_TIMEOUT = 15 min` | `services/job_completion.py` |
| Stale reaper batch | `STALE_REAP_BATCH = 1000` (requeues with jittered `run_at`) | `services/job_completion.py` |
| Exhausted repair batch | `EXHAUSTED_REPAIR_BATCH = 100` | `services/job_claims.py` |
| Retry backoff | Full jitter bounded by `min(5m, 15s × 2^(attempt-1))` within a 1-hour deadline | `core/job_retry.py` |
| Retryable error codes | `rate_limit`, `dependency`, `unavailable` | `core/job_error_contract.py` |
| Terminal states | Permanent errors → `failed`; exhausted or past deadline → `dead` (`deadline_exceeded`) | `services/job_completion.py` |
| Typed failure payload | `jobs.error {code, category, retryable, reason?}` under 4,096 bytes; unknown codes hidden from lists | `services/job_failures.py` |

Worker leases are fenced on `(job_id, worker, attempt)`. A worker that wakes up after its lease was reaped cannot overwrite the newer attempt's state or publish an edition.

## Optimistic, crash-safe publishing

Layout and rendering are CPU-heavy, so holding database locks during composition would block readers and writers. `services/compose_publication.py` splits publishing into three phases:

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
        DB-->>W: Roll back cleanly; retry up to MAX_PUBLISH_ATTEMPTS = 3
    end
```

- **Up to 3 retries on stale work:** `PublicationStale` and SQLSTATE `23505` conflicts on `editions_paper_id_number_key` or `publication_requests_pkey` roll back with no partial edition and retry up to `MAX_PUBLISH_ATTEMPTS = 3`.
- **Lost lease stops immediately:** `PublicationLeaseLost` aborts publication without writing.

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

## Idempotency, cancellation, and backpressure

- **24-hour request replay (`job_requests`):** `POST /v1/papers/{id}/editions` accepts an optional `Idempotency-Key` (1–128 visible ASCII). The table stores only the canonical request digest and `{job_id}`: active duplicate requests return `409 job_in_flight` (with `Retry-After`), mismatched payloads return `409 idempotency_key_mismatch`, and terminal requests replay the stored result.
- **Cancellation fencing:** `POST /v1/jobs/{id}/cancel` locks the owned job row, refuses terminal jobs and any job that already has a `publication_requests` row (`409 job_not_cancellable`), and serializes with the publish fence and `IngestAttemptRepository.attempt_is_current`.
- **Admission backpressure:** Before enqueueing a new compose job, pending depth is checked. A full global queue returns `503 queue_saturated` and a per-caller pending cap returns `429 rate_limited` (both with `Retry-After`). Replay lookups run before admission so clients can still read existing jobs under load.
- **Read-only health snapshot:** `uv run python -m app.ops jobs health` prints queue depth by kind, oldest pending age, stale running count, 24-hour failure codes, expired `job_requests`, and worker heartbeat as JSON (`services/worker_health.py`).

## Limits

- Assumes one worker per database; scaling to multiple workers requires revisiting the global advisory lock on claim.
- No automatic pruner job runs yet for expired `job_requests`.
- Key proof tests: `backend/tests/test_worker_fair_claims.py`, `test_job_queue.py`, `test_job_retry_db.py`, `test_publication_atomicity*.py`, `test_job_cancel_db.py`, and `test_job_contract.py`.
