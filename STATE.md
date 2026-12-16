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

<<<<<<< HEAD
**Next:** none for this lane — final checks (`rederive.py`, `tip-audit --require-tip`,
`static_delta`, `check_sizes --changed`) run at `458779fc6`+; owner merges/pushes.
=======
- `reports_sql/selection.py` — `selection-cost` report: `selection_runs` joined to its own
  `runs` (receipt excluded) and `test_results` on `run_id`/`file`; selected files, timed tests,
  matched results, selected ms vs suite ms, share, worst 3 files; newest first.
- `reports_sql/_catalogue.py` — `EMPTY_NOTES`/`DEFAULT_LIMITS` split out of `_shared.py`
  (at its 123-line budget) to carry the `selection-cost` absence note.
- `harness/tests/test_visibility_report_selection.py` — red-first tests (join, receipt-only
  excluded, empty lake note + `--strict` exit 2).
- `harness/tests/report_stability_lake.py` — fixture lake split out of the 432-line stability
  test to seed two tied `selection_runs` rows.
- `docs/testing-visibility.md` + `docs/concepts.md` — report row + what it cannot see; concepts
  ledger regenerated.

## Verified at this tip

- `make verify-changed BASE=8c4d8e04f…` green: static 9.7 s + tests 227.2 s = 241.8 s;
  1075 passed, 0 failed, 1 skipped; 80 of 819 test files selected.
- `make verify-static-delta BASE=8c4d8e04f…` PASS (ruff/format/pyrefly/sizes 0 introduced).
- `check_sizes --changed origin/land/final5`: 9 changed files, 0 over budget, 0 over ceiling.
- Live lake: 2 `selection_runs` rows both on `receipt-…` runs with 0 `test_results` →
  `observe report selection-cost` renders `0 rows matched` + the absence note ("not measured").
- `make concepts` green; doc checks (citations, adr index, harness docs, vocab) green; scrub
  findings are pre-existing in four untouched files.

## Next command

Re-derive at the clean final commit (`scripts/rederive.py`), commit pins if any, then
`make tip-audit ARGS=--require-tip`.
>>>>>>> 9b922c760 (docs(worklog): selection-cost — what joined, what the live lake can see, the budget split)
