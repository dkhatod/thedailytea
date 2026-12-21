# ADR-0009 amendment 01: a manual press composes the pool as it stands, and a background ingest finishes the refresh

- **Status:** accepted (owner decision, 17 December 2026, brief `refresh-decisions-1`; amends
  ADR-0009 decision 3 — **gated tier, public/api and plugin boundaries reviewed by a human**)
- **Date:** 2026-12-17
- **Related:** ADR-0009, ADR-0091 amendment 03 (host budget, pending/owed accounting),
  `docs/user-flows.md` §2a, `docs/composition-engine.md`, `backend/app/worker.py`,
  `backend/app/services/worker_refresh.py`, `backend/app/services/refresh.py`

## Context

ADR-0009 decision 3 made a manual press refresh every source before composing, with a 20 s
deadline (300 s for a first edition). Measured 17 December on the 16-source dev pool
(`source-grab-10x`): the refresh inside a manual press was **10.3 s p50** after the local cuts
(12.4 s base), 80–90 % of it accepted-ADR story pacing. The reader pressed "generate now" and
waited for the whole grab.

The 2026-12-02 narrowing made every manual press compose the pool as it stood and skip the
fetch; it was reverted because it **printed empty editions** on an empty pool, ignored posts
that had arrived since the last fetch on a non-empty one, and never stated a failing source's
`failed`/`unreachable` (the earlier `cut_seen_count` behaviour and the placeholder docstring of
`refreshes_before_compose` record it). That revert fixed the symptom by making every press wait.

## Decision

1. **The exact rule** (`refreshes_before_compose(trigger, first_edition, pool_empty)`): a manual
   compose refreshes **before** composing **iff the paper's pool holds no stored item at all**
   (`pool_empty`, checked over `items` joined to the paper's `profile_sources`) **or** the job is
   a `first_edition` (which keeps the 300 s cold-pool budget and `settle_after_s=None`). A manual
   press on a **non-empty** pool composes the pool as it stands and enqueues a background
   `ingest` job (dedupe slot `"manual"`, `trigger="manual"`) in the same transaction. Scheduled and
   catch-up composes are unchanged: they never fetch (their ingest ran at slot − lead).
2. **The empty-pool guard is the 2026-12-02 revert addressed.** An empty pool still waits for its
   refresh; if that refresh yields nothing the curated engine refuses and writes no edition
   (`curated-failed`, existing behaviour), so an empty edition never prints. A non-empty pool
   always has something to print, so a failing or slow source cannot produce an empty edition.
3. **The background ingest job finishes the refresh.** `_run_ingest` for a manual background job
   calls `refresh_profile_sources` with `fresh_since=None` (fetch every due source, not only
   sources older than the lead window), respecting each source's persisted `next_fetch_at`
   deferral (ADR-0091 am. 03). It commits per source and records failures on the source row like
   any ingest. The reader sees the new item on the next press or scheduled edition.
4. **An omission is named.** The edition's `frozen_sources[alias]` carries `pending` (queued
   stories) and `owed_pictures` (unmeasured pictures) when nonzero, so an edition printed before
   its refresh states which sources still owe work.
5. **The scheduler path is unchanged**: `schedule_due` still enqueues `ingest` at slot − lead and
   `compose` at the slot; `scheduler.py` is not edited.


## Measured at this amendment's tip (17 December 2026, commit `760cc52d4`)

On the 16-source dev pool, warm, 5 issues (`make grab-probe`; final data
`records/studies/data/source-grab-decisions-2026-12-17/tip/results.jsonl`): the press's own compose
job (`reader_wait_ms`, warm) took **11.6 ms p50** (**9.7–28.1**) against the base 12 339 ms
refresh-inside-compose; the cold first press (empty pool, refresh inside compose) waits
**9 114 ms** (issue 0). The drained background `ingest` job made the full grab wall p50
**3 661 ms** (2 456–4 127); completeness: cold issue 0 offered **202**, stored_new **202**, pending
**64**, pictures_skipped **217**; warm pending drains **45 → 25 → 6 → 1 → 0**; `sources_deferred`
0 in every issue; five dev-pool sources fail every issue in both base and tip (pre-existing,
listed in ADR-0091 am. 03). Both trees composed the same edition (66 identical `edition_items`,
normalized `page_plan` equal). The probe drains the queued job in the same issue and records
reader wait separately.

## Consequences

### Positive

- The reader's manual wait is the compose, not the grab: a non-empty pool prints in the compose
  time; new posts arrive through the background job without holding the press.
- An empty pool still cannot print an empty edition, and a source that fails on a non-empty pool
  states its failure on the source run rather than blocking the paper.

### Negative

- A manual press on a non-empty pool prints today's pool and may omit a post published seconds
  ago until the background ingest job runs (next worker tick); the edition names the source as
  pending only when a story is queued, not for a fresh post not yet fetched.
- One extra `ingest` job per press on a non-empty pool (deduped while active).

### Not proved

- The background job's latency on a busy worker (it waits for the next tick / job slot); the
  measured grab wall of the ingest path is in `source-grab-decisions-2026-12-17.md`.

## Alternatives considered

- **Wait for the refresh with a shorter deadline**: still holds the reader for the grab, and the
  deadline would still cancel work.
- **Compose from the pool always, including an empty pool**: prints empty editions — the
  2026-12-02 failure.
- **A new job kind for the background refresh**: `ingest` already exists with per-source
  accounting and `fresh_since`; a new kind would need its own schema and consumer.
