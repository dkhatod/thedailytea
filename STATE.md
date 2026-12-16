# STATE — lane selection-cost-pass2

**Base:** `lane/test-window-receipts` = `1e8175ecd` (**unmerged stack**: land test-window-receipts
first). **Branch:** `lane/selection-cost-pass2`. The selection-cost report commits (`8fc0c2614`
vs `8c4d8e04f`) are cherry-picked onto this branch.

## What exists

- **Writer** (`scripts/verify_changed.py` + `harness/bin/tdt_test_visibility/verify_selection.py`
  + `pointers.py`): the gate's selected pytest child runs through `observe run verify-changed`
  (`TDTOBS_TESTS_OBSERVE=verify-changed` in `scripts/tests_cmd.py`), so the lake holds a
  **test-bearing** run with `test_results`. `TDTOBS_RUN_ID_OUT` publishes its `run_id` to the
  gate's private temp file; the fallback joins the inner `observe run verify-fast` run the same
  way. `selection_runs.run_id` is that run id; when no observed run started (frontend floor, fake
  runner) the row records a `sel-…` selection id (no fabricated join). `MEMGUARD_ROW_COPY` removed.
- **Report** (`reports_sql/selection.py`): LEFT JOIN `verify-changed:%` selection rows to
  `runs` with `{TEST_RUNS}` and `test_results` on `run_id` + normalised file
  (`split_part(nodeid,'::',1)`, `./` stripped); emits `pr`, `status` (`measured` / `not
  measured`), selected files/tests/results/ms, suite ms, share, worst3. Shadow selector rows are
  not part of it. `_catalogue.py` EMPTY_NOTE + `docs/testing-visibility.md` state the real limit.
- **Binding**: `binding.py` recognises `scripts/pytest_counts.py` as a pytest token so
  `observe run` can observe the canonical test command.
- **Tests**: `scripts/tests/test_verify_changed_selection.py` rewritten to the production shape
  (real pytest through `tests_cmd` + `observe run`; report row measured); report tests updated
  (pr, normalisation, not-measured rows, shadow exclusion); doctrine scan includes selection-cost.

## Verified at this tip (working tree, pre-commit)

- red-first: 3 new selection tests failed before the writer fix (receipt join / no row).
- 193 passed: `test_verify_changed.py`, `test_verify_changed_selection.py`, `test_tests_cmd.py`,
  `test_memguard.py`, selection/windows/reports/stability/receipts suites.
- `check_sizes --changed 1e8175ecd`: 0 over budget, 1 named debt (pre-existing test_visibility_reports 1050/1050).

## Next command

Commit, regenerate `docs/concepts.md` (`make concepts ARGS=--write`), then run the real
`VISIBILITY_HOME=/tmp/... make verify-changed BASE=1e8175ecd`, `observe report selection-cost`,
static delta, `check_sizes --changed`, `rederive.py`, `tip-audit --require-tip` (66/66).
