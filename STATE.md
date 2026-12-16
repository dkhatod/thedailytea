# STATE — lane test-window-receipts

**Base:** `origin/land/final5` = `b88af8a04`.
**Worktree:** `/tmp/wt-twr` · **Branch:** `lane/test-window-receipts`.

**Done (item 1 + 3):** `reports_sql/_shared.py` owns `TEST_RUNS = "stage IS DISTINCT
FROM 'receipt'"`; every run-window CTE applies it (new `reports_sql/windows.py` holds
slow/regressions/near-timeout/file-budget/flakes/skip-census/env-attributed/
parameter-flips/hermeticity/mttr + new `suite-wall`; `attribution.py` MTTC ordering and run
count; `routes.py` newest_runs; COMPLETE_RUNS for the budget/quality reports).
`DEFAULT_LIMITS`/`EMPTY_NOTES` split into `reports_sql/_catalogue.py` so `_shared.py`
stays under its line budget. Real lake (read-only): `slow --limit 3` worst p95 141958.97 ms
(window 20 holds 9,305 distinct tests), `file-budget` 132 file rows, `suite-wall` 28 runs
(one BREACH 882.9 s), `mttc` now 28 runs, `mttr` false resolutions gone.

**Next command:** item 2 — red-first test for `verify-changed` writing a `selection_runs`
row joined to the run it performed (`MEMGUARD_ROW_COPY` row copy → `receipt_run_id`).
