# test-window-receipts — work log

**Wall clock:** 2026-12-16T13:32:21-05:00 → 2026-12-16T14:00:00-05:00 (~28 min)   **Commands:** ~45   **Guarded seconds:** ~320
**Tip at start:** b88af8a04 (land/final5)   **Tip at end:** b1a70405a   **Files touched:** 23

## LOG

```jsonl
{"t": "2026-12-16T13:32:21-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~13:04", "stamp": "derived", "cmd": "git coworktree add -b lane/test-window-receipts /tmp/wt-twr origin/land/final5", "exit": 0, "why": "worktree at the brief's base (b88af8a04, fetched first)"}
{"t": "~13:06", "stamp": "derived", "cmd": "uv run python harness/bin/observe report slow --limit 3", "exit": 0, "why": "red: 0 rows matched with 1,393 receipt rows newer than every test run"}
{"t": "~13:08", "stamp": "derived", "cmd": "uv run python /tmp/pi-twr/before_reports.py", "exit": 0, "why": "red across slow/regressions/flakes/near-timeout/file-budget/skip-census/env-attributed/parameter-flips/route-risk; hermeticity lists receipts; mttc says 1434 runs; suite-wall absent"}
{"t": "~13:18", "stamp": "derived", "cmd": "uv run pytest harness/tests/test_visibility_report_windows.py -q -p no:randomly", "exit": 1, "why": "red-first: 9 failed of 9 before the TEST_RUNS fix"}
{"t": "~13:30", "stamp": "derived", "cmd": "uv run pytest harness/tests/test_visibility_report_windows.py harness/tests/test_visibility_reports.py harness/tests/test_visibility_report_stability.py harness/tests/test_visibility_attribution.py harness/tests/test_visibility_routes.py harness/tests/test_visibility_mttc.py -q -p no:randomly", "exit": 0, "why": "green after fix: 168 passed"}
{"t": "~13:34", "stamp": "derived", "cmd": "uv run python harness/bin/observe report slow --limit 3", "exit": 0, "why": "real lake read-only: worst p95 141958.97 ms; window holds 9,305 distinct tests"}
{"t": "~13:44", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_verify_changed_selection.py -q -p no:randomly", "exit": 1, "why": "red-first: 3 failed of 3 (no selection row, no join, escape_report read a file-level row)"}
{"t": "~13:50", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_verify_changed_selection.py scripts/tests/test_verify_changed.py scripts/tests/test_tests_cmd.py scripts/tests/test_memguard.py harness/tests/test_visibility_impact.py harness/tests/test_visibility_selector.py harness/tests/test_visibility_receipts.py -q -p no:randomly", "exit": 0, "why": "green after MEMGUARD_ROW_COPY + verify_selection.record: 102 passed"}
{"t": "~13:55", "stamp": "observed", "cmd": "make verify-changed BASE=b88af8a04", "exit": 0, "why": "the gate itself: green, static 9.1 s + tests 173.3 s, 22 test files, selection row joined to receipt-c7a594045d3805c4"}
```

## 1. Where I started, and why there

