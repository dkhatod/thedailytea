# STATE — lane selection-cost-pass2

**Base:** `lane/test-window-receipts` = `1e8175ecd` (**unmerged stack** — land
`lane/test-window-receipts` first; `origin/land/final5` @ `9b6d5adb5` does not contain it).
**Branch:** `lane/selection-cost-pass2`; the selection-cost report commits (`8fc0c2614` vs
`8c4d8e04f`) are cherry-picked onto it.

## What exists

- **Writer:** `verify_changed` runs its selected pytest through `observe run verify-changed`
  (`TDTOBS_TESTS_OBSERVE` in `scripts/tests_cmd.py`; `binding.py` recognises
  `pytest_counts.py`), publishes the run id to a private `TDTOBS_RUN_ID_OUT` file
  (`pointers.py`), and records `selection_runs.run_id` = that test-bearing run (fallback joins the
  inner `observe run verify-fast`). No observed run → `sel-…` selection id shown *not measured*.
  `MEMGUARD_ROW_COPY` removed. `run_core` uses a plugin-only shim on `PYTHONPATH` (no `harness.py`
  shadow in child projects).
- **Report:** `reports_sql/selection.py` LEFT JOINs `verify-changed:%` rows to `runs` with
  `_shared.TEST_RUNS`, joins `test_results` on `run_id` + normalised file, emits `pr` and `status`
  (`measured`/`not measured`), selected ms/suite ms/share/worst3; shadow rows excluded.
  `_catalogue.py` EMPTY_NOTE + `docs/testing-visibility.md` state the real limit.
- **Tests:** production-shape `test_verify_changed_selection.py` (red-first 3 failed), report tests
  (pr, nodeid/`./` normalisation, not-measured rows, shadow exclusion), doctrine includes
  selection-cost, docstrings fixed, product-fact pin kept at 96.
- **Scenario isolation:** `harness/scenarios/observe.py` runs `verify_changed` under a temp
  `VISIBILITY_HOME`.

## Verified

- 193 passed (selection + reports + verify_changed + tests_cmd + memguard + stability + receipts).
- `check_sizes --changed 1e8175ecd`: 0 over budget (1 pre-existing named debt).
- `static_delta --base 1e8175ecd`: PASS.
- Real `VISIBILITY_HOME=/tmp/selc-final-home/runs make verify-changed BASE=1e8175ecd`: green;
  selection row `20261216T215134-b0febc7cf1` joined a test-bearing run with 1344 results;
  `observe report selection-cost` measured it (selected_files 94, selected_tests 1344, share 100).
- `rederive.py` at the final commit; `tip-audit --require-tip` 65/65 on this stacked branch (66/66
  only after `lane/test-window-receipts` lands on origin/land/final5).

## Next command

None — owner merges `lane/test-window-receipts` first, then this branch; push/merge not done here.
