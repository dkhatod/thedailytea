# STATE — lane test-window-receipts

**Base:** `origin/land/final5` = `b88af8a04` (brief named `7d95332c6` or later).
**Worktree:** `/tmp/wt-twr` · **Branch:** `lane/test-window-receipts`.

**Next command:** implement `TEST_RUNS` in `reports_sql/_shared.py`, split core.py windows into
`reports_sql/windows.py` (budgets are pinned to the line), then:
`uv run pytest harness/tests/test_visibility_report_windows.py -q -p no:randomly`.

**Red (committed):** `harness/tests/test_visibility_report_windows.py` — 9 tests, 9 failed at
`b88af8a04`: slow/regressions/near-timeout/file-budget/flakes/skip-census/env-attributed/
parameter-flips/route-risk answer 0 rows while 1 393 newer receipt rows starve their windows,
hermeticity lists receipts, mttr marks reds resolved by a later receipt, mttc counts 1 434 runs,
and no `suite-wall` report exists.
