# STATE — lane/curated-order-independence-1-pass2

- Worktree /tmp/wt-order1p2 from lane/curated-order-independence-1 @ 0b2a658e0; OptMem skipped.
- TEST-ONLY: added test_mismatched_paths_and_days_refuse_truncation to backend/tests/test_curated_order_keys.py (41/50 lines) pinning day_rows zip(strict=True) against silent truncation; no product change.
- MUTATION: removed strict=True -> 1 failed (DID NOT RAISE ValueError), 1 passed; restored -> 2 passed in 0.10 s; fixture diff 0.
- FAST OWNERS: 16 passed in 3.69 s (order_keys, order_independence, cache_isolation, flow_memo).
- NEXT: verify-static-changed BASE=0b2a658e0, static_delta, check_sizes, seam, context_map, rederive, tip_audit, worklog/lint, final commit. No merge/push.
