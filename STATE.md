# STATE — lane/curated-order-independence-1-pass2

- Worktree /tmp/wt-order1p2 from lane/curated-order-independence-1 @ 0b2a658e0; OptMem skipped.
- DONE: test_mismatched_paths_and_days_refuse_truncation added to backend/tests/test_curated_order_keys.py (41/50 lines, under 50 exempt); no product change; fixture order_keys.py diff 0.
- MUTATION: remove strict=True -> 1 failed (DID NOT RAISE ValueError) + 1 passed in 0.25 s; restore -> 2 passed in 0.10 s.
- CHECKS: owning fast tests 16 passed in 3.69 s; verify-static-changed BASE=0b2a658e0 green (1 file; context-map green after write); static_delta PASS; check_sizes 0 over/0 ceiling; seam 0; comments 0; worklog_lint green; rederive clean on dirty tree skipped report/stamps.
- OPEN: tip_audit 96/98 with suite stale + scenarios stamp stale (test file input changed); next run make walls-refresh on clean tree, commit refreshed stamp, final rederive/context_map/check.
- No merge/push.
