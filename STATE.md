# STATE — lane test-window-receipts

**Base:** `origin/land/final5` = `b88af8a04`. **Branch:** `lane/test-window-receipts` (worktree `/tmp/wt-twr`).

**Done.**
1. Receipt exclusion (item 1): `reports_sql/_shared.py::TEST_RUNS = "stage IS DISTINCT FROM
   'receipt'"` is the one owner; applied in the new `reports_sql/windows.py` (slow, regressions,
   near-timeout, file-budget, flakes, skip-census, env-attributed, parameter-flips, hermeticity,
   mttr), `attribution.py` (mttc), `routes.py` (route-risk) and `COMPLETE_RUNS` (budget/quality).
   `reports_sql/_catalogue.py` holds `DEFAULT_LIMITS`/`EMPTY_NOTES` so `_shared.py` stays in budget.
   Real lake read-only: `slow --limit 3` worst p95 141958.97 ms (window holds 9,305 tests / 138,078
   results; 4,183 carry timings), `file-budget` 132 file rows, `mttc` 28 runs, `mttr` false
   resolutions gone. Tests: `harness/tests/test_visibility_report_windows.py` (9 red → green).
2. Selection recording (item 2): `scripts/memguard.sh` honours `MEMGUARD_ROW_COPY=<path>` (private
   copy of its exact JSON row); `harness/bin/tdt_test_visibility/verify_selection.py` folds pending
   receipts and inserts `selection_runs` with `run_id` = that receipt row (`runs.run_id`),
   `mode=verify-changed:selected|fallback`, selected test files + rule, changed files, resolved
   base/head shas. `scripts/verify_changed.py` passes the copy path per stage and records
   best-effort. `impact_numbers.escape_report` scores only `coverage|fallback|all` modes.
   Red-first: `scripts/tests/test_verify_changed_selection.py` (3 red → green). Real
   `make verify-changed BASE=b88af8a04`: green, 391 passed, row `receipt-c7a594045d3805c4`
   (22 test files, 14 changed files) joined to its run.
3. Suite-wall (item 3): new report `suite-wall` in `windows.py` — per test-bearing run wall
   `finished_at - started_at` vs 600 s constant, result count, BREACH/within budget; empty note in
   `_catalogue.py`. `file-budget` stays the per-file rollup. Docs: `docs/testing-visibility.md`
   (§2, §4, §11 table, known gaps), `docs/concepts.md` regenerated (base was already stale there).

**Next:** none for this lane — final checks (`rederive.py`, `tip-audit --require-tip`,
`static_delta`, `check_sizes --changed`) run at `458779fc6`+; owner merges/pushes.
