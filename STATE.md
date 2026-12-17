# STATE — lane refresh-decisions-1

Base: origin/land/final5 @ 4be8047f5 + merge lane/refresh-10x-1 @ f777722fd (63335e4ce).
Worktree: /tmp/wt-rfd1. Brief: harness-local/agent-workflow/briefs/refresh-decisions-1.md.
Owner steer: fetch budget = pacing + durable deferral, never a drop; completeness accounting; grab wall <= 1.59 s.

## Done
- merged refresh-10x-1, derived re-derived (census 96, reachable 305).
- red tests written and run (all red): test_fetch_budget, test_story_budget, test_youtube_channel_cache,
  test_picture_plan_boundary, test_manual_press_pool, test_manual_press_pool_db.
- base grab-probe running/finished in records/studies/data/source-grab-decisions-2026-12-17/base.

## Next command
implement app/fetch/budget.py + wire build_client; then fullstory pending/retention; youtube; picture_headers/owed;
worker manual press + background ingest + deadline deferral; edition pending/owed naming; ADRs; probe; study.
