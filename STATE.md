# STATE — lane/instrument-refusals

**Next command:** `sh harness-local/agent-workflow/memguard.sh 8000 400 env TDT_COVERAGE_NIGHTLY=1 make test-visible`
and read the last two lines: `0 collection error(s)` (no sentence) and `passed > 0` with `covered` rows.

**Where this is:** both P0s are committed (`d6d38dc32`, `49c36da39`, docs in the commit after).

- P0-1 `make selftest` with no `rg` → fixed in `harness/core/selftest.py` (`shutil.which` → rg,
  then `grep -rF -l -s --null`; neither → `NOT MEASURED: neither rg nor grep is available` on the
  row, exit 1). Proven: rc 2/2142 B traceback before, rc 0/2441 B green after on the same
  `PATH=/usr/bin:/bin:/opt/homebrew/bin`, and rc 2/2703 B with 5 `NOT MEASURED` rows and no
  traceback when neither tool is on PATH.
- P0-2 the feed → `run_core` hands the child `TDTOBS_COVERAGE_NIGHTLY` (the app refuses any
  unknown `TDT_` name), and a collection error is `NOT MEASURED: k collection error(s), first:
  <file>: <reason>` with exit 2 (`collection.py`, `pytest_plugin.pytest_collectreport`,
  `summary.collection_errors`).

**Open question:** `TDT_CAPACITY` / `TDT_WEIGHT` / the other memguard knobs are the *same*
collision (a `TDT_` name the app does not know): running the feed under
`TDT_CAPACITY=0 memguard.sh …` reproduces one collection error, first: `unknown environment
variable(s): TDT_CAPACITY`. Out of this lane's brief (memguard's interface, not the feed's);
it needs its own lane.

**Last thing that worked:** the scoped tests `harness/tests/test_observer.py`,
`test_selftest.py`, `test_observer_refusals.py`, and `check_sizes --changed` rc 0.
