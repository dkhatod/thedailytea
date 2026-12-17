# STATE — lane refresh-decisions-1

**Status: complete on branch `lane/refresh-decisions-1` (no merge, no push).**
Base: origin/land/final5 @ 4be8047f5 + merge lane/refresh-10x-1 @ f777722fd (63335e4ce).
Worktree: /tmp/wt-rfd1. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1.md.

## What landed
- ADR-0091 am.03 (`docs/adr/0091-amendment-03-a-fetch-layer-host-budget-defers-and-remembers.md`):
  fetch-layer per-host budget (token bucket 8 burst/32 per s, concurrency 8; Retry-After
  seconds/HTTP-date defers host; Cache-Control max-age defers address; deferred request = 429
  + Retry-After + X-Tea-Host-Budget: deferred). Concurrent story fetches; ctx.state["pending"]
  frontier with retention window; deadline deferral -> source_state.next_fetch_at (300 s);
  completeness accounting (IngestResult items_pending/pictures_skipped/next_check_at, log,
  grab-probe completeness row, edition frozen_sources pending/owed_pictures); owed walker covers
  every picture slot; _planned_reads stops at MAX_PICTURES with failure promotion; MAX_CONCURRENT 8.
- ADR-0009 am.01 (`docs/adr/0009-amendment-01-a-press-composes-the-pool-as-it-stands.md`):
  manual press refreshes iff pool_empty or first_edition; non-empty pool composes as it stands +
  queues background ingest job (slot "manual"); scheduler untouched.
- YouTube: channel id cached in ctx.state["channels"] (refresh on 404), shorts.py split,
  SHORTS_CONCURRENCY 8. grab_probe drains the background ingest job and records reader_wait_ms +
  completeness; decompose docstring + study/proof review wording fixed.

## Measured (17 Dec, commit 760cc52d4; study in harness-local records/studies/source-grab-decisions-2026-12-17.md)
- Grab wall warm p50 3 661 ms (2 456-4 127) vs base 12 339 ms -> 3.37x; reader wait p50 11.6 ms.
- Honest floor p50 3 350 ms (2 348-4 028): YouTube 2.35-4.03 s, Substack parse threads 2.1-3.3 s,
  guardian header reads 1.1-2.8 s. Target <= 1.59 s NOT met.
- Stored items identical on stub differential: 14 rows sha256 a32ffd6d... both trees; same edition:
  edition_items equal (66), page_plan equal after masking per-run cut hashes/edition id/time.
- Completeness: cold offered 154/stored 154/pending 63/header skipped 58 (owed); pending drains
  63->43->23->5->0; sources_deferred 0.

## Checks
- red-first tests added and run red before code; owning tests green; TEST_DATABASE_URL DB tests
  (test_generate_now_db, test_manual_press_pool_db) 6 passed.
- static_delta --base 4be8047f5 PASS; check_sizes --changed --base 4be8047f5: 48 changed, 0 over
  budget; seam gate PASS (plugins + schema); rederive clean at final commit; concepts ledger green;
  tip-audit --require-tip 69/70 (only red = suite receipt, the lander's).
- make verify-changed BASE=4be8047f5 fell back to the whole suite (plugins opened by path, 232 test
  files, 604 s) and ran verify-fast; its reds were derived pins later re-derived; recorded in worklog.

## Next command
Lander: review + merge (gated tier: ADR-0091 am.03 and ADR-0009 am.01 need a human), run land-suite
for the suite receipt at the merge tree. Followups are in the study section "Followups".
