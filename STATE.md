# STATE — lane refresh-decisions-1

Base: origin/land/final5 @ 4be8047f5 + merge lane/refresh-10x-1 @ f777722fd.
Worktree: /tmp/wt-rfd1. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1.md.

## Done
- ADR-0091 am.03: fetch-layer host budget (token bucket 8/s burst, 32/s, 8 in flight; Retry-After
  seconds/HTTP-date; Cache-Control max-age per address; 429 + X-Tea-Host-Budget: deferred return
  flag), concurrent story fetches, ctx.state pending frontier with retention window, deadline
  deferral -> source_state.next_fetch_at, completeness accounting (IngestResult, log, grab-probe,
  edition frozen_sources pending/owed_pictures), owed walker all slots, _planned_reads fill-limit
  + failure promotion, MAX_CONCURRENT 8.
- ADR-0009 am.01: manual press composes pool as it stands + background ingest job (slot manual),
  refresh iff pool_empty or first_edition; tests updated; scheduler untouched.
- YouTube: channel id cached in ctx.state["channels"], shorts.py split, SHORTS_CONCURRENCY 8.
- grab_probe: drains the background ingest job per issue, records reader_wait_ms + completeness;
  decompose docstring fixed; review followups in study/proof wording updated.
- Proof: stub differential identical 14 rows sha a32ffd6d…; same edition edition_items equal 66 +
  normalized page_plan equal (cut hashes masked; base-vs-base2 control needs the same mask).
- Worklog written; census/concepts/projection doc re-derived; static PASS; check_sizes 0 over
  budget; seam gate PASS.

## Next command
wait for tip probe run `records/studies/data/source-grab-decisions-2026-12-17/tip` wake; write
`records/studies/source-grab-decisions-2026-12-17.md` with final numbers + honest floor; commit
worklog/STATE/study; `uv run python scripts/rederive.py` at the final commit (census + concepts if
counts moved from the worklog); `make tip-audit ARGS=--require-tip`; `make log-lint`; report.

## Open
- wall target <= 1.59 s: floor is the origin (guardian header fill + youtube 2.5 s); honest floor
  from the final run reported in the study.
- Followups not in lane: Substack free truncated posts -> fetch_story; archive pagination past 25;
  ctx.state conditional GET validators in rss/substack; drain owed pictures on every tick; a
  table-backed crawl frontier for multi-worker.
