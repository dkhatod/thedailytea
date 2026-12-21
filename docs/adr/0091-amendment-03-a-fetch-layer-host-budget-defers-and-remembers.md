# ADR-0091 amendment 03: a fetch-layer host budget paces, defers and remembers

**TL;DR:** accepted amendment 03 to ADR-0091 (17 Dec 2026, plugin-boundary gated): a fetch-layer per-host budget paces, defers and remembers requests, replacing the plugin's own sleep and sequential fetch and adding durable `next_check_at`.

- **Status:** accepted (owner decisions, 17 December 2026, brief `refresh-decisions-1`; amends
  ADR-0091 rules 4 and 7 — **gated tier, plugin boundary: this ADR precedes the code and a human
  merges both**)
- **Date:** 2026-12-17
- **Related:** ADR-0091 (full stories), ADR-0009 amendment 01 (the pool as it stands), ADR-0127
  (owed pictures), `docs/plugins.md` §2 §5, `backend/app/fetch/budget.py`,
  `backend/app/plugins/fullstory.py`, `backend/app/plugins/story_pending.py`,
  `records/studies/source-grab-decisions-2026-12-17.md`,
  `records/studies/grab-completeness-scout-2026-12-17.md`

## Context

ADR-0091 rule 4 kept story politeness in the plugin: one request at a time, `FETCH_DELAY_S = 1.0`
between requests to the same host, `FETCH_PER_RUN = 10` with the rest recorded `capped` for "the
next run". Measured on the 16-source dev pool (17 Dec, `source-grab-10x`): the pacing schedule was
~9.3 s of the 10.3 s tip grab wall (ten sequential fetches at ≥1 s start spacing; await-sleep
4.4–8.3 s, origin sum 0.9–5.2 s), while `docs/plugins.md` §5 already promised per-host limits in
the fetch layer.

The owner's decision and correction (17 Dec, verbatim): the budget "should be reasonable. If a
source is providing content and our fetch budget is skipping it i want it; the priority is
extrapolation and honesty, then we need to innovate." So a budget may pace and defer, never drop:
anything not fetched now is **owed** with a persisted next attempt, and every cap that can skip
content either covers everything or persists debt that later passes drain.

The completeness audit (`grab-completeness-scout` §9) found the skips: `refresh_wait.py` cancelled
a source still running at `DEFAULT_DEADLINE_S = 20` with outcome `cancelled` and no owed record;
`FETCH_PER_RUN` recorded `capped` without a persisted queue; header reads past
`MAX_READS_PER_RUN = 64` and pictures past `MAX_PICTURES = 4` were not revisited, and
`owed_rows` read only `payload["image"]`; YouTube re-read the 1.49 MB channel page every run.

## Decision

1. **The fetch layer owns per-host pacing and deferral** (`app/fetch/budget.py`, wrapped into
   `build_client`). One `HostBudget` per fetch client: a per-host token bucket (`HOST_BURST = 8`,
   `HOST_RATE_PER_S = 32.0`), a per-host concurrency cap (`HOST_CONCURRENCY = 16`), `Retry-After`
   (integer seconds or HTTP-date) defers its host, and `Cache-Control: max-age` defers that
   address. Pacing waits for a token (our own politeness); a deferred host is **not** waited for
   and **not** an exception: the transport answers `429` with `Retry-After` and
   `X-Tea-Host-Budget: deferred`. That is the return flag the plugin reads to queue the work.
   Story fetches run concurrently (`asyncio.gather`); `FETCH_DELAY_S` and the plugin's `_pace`
   sleep are deleted. `robots.txt` (rule 2) is unchanged and goes through the same client.
2. **A durable deferral frontier, never a drop** (`app/plugins/story_pending.py`,
   `fullstory.fetch_story`). Every excerpt not fetched this run lives in
   `ctx.state["pending"][external_id]` with `{url, fingerprint, first_seen, next_check_at,
   expires_at, attempts}`; a cap overflow or a host deferral records the item `capped` with
   `payload.story.next_check_at` and keeps the queue entry, and a later run takes the
   oldest-expiring first. The queue is bounded by the **source's own retention window**, estimated
   from the feed's own published span plus one cadence (clamped 1 h–30 d): a deferral that would
   pass `expires_at` is fetched now instead (priority backfill), and an entry whose item left the
   feed before it was fetched is counted `expired`, not hidden. `ctx.state["accounting"]` reports
   `offered / fetched / pending / expired`, and the earliest next check is persisted as
   `source_state.next_fetch_at`; `refresh_profile_sources` skips a source inside that window.
