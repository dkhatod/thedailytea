# STATE — lane grab-completeness-2

Base: `origin/land/final5` @ 34d5c55b4 + merge `lane/refresh-decisions-1` @ 0b368a6c6 (merge commit 894127268).
Worktree: `/tmp/wt-gc2`, branch `lane/grab-completeness-2`. Brief:
`harness-local/agent-workflow/briefs/grab-completeness-2.md`. Skip OptMem.

## Progress
- [x] merge refresh-decisions-1; census.py takes HEAD import, census_classes union (+grab_probe row)
- [x] 1. source deferral never outlives retention window (refresh_defer.deferral_plan + recent_published
      history + in-run priority backfill); MIN_WINDOW_S 60 s (observed short windows really forget);
      oldest-owed-first due ordering. Tests: test_refresh_defer_window.py (unit),
      test_refresh_defer_window_db.py (slow, forgetting-feed stub; red on old code, green now).
- [ ] 2. backfill: substack archive pagination, paged RSS/Atom (rel=next / WP after=)
- [ ] 3. honest owed/pending: attempts not burnt on retry-after, per-source state, edition names deferred, unverified stated
- [ ] 4. grab-probe completeness scorecard (+ study row shape for eval-loop-rows-1)
- [ ] 5. caps: youtube duration owed, fullstory capped/evicted/refetched visible
- [ ] rederive, checks, study, worklog

## Next command
`uv run pytest backend/tests/test_refresh_defer_window.py backend/tests/test_refresh_defer_window_db.py -q`
(with `TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea_gc2_test`)
