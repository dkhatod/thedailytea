---
id: TASK-DK0003
title: "compose: edition composition engine + worker job queue + edition API (#24)"
owner: "Dhruv Khatod"
branch: "feat/compose-edition"
base: "c5be52b29a86ecaa15b6e990aebe35c536632559"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "3"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-12"
updated: "2026-10-13"
---

## Goal

Compose a stored edition from a paper's layout and ingested pool: a worker
job queue (`jobs` table, `FOR UPDATE SKIP LOCKED` claim loop), a `ComposeService`
that runs the per-section pipeline (feed match, window, seen, duplicate, claim,
rank, cap) and writes edition + items + cuts + seen in one transaction with
sequential edition numbers and the single `next_compose_at` owner, the two MVP
rankers with a reason contract test, and the edition API (`POST .../editions`
202, `GET /jobs/{id}`, edition list/detail/cuts). Full design below.

## Non-goals

- Scheduler tick / scheduled generation (TASK for #17) and lead-time ingest.
- Preview dry-run endpoint (needs the layout editor, post-demo).
- DecisionProvider stage: no code, the named gap in the stage list.
- Ingest jobs, retention, the reader UI (#18).
- Catch-up editions (part of the scheduler).

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Design

Source of truth for behavior: `docs/composition.md`, `docs/auth-and-api.md` §4,
`docs/data-model.md` invariants.

### Architecture

``` text
POST /v1/profiles/{id}/editions          (API)
  → inserts jobs row (kind='compose', dedupe key compose:<profile>:<slot>)
  → 202 {job_id}

Worker claim loop                        (app/worker.py, new tick)
  → every N s: claim one pending job (FOR UPDATE SKIP LOCKED)
  → ComposeService.compose(profile_id, now=<injected clock>)

ComposeService                           (app/services/compose.py)
  → 1 tx: SELECT profile FOR UPDATE
  → loads layout, linked sources, pool (latest item versions), seen set
  → per section, in layout order:
       feed match (service resolves aliases/tags/types)
       → drop claimed candidates (cut_claimed_by_section rows)
       → select() from app/composition/pipeline.py   [existing, unchanged]
       → ranker.rank()                               [new: app/rankers/]
       → claim included items for later sections
  → writes in ONE transaction:
       editions row (number, frozen layout, source snapshot, counters)
       edition_items (each with full reason list)
       edition_cuts (actionable cuts only)
       profile_item_seen rows
       next_compose_at (owner function)
       jobs row → done | failed

GET /v1/profiles/{id}/editions
GET /v1/editions/{id}
GET /v1/editions/{id}/cuts
```

Decisions:

- **Claim check lives in `ComposeService`, not `pipeline.py`.** `select()`
  stays pure and per-section; claiming is cross-section state. The service
  pre-filters the pool on the running `claimed` set before calling `select()`
  and writes `cut_claimed_by_section` rows itself.
- **Determinism.** `now` is injected once per compose (worker tick; fixed
  clock in tests). Edition number = `max(number)+1` under the profile
  `FOR UPDATE` — sequential, never reused.
- **Quiet day.** All sections empty → edition written with zero items and a
  flag the UI reads to say "that's all".
- **Reasons** are merged: pipeline provenance (`matched_feed`,
  `within_window`, `unseen`) + ranker reasons (`rank_newest` /
  `rank_priority`). Stored as `{kind, code, params}`; the API never emits
  prose.

### Job table

New migration. Columns:

| column | type | notes |
|---|---|---|
| `id` | uuid pk | the 202's `job_id` |
| `kind` | text | `'compose'` here; other kinds are future rows, not schema changes |
| `user_id` | uuid fk | repo-scoping invariant — every query takes it |
| `profile_id` | uuid fk | the paper being composed |
| `dedupe_key` | text unique | `compose:<profile_id>:<slot>`; a pending compose for the same profile+slot returns the existing job (200, same `job_id`) |
| `status` | text | `pending` / `running` / `done` / `failed` |
| `worker_id` | text null | set on claim |
| `error` | text null | failure code, never prose |
| `created_at` / `started_at` / `finished_at` | timestamptz | |

Index `(status, created_at)` for the claim loop. Stale `running` jobs
(`started_at` older than a timeout) are re-queued; the profile `FOR UPDATE`
plus the dedupe key prevent double editions. Failure → `status='failed'` with
an error code; no retry in the MVP.

### Per-section mechanics

1. **Feed match** — section's `aliases` ∪ `tags`, or all enabled linked
   sources if neither; filter `types`; pool = latest version per item; muted
   and disabled sources excluded.
2. **Claim pre-filter** — drop candidates whose `item_id` was *included* by an
   earlier section; the service writes `cut_claimed_by_section` rows for
   them. Items *cut* earlier (e.g. by cap) stay eligible.
3. **`select()`** — window, seen, duplicate, cap. Unchanged.
4. **Rank** — the section's ranker orders survivors; returns
   `(item_version_id, score, reasons)` with non-empty reasons.
5. **Claim** — included `item_id`s join the `claimed` set.

An item appears at most once per edition; the first section in layout order
wins.

### API surface

| endpoint | behavior |
|---|---|
| `POST /v1/profiles/{id}/editions` | Enqueue compose. 202 `{job_id}`. Idempotent: existing pending/running compose for the profile → 200 with that `job_id`. 404 for other users' profiles (never 403). |
| `GET /v1/jobs/{job_id}` | `{status, error}` for the caller's own jobs; 404 otherwise. |
| `GET /v1/profiles/{id}/editions` | Cursor-paginated list, newest first: number, composed_at, item count, cut counts. `private` long-lived cache + ETag (editions are immutable). |
| `GET /v1/editions/{id}` | Frozen layout, source snapshot with per-source freshness flags, items in section order with their reason lists. |
| `GET /v1/editions/{id}/cuts` | Itemised cuts (`cut_cap`, `cut_claimed_by_section`, `duplicate_of`) with structured reasons. |

### Testing (TDD, red → green per piece)

1. **Rankers** — ordering, reason non-emptiness, shared contract test (every
   ranked item has ≥1 reason; ranker orders, never filters — output is a
   permutation of input). `source_priority`: priority desc, then newest.
2. **Claim mechanics** — service tests with a fixed clock: included in
   section 1 → `cut_claimed_by_section` in section 2; cut-by-cap in section 1
   still eligible in section 2.
3. **Compose service** — integration tests on test Postgres: single
   transaction (crash → no partial edition), sequential numbers under
   back-to-back composes, seen filter (second edition shows only new items),
   `next_compose_at` advances, quiet day writes an empty flagged edition, bad
   timezone skipped + logged, not raised.
4. **Job claim loop** — two concurrent claimers, one job: exactly one wins;
   stale `running` re-queues after timeout; failed job records an error code.
5. **Endpoints** — 202 → poll → done happy path; dedupe idempotency;
   404-across-users on all five endpoints; ETag/cache headers on immutable
   reads.

### Demo-relevant property

Compose twice in a row: edition numbers 1 → 2, the second shows only what is
new (seen filter), and the cuts page explains what was left out. This is the
transparency core of the product and the live demo.

## Plan
1. Implementation plan from the design above.
2. TDD: rankers + contract test → claim mechanics → compose service
   (transaction, numbering, seen, next_compose_at, quiet day) → job table
   migration + worker claim loop (concurrent claim, stale sweep, failure)
   → API endpoints (202/poll, dedupe idempotency, 404-across-users, ETag).
3. `make verify-fast`, fill Claims, READY_FOR_REVIEW.

## Progress
- 2026-10-12: Task created on `feat/compose-edition`. Scope agreed with user:
  engine + manual trigger only (scheduler = #17); #24 owns the full edition
  read API; no preview endpoint; real worker queue (not in-process); TDD.
  Recall (composition): code rules (c)(d)(e) belong to sub-project 3 — this
  task is where they land.
- 2026-10-13: All pieces implemented and green — rankers + contract test,
  ComposeService (transaction, numbering, seen, quiet day, next_compose_at),
  jobs migration 0003 + worker claim loop, edition API (202/poll, dedupe,
  404-across-users, ETag). Cross-section canonical dedup fixed in the service
  (twin from a later section cut as `duplicate_of`). `make verify-fast` and
  `make verify-full` pass (443 backend tests).
- 2026-10-13: Persistence refactor (ADR-0008, proposed): repositories moved
  off raw `text()` onto SQLAlchemy Core expressions; `app/models/` now
  mirrors `docs/schema.md` (plain `Table` defs, no ORM; `Base` wired into
  `alembic/env.py` for drift checks). New composite index
  `(user_id, composed_at DESC, number DESC)` (migration 0004) with a TDD
  regression test for the editions list cursor query. Repo split into
  `EditionReadRepo` / `EditionWriteRepo`; thin services hop
  (`app/services/editions.query_editions`) satisfies the import-linter
  entry-point contract. API responses typed with Pydantic models. Wrote
  ADR-0008 + ARCHITECTURE.md §5 persistence-conventions note; captured the
  `DATABASE_DIRECT_URL` and import-linter gotchas to the harness inbox.

## Recall
### 2026-10-13T00:11:13+00:00 composition: INBOX
### 2026-10-13T00:11:13+00:00 schema: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/migrations/versions/20261013_1500_0003_jobs.py` — jobs table migration
- `backend/migrations/versions/20261014_1000_0004_editions_list_index.py` —
  composite index for cursor pagination (DDL mirrored in `docs/schema.md`)
- `backend/app/models/__init__.py` — `Table` mirror of `docs/schema.md`
  (editions, edition_items, edition_cuts, jobs)
- `backend/app/repositories/editions.py` — `EditionReadRepo` / `EditionWriteRepo`
- `backend/app/services/compose.py` — ComposeService (reuses read/write repos)
- `backend/app/services/editions.py` — thin read hop for the API layer
- `backend/app/services/jobs.py` — job enqueue/claim/finish
- `backend/app/api/v1/editions.py` — edition API (POST/GET, cuts, jobs) +
  Pydantic response models
- `backend/app/rankers/` — newest_first, source_priority + contract test
- `docs/adr/0008-persistence-core-expressions.md` — persistence convention
  (proposed); pointer in `docs/ARCHITECTURE.md` §5
- tests: `test_rankers.py`, `test_compose_service.py`, `test_job_queue.py`,
  `test_edition_api.py`, `test_next_compose_at.py`, `test_editions_list_index.py`

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (2026-10-13; ruff, pyrefly, import-linter, pytest, svelte-check)
- kind: command_ran
  command: make verify-full
  result: pass (2026-10-13; + Vitest, Playwright; OpenAPI drift + Docker boot in CI)
- kind: command_ran
  command: uv run pytest backend/tests/ -q
  result: 444 passed, 6 skipped (2026-10-13, after persistence refactor)
- kind: file_exists
  path: backend/app/services/compose.py
- kind: file_exists
  path: backend/migrations/versions/20261013_1500_0003_jobs.py
- kind: criterion_met
  criterion: Compose twice in a row: numbers 1 → 2, second shows only what is new (seen filter), cuts page explains omissions
  evidence: test_compose_service.py::test_second_edition_shows_only_new_items, test_compose_service.py::test_edition_numbers_are_sequential_and_never_reused, test_edition_api.py cuts endpoint
- kind: criterion_met
  criterion: 404-across-users on all five edition endpoints; dedupe idempotency; 202 → poll → done
  evidence: test_edition_api.py

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — all plan steps done, verify-fast and
  verify-full pass locally; OpenAPI drift + Docker boot gated in CI.
- **Next action:** open PR from `feat/compose-edition` and submit for review.
- **PR:** (pending)
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
