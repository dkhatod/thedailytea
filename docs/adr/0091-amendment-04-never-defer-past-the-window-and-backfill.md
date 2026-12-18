# ADR-0091 amendment 04: a deferral never outlives the window; backfill, honest pending, scorecard

- **Status:** accepted (owner decisions, 17 December 2026, brief `grab-completeness-2`; amends
  ADR-0091 amendment 03 — **gated tier, plugin boundary and schema-adjacent reads: a human merges
  both**)
- **Date:** 2026-12-17
- **Related:** ADR-0091 amendments 01/03, ADR-0009 amendment 01, ADR-0127,
  `backend/app/services/refresh_defer.py`, `backend/app/services/source_state.py`,
  `backend/app/plugins/story_pending.py`, `backend/app/services/ingest.py`,
  `backend/app/services/edition_header.py`, `plugins/rss`, `plugins/substack`, `plugins/youtube`,
  `scripts/probes/grab_probe.py`,
  `records/studies/grab-completeness-scout-2026-12-17.md`,
  `records/studies/grab-completeness-2-2026-12-17.md`

## Context

Amendment 03 made the deadline a deferral (`source_state.next_fetch_at = now + 300 s`) and
bounded the story frontier by the feed's retention window, but the **source-level** deferral had
no bound: a feed that keeps five items thirty seconds apart (a 150 s window) was deferred past
its own window and the posts offered when it was cut fell out before the next check. Its
`window_for_moments` also clamps to 1 h, which hides a genuinely short observed window. The
completeness scorecard named `pending` and header skipped, not the full row the scout's §10 asked
for; the archive was not paged; `Retry-After` on a story spent an attempt; YouTube's
`duration_limit` and fullstory's eviction were invisible; the edition did not name a deferred source.

## Decision

1. **The source deferral is bounded by the source's own retention window.**
   `refresh_defer.deferral_plan` takes `window_s` estimated from the source's stored item history
   (`SourceDeferRepository.recent_published`, newest 50 latest versions; span + one cadence,
   clamped **1 min–30 d** — amendment 03's 1 h floor is superseded because a 5-item/30-second
   feed forgets in 150 s). A planned check at or past the window is a **priority backfill**:
   `refresh_profile_sources` re-attempts the cut source once in the same refresh; a backfill cut
   again is checked at `min(300, window/2)` s, never 300 s. An unknown window (fewer than two
   dated items) keeps the plain 300 s deferral. `due_source_ids` orders oldest-owed-first
   (longest since last success, never-succeeded last).
2. **Backfill: a source that offers older items gets them, and the offer is counted.**
   - `feedparse.next_page_url` reads the feed's own `rel="next"` (`<link rel=next>` in Atom/RSS,
     WordPress `?paged=`/`?after=`). `plugins/rss` follows up to `RSS_MAX_PAGES = 3` pages per run,
     dedupes by `external_id`, saves the page past the cap in `ctx.state["paging_next"]` and
     continues the backlog on the next run; `accounting["paging"]` states
     `{pages, offered, kept, queued_next}` and `skipped_by_budget` counts the queued page.
   - `plugins/substack` pages the archive while the feed lists a slug the page did not name, using
     only a cursor the envelope states (`next_cursor`/`cursor`/`next` or `next_offset`; at most
     `ARCHIVE_MAX_PAGES = 4`). Unnamed rows are `unverified` and counted
     (`accounting["unverified"]`, `skipped_by_budget`).
3. **Honest owed/pending everywhere.**
   - `source_state` (new, `app/services/source_state.py`) is the one owner of the closed state
     words `ok | pending | deferred | skipped_by_budget | owed | failed` and of
     `{kind, code, params}` reasons: `ingest_state` for a run (`IngestResult.state/reason`),
     `persisted_state` for rows (edition, probe).
   - `IngestResult.skipped_by_budget` = header skipped pictures + the plugin's
     `accounting["skipped_by_budget"]` (capped stories, unread lengths, unverified archive rows).
     `accounting` is **per run** — ingest drops the previous run's from plugin state so a debt is
     never reported twice.
   - The edition's `frozen_sources[alias]` adds `state`, `reason` and `next_check_at` (read from
     `source_state.next_fetch_at`), so a source the deadline cut is named, not absent.
     `paywall.refused_unverified` remains the stated unverified count.
   - A story `Retry-After` deferral does not spend `entry["attempts"]` (the fetch layer answered
     429 without reaching the page). The story cap is taken oldest-expiring-first
     (`_oldest_first` + plan sorted by `expires_at`).