At the caller: the four canned reports a lane reads (`slow`, `file-budget`, `mttr`, `mttc`) over the
shared lake read-only, plus the brief's `product-telemetry-design-2026-12-16.md` §2/§5. `observe
report slow --limit 3` answered `0 rows matched` while a direct query with `stage IS DISTINCT FROM
'receipt'` returned the brief's 9,305-test window and worst p95 141,958.97 ms. Everything else in
the brief checked out on this tree: `selection_runs` was 0, `make verify-changed` wrote nothing,
no suite-wall report existed. One correction: the brief's "file-budget = 8,340 rows" is the newest
test run's `test_results` row count; the report itself groups to **132 file rows** (4,172 timed
tests) in that run. "slow = 9,305 tests" is the 20-run window's distinct nodeids (4,183 of them
carry timings, so `slow` returns 4,183 rows).

## 2. The recon that paid, and the recon that did not

- `grep -rn 'FROM runs' reports_sql/*.py` found **12** windows, not the brief's five: `skip-census`,
  `env-attributed`, `parameter-flips`, `hermeticity`, `mttr` (core.py), `mttc` (attribution.py),
  `route-risk` (routes.py) had the same defect. `mttr` was worse than empty: a later receipt
  closed every red ("resolved" with no test run), and `mttc` counted 1,434 runs instead of 28.
- `check_sizes --changed` before editing showed every module **at its recorded budget to the line**
  (`core.py` 572/572, `_shared.py` 123/123, `routes.py` 163/163): any added line is a red. That
  turned the fix into a split (`reports_sql/windows.py`, `_catalogue.py`) rather than edits in place.
- Reading `receipt_run_id` and `memguard.sh` `record_row` showed the join is possible without a
  schema change: the guard can copy its own JSON row to a caller-chosen path, and the row hashes
  to the `runs.run_id`. The first idea (scan `receipts.jsonl` after the run) was dropped — the
  file is shared and append-racey across lanes.
- Recon that bought nothing: reading `scripts/impact.py`'s single-file report path (the change is
  in the branch path and `verify_changed.py`); checking `make life` (it does not exist on this tree).

## 3. Decisions, and what decided them

- **One exclusion, one owner:** `TEST_RUNS = "stage IS DISTINCT FROM 'receipt'"` in `_shared.py`,
  interpolated by every window; a doctrine test scans `reports_sql/*.py` for the literal and for
  every window report's rendered SQL. Reversible in one edit.
- **Split, do not compress:** the 10 run-window specs moved to `reports_sql/windows.py` beside the
  new `suite-wall`; `DEFAULT_LIMITS`/`EMPTY_NOTES` moved to `_catalogue.py`. Both new files are
  under the ceiling and every old file is at or below its budget (`check_sizes`: 0 over).
- **The join is the receipt row the gate's child wrote**, discovered by `MEMGUARD_ROW_COPY` (a
  private copy of the guard's exact row) and hashed by `lake_receipts.receipt_run_id`; the recorder
  folds pending receipts first so a fallback `verify-fast` row exists before the join. Selected rows
  carry the selected test *files* (impact selects files), `mode=verify-changed:selected|fallback`,
  and `escape_report` now scores only the shadow selector's `coverage`/`fallback`/`all` modes.
- **`suite-wall` is per run, not per file:** `file-budget` already answers the file rollup for the
  latest run; the missing view was the wall `finished_at - started_at` over recent runs vs a 600 s
  constant (measured 16 Dec: full verify-fast 122–161 s, one red 883 s, kill 2,400 s).

## 4. Dead ends, with their price

- `attribution.py`/`routes.py` first edited by hand with an f-string but no import (`NameError`
  only visible at render) — caught by the new test in one run, ~1 min.
- A test fixture made `test_flaky` fail in the wrong window run; the flakes report honestly found
  three *other* pass+fail tests, which exposed the fixture, not the code (~2 min).
- `ruff`/pyrefly fences: `subprocess.run` under `scripts/` and `harness/` is pinned; switched to
  `harness.core.proc.run`. The raw-runner red arrived only in `verify-static-changed`, ~4 min.

## 5. What I could not find

- No report of suite wall per **file/module** or per **selected set** (the study's line 3 second
  half). `suite-wall` gives per-run wall + result count and `file-budget` gives per-file time in the
  latest run; a selected-set cost row would need per-run joins over `selection_runs` ×
  `test_results`, which no report reads yet. A view or query would be the next small lane.
- `make life` named in the brief does not exist on this tree (`grep`ed Makefile targets).
- The frontend `make tests-fe` path writes no run row (no guard, no observe run), so a frontend
  stage cannot join; `verify_selection.record` skips it by construction rather than inventing an id.
- Docs ledger (`docs/concepts.md`) was **already stale at b88af8a04** against its own tree
  (`concepts.py --check` red on a clean checkout of the base); regenerated here, which also fixed
  that base drift (21 unrelated rows from earlier merges).

## 6. Where I waited

`make verify-changed` spent 173.3 s in its tests (391 passed) plus 9.1 s static; the red-first
`test_verify_changed_selection.py` runs a real pytest through `tests_cmd` (~4 s).

## 7. What I would delete, and what I would keep

Delete: the hand-written `receipts.jsonl` scan as a way to identify a run — the guard's row copy is
exact and race-free. Keep: the doctrine test that scans the sources for a copied SQL predicate; it
is the only thing that makes "one owner" mechanical.

## 8. What I would tell the next lane, in three lines

1. Check `check_sizes --changed --base <base>` before planning edits: modules here are at 100 % of
   their line budget, so plan a split or keep the edit line-neutral.
2. `lake_receipts.receipt_run_id(row)` is the join key for any guarded command; `MEMGUARD_ROW_COPY`
   hands you the exact row without touching the shared `receipts.jsonl`.
3. `docs/concepts.md` needs `make concepts ARGS=--write` after any new module/spec (and check the
   committed ledger before blaming your own diff for staleness).

## 9. Honest numbers

- 1,393 receipt rows starved 12 window reports over 143,612 `test_results` rows — *evidenced*
  (lake query before/after; `slow` 0 → 4,183 rows, worst p95 141,958.97 ms at the 18:23
  snapshot; the lake is live and other lanes added three verify-fast runs by 18:46, pushing the
  16:12 run out of the 20-run window so the same report then read worst p95 79,930.33 ms over
  31 runs).
- `mttc`: 1,434 runs → 28; `mttr`: 3 false "resolved" rows corrected (one now `unresolved`) —
  *evidenced* (`observe report mttr` before/after).
- `selection_runs`: 0 → 1 row joined to `receipt-c7a594045d3805c4` (22 test files, 14 changed
  files) from one real `make verify-changed` — *evidenced* (lake row + gate line).
- `verify-changed` cost 186.3 s for the whole lane check — *evidenced* (its own receipt line).
- Estimated saved wall for future lanes reading these reports: *unevidenced*, not counted.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief named files; `grep -rn` over `reports_sql` was the direct query).
- `make explain` — not_used (no gate red needed explaining beyond `verify-static-changed`'s output).
- `make cost` — not_used (no new heavy run; `make tests` inside verify-changed priced its own cap).
- `make verdict` — not_run (merge gate is the owner's; `verify-changed` plus owning tests were the brief's proof).
- `make reds` — not_used (base reds checked directly: `concepts --check` at b88af8a04 in a detached worktree).
- `make lanes` — not_run (single lane on a fresh branch, no shared-file conflict expected).
- `make sabotage` — not_run (wide gate; owner's call per HEAD.md "never start verify-fast/full in a lane").
