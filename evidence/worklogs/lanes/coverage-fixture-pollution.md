# coverage-fixture-pollution — work log

**Wall clock:** 2026-12-16T18:36:21-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 0aab0be8e   **Tip at end:** 0aab0be8e   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T18:36:21-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "canary scan: VISIBILITY_HOME=/tmp/cfp-canary/runs pytest harness/tests/test_visibility_*.py test_observer*.py", "exit": 0, "why": "36 files scanned, only test_visibility_run_completion.py created a lake: 6 fixture run ids, 6 coverage rows"}
{"t": null, "stamp": "none", "cmd": "canary scan remaining 43 harness/tests + 15 scripts/tests files", "exit": 0, "why": "all clean; backend/tests has no visibility lake refs"}
{"t": null, "stamp": "none", "cmd": "probe copy of live lake, VISIBILITY_HOME=/tmp/cfp-probe/runs, pytest test_visibility_run_completion.py", "exit": 0, "why": "before: copy mtime moved; after autouse: byte-identical, fresh canary never created"}
{"t": null, "stamp": "none", "cmd": "pytest test_visibility_run_completion.py with autouse reverted on a tmp VISIBILITY_HOME", "exit": 1, "why": "test_every_test_gets_a_private_lake red before, green after"}
{"t": null, "stamp": "none", "cmd": "cleanup_leaked_coverage_rows.py --apply on shared lake", "exit": 0, "why": "backup /tmp/visibility.duckdb.bak-20261216T183333; deleted 9 test_coverage, 7 coverage_runs, 2 run_blobs fixture rows; 3 real coverage_runs kept"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=0aab0be8e", "exit": 0, "why": "green: 2 changed test files, 46 passed 1 skipped"}
```

## 1. Where I started, and why there

Branch `lane/coverage-fixture-pollution` off `origin/land/final5` = `0aab0be8e`, worktree `/tmp/wt-cfp`.
Read `coverage-evidence-2026-12-16.md` corrections, `docs/harness/HEAD.md`, and the brief first.

## 2. The recon that paid, and the recon that did not

**Paid:** the ambient-canary scan. Setting `VISIBILITY_HOME` to a fresh tmp dir and running each
test file per-file finds every test that writes the lake when the variable is unset, without
mutating the shared lake. 79/79 harness test files scanned (36 visibility/observer + 43 rest);
only `harness/tests/test_visibility_run_completion.py` created a lake, with exactly the six
fixture run ids and six `test_coverage` rows. A static grep of `scripts/tests` + the 15
lake/observe-adjacent files confirmed clean; `backend/tests` has no visibility-lake reference.
**Did not pay:** first trying to infer all leaks from `lake.connect()` grep alone — tests at
`test_visibility_run_completion.py:275,294,308,324,466,485` request only `tmp_path`, so the
static list is right but the canary is what proved no other writer was missed.

## 3. Decisions, and what decided them

- Make the existing `home` fixture in `test_visibility_run_completion.py` `autouse=True` rather
  than add a second fixture: tests that name `home` and tests that omit it now share one private
  lake; `test_every_test_gets_a_private_lake` fails if autouse is reverted.
- Add the no-coverage-row picks to `test_visibility_run_completion.py` (none + note) and the
  complete-run-with-empty-`test_coverage` fallback to `test_visibility_impact.py` because
  `test_visibility_selector.py` is at its 779-line recorded budget (growing it reds `verify-static-changed`).
- Cleaned the shared lake after copying to `/tmp` and matching exact fixture rows by run_id,
  nodeid/source/sha/runner, and `collected_at` test-run timestamps; kept the 3 real coverage attempts
  (`20261214T003150-27873f57e9` vitest, `20261215T061654-afc027a359`, `20261215T065519-ebc174c268`).

## 4. Dead ends, with their price

- Adding the fallback test to `test_visibility_selector.py` (779 lines at base, budget 779):
  +32 lines turned `verify-static-changed` red with `817 lines, budget 779` (a few minutes, reverted,
  moved to `test_visibility_impact.py` at 650/700).
- Assuming the three `coverage_runs` rows collected at 06:45 Dec16 were fixtures: their run dirs
  exist (`fe-coverage2`, `lake-feed-probe`, `fed-edges`) and no test fixture names them; kept them.

## 5. What I could not find

The brief names `harness/tests/test_visibility_report_windows`; no such file exists at this tip
(report coverage lives in `test_visibility_reports.py` and `test_visibility_report_stability.py`,
both green). The brief's moved-path note applies.

## 6. Where I waited

No waiting: the canary scans of all 79 harness test files and the 15 scripts test files completed
without blocking; the shared lake was untouched until the verified backup-and-delete.

## 7. What I would delete, and what I would keep

Delete only the leaked fixture rows (script
`harness-local/agent-workflow/evidence/coverage-fixture-pollution/cleanup_leaked_coverage_rows.py`:
9 `test_coverage`, 7 `coverage_runs`, 2 `run_blobs` for `r1`). Keep the 3 real coverage attempts
above, and keep `runs`/`test_results`/`run_blobs` of real run `20261215T064757-1bd0584a41` (only its
fixture coverage row and overwritten `coverage_runs` row are removed).

## 8. What I would tell the next lane, in three lines

- An autouse `VISIBILITY_HOME` tmp fixture is cheap; a per-test `home` fixture that tests can omit
  is how six tests silently rewrote the shared lake.
- Prove isolation by pointing `VISIBILITY_HOME` at a fresh canary and checking whether a lake file
  appears (or copy the lake to /tmp and compare mtime+bytes); never probe the shared lake directly.
- The optional `graph:` nodeid-vs-file count and stale `1.4 %` docstring belong to a separate
  owner (`impact_numbers.py` / its tests), not this fixture-pollution lane.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