4. **Completeness scorecard (`make grab-probe`).** Per source: `offered`, `stored_new`,
   `invalid`, `skipped_by_budget`, `owed` (queued stories + unmeasured pictures, from the pool via
   `edition_counts.source_counts`), `deferred_s`, `next_check_at`, `state`/`reason`, and
   `completeness = stored_new / (stored_new + owed)`. Per paper: `stored`, `owed`, `completeness`,
   `cancelled_sources` (0 while the deadline defers), `sources_failed_past_2x_cadence` (failed now
   and last success older than twice the span/(n-1) cadence of its stored items). The
   per-journey row shape is written in the study for `eval-loop-rows-1` (no `journeys.toml` on
   this branch).
5. **Remaining §9 caps.** YouTube: with `duration_limit` on, every video without a length carries
   `payload.video.duration_owed` (`duration_limit` past the cap, `unreadable` after a failed
   page) and `accounting = {skipped_by_budget, duration_absent}`; off (the default) states no debt.
   Fullstory: accounting gains `capped`, `evicted`, `refetched`, `skipped_by_budget`;
   `STORIES_REMEMBERED = 200` eviction is counted and a re-fetch of an evicted story is counted
   once per run.

## Measured at this amendment's tip (17 December 2026)

- Forgetting-feed stub (5 items/30 s = 150 s window), Postgres: with the plain 300 s deferral the
  cut source's `next_fetch_at` was `12:05:30` for a cut at `12:00:30` (outlives the window, red);
  with the bound it is inside 150 s, the offered post 5 arrives, and its content hash is equal to
  the never-cut control run. `backend/tests/test_refresh_defer_window_db.py` 1 passed.
- Budget differential (6 excerpts, `FETCH_PER_RUN=2` vs 10), Postgres: pending `4 → 2 → 0`
  (states `pending, pending, ok`), all six latest `content_hash` values equal to the unbudgeted
  run, edition titles equal (`backend/tests/test_grab_completeness_db.py` 1 passed).
- Unit tests: `test_refresh_defer_window.py` 9, `test_story_budget.py` 6, `test_plugin_youtube.py`
  47, `test_plugin_rss.py` 25, `test_plugin_substack.py` 33, `test_ingest_accounting.py` 4,
  `test_manual_press_pool.py` 2, `test_grab_probe.py` 4 — all green on the tip.
- Not measured here: a fresh `make grab-probe` against the 16-source dev pool (the probe's
  scorecard is unit-tested; the scratch-DB run is the lander's followup).

## Consequences

### Positive

- No cap silently loses content; every skip is a stated owed entry with a reason and a next check,
  and the reader's edition names a deferred source.
- The scorecard's `offered` sits beside `stored_new` and `owed`, so a truncated feed shows its
  window instead of looking complete.

### Negative

- `plugins/rss` reads up to 3 pages per paged feed per run; a WordPress feed costs 3 requests.
- `source_state` is derived (no schema change): the persisted `reason` for a deadline deferral is
  `{"kind": "fetch", "code": "deferred", "params": {"deferred_s", "next_check_at"}}` and carries no
  per-attempt history; a column would if it ever matters.

## Alternatives considered

- **A new `source_state.fetch_state` column** (JSON with reason/history): a migration and ADR for
  facts derivable from `next_fetch_at`, the latest run and the pool today.
- **Guessing `offset=` on Substack's archive**: the host answered 400 for any offset (2026-11-07);
  only a cursor the envelope states is followed.
- **Fetching every paged feed page every run**: unbounded request growth; a cap with a persisted
  backlog cursor gets older items eventually and states the queued page.
