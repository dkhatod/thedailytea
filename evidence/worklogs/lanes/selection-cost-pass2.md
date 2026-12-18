# selection-cost-pass2 — work log

**Base:** `lane/test-window-receipts` = `1e8175ecd` (**stacked**: land test-window-receipts
first; `origin/land/final5` @ `9b6d5adb5` does not contain it, so this branch stays on the lane).
The selection-cost report commits (`8fc0c2614` vs `8c4d8e04f`) are cherry-picked onto this branch.

## The blocker, and the design

The review's structural blocker was exact: `verify_selection.py` wrote `selection_runs.run_id =
lake_receipts.receipt_run_id(row)`; a receipt carries **no** `test_results` by contract, so the
report (`selection_runs JOIN runs WHERE stage <> 'receipt' JOIN test_results`) printed `0 rows
matched` on the live lake; the lane's test fixture seeded a non-receipt run no writer produced.

Chosen writer design (no schema change): `selection_runs.run_id` is the **observed test-bearing
run**. `verify-changed` passes `TDTOBS_TESTS_OBSERVE=verify-changed` and a private
`TDTOBS_RUN_ID_OUT=<temp file>` to its child; `scripts/tests_cmd.py` wraps the guarded
`pytest_counts.py` in `observe run verify-changed -- …` (`binding.py` now recognises
`pytest_counts.py` as a pytest token), the run auto-ingests `test_results`, and
`pointers.publish_run_id` writes `{"schema":1,"run":<id>}` to the private file at start (race-free
across lanes sharing a `VISIBILITY_HOME`, unlike the shared `last/<stage>.json`). The fallback
joins the inner `observe run verify-fast` run through the same file. A stage whose observed run
never started (the browser floor, a fake runner) records a `sel-…` selection id; no `runs` row
carries it, so the report shows the row **not measured** and never invents a join. `make tests`
on its own stays receipt-only. `MEMGUARD_ROW_COPY` (added by the previous lane for the receipt
join) is removed.

The report (`reports_sql/selection.py`) now: joins `verify-changed:%` rows LEFT JOIN `runs` with
`_shared.TEST_RUNS`; joins `test_results` on `run_id` + normalised file (`split_part(nodeid,'::',1)`,
`./` stripped); emits `pr`, `status` (`measured` / `not measured`), selected files/tests/results/ms,
suite ms, share, worst3; shadow selector rows (`coverage`/`fallback`/`all`) are not this report.
`EMPTY_NOTES` and `docs/testing-visibility.md` state the real limit. Stale `_shared` docstrings
in `test_visibility_reports.py` fixed; selection-cost added to the doctrine scan.

One observer fix the real run forced: observed pytest children got `PYTHONPATH=harness/bin`, whose
`harness.py` shadowed the `harness` package in a child project (`test_p8_toy` failed:
`ModuleNotFoundError: harness.core`). `run_core.py` now puts a per-run shim dir carrying only
`tdt_test_visibility` on `PYTHONPATH`.

## Red → green, with real shapes

- Red-first: rewrote `scripts/tests/test_verify_changed_selection.py` to the production shape
  (real pytest through `tests_cmd` + `observe run`, real fallback observe run, sel-id when no run)
  and watched 3 failures before the writer fix (receipt join / no row / 0 report rows).
- Before (base `1e8175ecd`, temp lake `/tmp/selc-before-home`): a real `make verify-changed
  BASE=HEAD` on a tiny change (`scripts/tests_cmd.py` one-char comment) printed
  `selection recorded · run receipt-3fdb0ec70300a97d`; SQL on its lake:
  `[('receipt-3fdb0ec70300a97d','receipt',0)]` — 0 test_results, the old report would say 0 rows.
- After (temp lake `/tmp/selc-final-home`, `VISIBILITY_HOME=…/runs make verify-changed
  BASE=1e8175ecd`, 94 files, 1344 passed, 384 s): `selection recorded · run
  20261216T215134-b0febc7cf1 · 94 test file(s) joined to the run`; SQL shows the run carries
  **1344** `test_results`; `observe report selection-cost` prints
  `20261216T215134-b0febc7cf1 | local | verify-changed:selected | 94 | 1344 | 1344 | 351635.8 |
  351635.8 | 100 | scripts/tests/test_tip_audit.py 38470ms, … | measured`.

## One pollution found and repaired

`rederive.py`'s walls refresh ran `make scenarios`, whose `_caller` invokes `verify_changed.main`
on toy trees with a stub runner; the new sel-… fallback wrote 48 rows into the shared lake
(`head_sha e5131db64`). Fixed `harness/scenarios/observe.py` to run the call under a temp
`VISIBILITY_HOME`; deleted exactly those 48 rows from the shared lake (back to its 2 original
receipt rows). `verify-changed` itself ran only against temp homes.

## Checks (at the final tree)

- 193 passed: `scripts/tests/test_verify_changed.py`, `test_verify_changed_selection.py`,
  `test_tests_cmd.py`, `test_memguard.py`, `harness/tests/test_visibility_report_selection.py`,
  `test_visibility_report_windows.py`, `test_visibility_reports.py`,
  `test_visibility_report_stability.py`, `test_visibility_receipts.py`.
- `check_sizes --changed 1e8175ecd`: 0 over budget, 1 named debt (pre-existing
  `test_visibility_reports.py` 1050/1050).
- `static_delta --base 1e8175ecd`: PASS (0 introduced).
- `make verify-changed BASE=1e8175ecd` (temp `VISIBILITY_HOME`): green.
- `scripts/rederive.py` at the final commit; `make tip-audit ARGS=--require-tip` at 65/65 on this
  branch (the 66th suite check lives on `origin/land/final5` @ 9b6d5adb5, which does not contain
  `lane/test-window-receipts`; the stacked merge gets it).

## Followups taken

Review followups 1–5: EMPTY_NOTES/docs state the real limit; `TEST_RUNS` one owner + doctrine
scan includes selection-cost; stale `_shared` docstrings → `_catalogue.py`; `pr` emitted; nodeid
and `./` normalisation tested (plus shadow rows excluded, not-measured rows tested).

## Three lines for the next lane

- `MEMGUARD_ROW_COPY` is gone; `TDTOBS_RUN_ID_OUT` is the caller-chosen run-id file, and
  `run_core` strips both it and `TDTOBS_TESTS_OBSERVE` from observed children.
- `selection_runs` PK is `(run_id, pr)` and `run_id` is NOT NULL, so "unknown run" is a `sel-…`
  selection id; the report LEFT JOINs and prints `status = not measured`.
- The windows still count any non-receipt run with results (`verify-changed` partial runs can
  enter `file-budget`/`mttr` later); that is the test-window-receipts followup 1, not this lane.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T17:00:29-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=1e8175ecd", "exit": 0, "why": "green at the temp VISIBILITY_HOME"}
```