3. **The deadline is a deferral** (`services/refresh_defer.py`, `services/refresh.py`). A source
   still fetching at `deadline_s` is recorded `deferred` and writes
   `source_state.next_fetch_at = now + DEFER_AFTER_S` (300 s, NewsBlur's floor), never a silent
   `cancelled`. `refresh_profile_sources` runs one transaction per source and commits it only
   after `run_ingest` returns, so a source that finished keeps its committed rows; the cut
   source's uncommitted run rolls back and the deferral retries it after `DEFER_AFTER_S` (ids
   are stable, the defer row is written in its own committed session). Only refused work
   (4xx, robots, SSRF; the reason is on its run) or work superseded by a newer attempt (the fence
   refuses its store) is dropped. Pinned by `test_refresh_defer_db.py`
   (`test_a_cut_source_rolls_back_its_uncommitted_rows_and_keeps_its_deferral`,
   `test_a_source_cut_at_the_deadline_is_deferred_300s_and_skipped_next_run`) and
   `test_substack_refresh_db.py`'s deadline test.
4. **Completeness accounting and honesty.** `IngestResult` carries `items_pending`,
   `pictures_skipped` and `next_check_at`; the ingest log states them; `make grab-probe` prints a
   per-source completeness row (`offered`, `stored_new`, `invalid`, `pending`,
   `pictures_skipped`, `next_check_at`) and a paper line (`sources_deferred`, `pending`,
   `pictures_skipped`); the edition's `frozen_sources[alias]` names a source's queued stories
   (`pending`) and unmeasured pictures (`owed_pictures`) whenever either is nonzero. The cap audit:
   - `FETCH_PER_RUN = 10` / `FETCH_DELAY_S`: replaced by the budget above; overflow is queued.
   - `DEFAULT_DEADLINE_S` / `FIRST_EDITION_DEADLINE_S`: deadline is a deferral (point 3).
   - `MAX_READS_PER_RUN = 64`: an unsized picture past the allowance stays owed (no size, no
     facts); the decode pass (`owed_rows`, ADR-0127) walks **every** picture slot — lead `image`,
     `image_extra_large`, body image blocks and a watch form's `next` rows — and pays it.
   - `MAX_PICTURES = 4`: the eager ceiling stays; `_planned_reads` now stops at the same fill
     limit, so no read is spent on a picture a sequential pass would discard, and overflow pictures
     are owed by the same walker.
   - `MAX_CONCURRENT`: 4 → 8 header reads in flight (a throughput cap, no content skipped).
   - `OWED_PER_INGEST = 16` / `OWED_PER_COMPOSE = 8`: derived from the pool (never lost) and now
     reader-visible as `frozen_sources[alias].owed_pictures`; draining on every tick when there is
     debt is followup.
   - YouTube `SHORTS_CONCURRENCY = 4` → 16 (15 Shorts HEADs in one wave; all videos still checked; latency only) and the channel
     id is cached in `ctx.state["channels"]` (refreshed on 404); `duration_limit` is a reader
     setting and a missing length is logged as absent.
   - Substack `ARCHIVE_LIMIT = 25` posts are `unverified` (stated, not lost) and paid posts are
     dropped by the setting; free truncated posts through `fetch_story` and archive pagination are
     followup.
   - `DEFAULT_MAX_BYTES` / `DEFAULT_TIMEOUT_S` / `MAX_REDIRECTS`: a failed story keeps its excerpt
     and is retried when the item's version changes; the failure type is logged.
5. **Rule 7's states stay closed.** `payload.story.state` keeps the six values; a queued story
   adds the additive key `next_check_at`. Rule 4's "one request at a time" sentence is superseded
   by points 1–2; rule 2's robots first rule is unchanged.
6. **No new dependency.** Measured: conditional validators via `ctx.state` were measured at
   ≤0.16 s on 1 of 16 sources (guardian 304 in 115 ms vs 278 ms/152 KB; substack ETags answer 200;
   bbc no ETag; youtube/google-news `no-store`) — below the 0.3 s adoption gate for `hishel`, so
   the hand-rolled per-host map stays; `aiolimiter` is not added because the hand-rolled token
   bucket already runs the same fan-out with identical stored bytes; trafilatura is already the
   extractor in `article_blocks`.


## Measured at this amendment's tip (17 December 2026, commit `760cc52d4`)

16-source dev pool, warm, 5 issues, `make grab-probe` (data in
`records/studies/data/source-grab-decisions-2026-12-17/`):

