# STATE — lane/lake-ok (off `lane/instrument-refusals` e524f2117)

**Next command:** `uv run pytest harness/tests/test_visibility_run_completion.py harness/tests/test_visibility_coverage.py harness/tests/test_visibility_selector.py -q -p no:randomly`
— 76 pass. Then `uv run python scripts/check_sizes.py --changed --base e524f2117` (0 over).

**Where this is:** built and green on this branch; the previous lane's state below is superseded
(its record is `evidence/worklogs/lanes/instrument-refusals.md`, §6b corrected by this lane).

- `coverage_runs.ok` now means "these rows are the run's whole coverage". The ingest asks the
  run's own record (`run_completion.run_end`): `run.exit` with `termination` null → complete;
  with a signal or a `KILL_CODES` exit → killed; absent → unknown; and no `run.begin` → the
  dir was never observed (a plugin-only pytest run), so nothing to contradict.
- A refused run prints `NOT MEASURED: coverage for <run> — <executed>/<collected> executed
  before <signal>`, and the row carries `state/finished/executed/collected/reason` in the
  ingest summary (no schema change: `ok` stays the only stored bit, the numbers are derived).
- The consumer (`selector`) reads `run_completion.latest_complete_coverage_run`, prints one
  `_Source:` line naming the run it chose **and** the one it skipped, and never falls back
  silently. `coverage_completeness` (which had no production reader) now prints with
  `stale_ok_line` on `observe ingest`, including when the count is zero.
- History is counted, not rewritten: 2 stale `ok` rows in the shared lake as of 15 Dec
  (`SELECT run_id FROM coverage_runs WHERE ok` + the run dir each one names).

**Open question:** if a lake outlives its run dirs (pruned to the last 20), the derived end is
gone and only the stored `ok` remains — the count then reads 0 rather than 2. Report it as a
measurement, never as "the lake is clean".
