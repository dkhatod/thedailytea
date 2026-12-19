# STATE — lane/curated-order-independence-1-pass2

- Worktree /tmp/wt-order1p2 from lane/curated-order-independence-1 @ 0b2a658e0; OptMem skipped.
- DONE: test_mismatched_paths_and_days_refuse_truncation added to backend/tests/test_curated_order_keys.py (41/50 lines, under 50 exempt); no product change; fixture order_keys.py diff 0.
- MUTATION: remove strict=True -> 1 failed (DID NOT RAISE ValueError) + 1 passed in 0.25 s; restore -> 2 passed in 0.10 s; fixture diff 0.
- CHECKS: owning fast tests 16 passed in 3.69 s; verify-static-changed BASE=0b2a658e0 green (1 file); static_delta PASS 0 introduced; check_sizes 0 over/0 ceiling; seam 0; comments 0; rederive done every pin matches this tree; worklog_lint green; tip_audit 96/97 lander-receipt-only red; scenarios stamp refreshed at 5bc10537c via make walls-refresh (green 15.5 s).
- NEXT: final commit of tip_stamps + worklog/STATE/context_map, then clean-tree rederive, log-lint, tip_audit, context_map --check LAST, report final sha. No merge/push.