- grab wall p50 **3 661 ms** (2 456–4 127), base stack tip `f777722fd` p50 **12 339 ms** — **3.37×**;
  warm reader wait (compose job) p50 **11.6 ms** (9.7–28.1); the cold first press (empty pool,
  refresh inside compose) waits **9 114 ms**.
- **Network floor p50 3 350 ms (2 348–4 028) is not an origin floor**: that median element is issue
  4's guardian, **84 % (2 818.4 of 3 350.4 ms) our own ranged picture-header reads** (27 reads;
  origin-only remainder 532.0 ms). Per-issue floor (`decomposition.network_floor_ms`): issue 1
  youtube 2 747.6, issue 2 youtube 4 028.0, issue 3 youtube 3 587.4, issue 4 guardian 3 350.4,
  issue 5 youtube 2 348.4 ms; excluding ranged reads the p50 is **2 747.6 ms** (youtube: 1.5 MB page
  + 15 Shorts HEADs at 8). Substack parse in worker threads (Ankler `fetch.plugin` 2 083–3 259 ms,
  p50 2 776 ms); guardian header reads 675–2 818 ms for 15–52 reads. Target ≤ 1 590 ms is **not
  met**; the pacing sleep is gone (guardian `fetch.plugin` 9 286 → 1 519 ms).
- Stored items identical base vs tip on the fixed-input stub: 14 rows, sha256 `a32ffd6d…`; same
  edition on cloned pools: `edition_items` identical (66), `page_plan` identical after masking
  per-run cut hashes. Completeness (final data
  `records/studies/data/source-grab-decisions-2026-12-17/tip/results.jsonl`): cold issue 0 offered
  **202**, stored_new **202**, pending **64**, pictures_skipped **217** (owed); warm pending drains
  **45 → 25 → 6 → 1 → 0** (guardian 26 → 16 → 6 → 1 → 0; `rss:feeds` 19 → 9 → 0);
  `sources_deferred` 0 in every issue. Five dev-pool sources fail every issue with 0 items in both
  base and tip (pre-existing): `website:Astralcodexten.com` and `website:Smitten Kitchen`
  (`plugin_crash`), `rss:ddsfasdfasdf` and `rss:sknvslkdnvklsdnv` (`unreachable`), `rss:Nasa.gov`
  (`parse_error`).

## Consequences

### Positive

- The story stage is concurrent under one host budget instead of ten 1 s sleeps; a deferred story
  or host is queued with a next check, and no cap silently drops content.
- The edition and `make grab-probe` state owed work per source; `source_state.next_fetch_at` — an
  unused column since migration 0001 — is now the durable half of deferral.
- A second caller (Substack, YouTube, a future plugin) gets pacing and deferral from `ctx.http`
  without its own sleep or library.

### Negative

- `ctx.state` grows with the pending frontier (bounded by feed depth) in addition to `stories`.
- A host whose `Retry-After` is long leaves its stories queued until the next check or the next
  ingest run; the retention window bounds that wait by fetching now instead.
- `app.plugins.fullstory` imports the header parsers from `app.fetch.budget` (the fetch layer is
  the plugin network door; `app.fetch` is not a forbidden module in the import-linter contract).

### Not proved

- A production crawl frontier (table-backed queue) is not built: `ctx.state` + `source_state`
  carries the work for one worker, and multiple workers share per-source commits and the fence.
- Conditional GET validators are not wired into `rss`/`substack` in this lane.
- Substack free truncated posts still do not call `fetch_story`, and its archive is not paginated
  past its newest 25 rows.
- Whether per-host token-bucket numbers (`8 burst / 32 per s / 16 in flight`) fit every publisher; they are rows to tune
  from the probe, like `FETCH_PER_RUN`.

## Alternatives considered

- **A library per concern** (`hishel`, `aiolimiter`, `limits`, `pyrate-limiter`, Frontera): the
  scout's §8 gates adoption on a measured delta on our pool; none cleared it, and the hand-rolled
  map is the smallest shape with no new dependency.
- **Keep the plugin's `FETCH_DELAY_S` and only lower it**: still sequential, and still no record
  of what was skipped.
- **Drop deferred stories silently and rely on the next run's feed**: the owner's rule names that
  cheating; the item can fall out of the feed before the next run.
- **A response cache serving `max-age` fresh bytes**: conflicts with "never skip when changed";
  `max-age` is a next-check time here, not permission to skip a changed feed.
