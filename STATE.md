# STATE — lane/ci-owner-tests-red

**Next command:** hand this branch to the lander — every check below ran green at `5431f9bc3`
(see `evidence/worklogs/lanes/ci-owner-tests-red.md`); the lander's `make land-suite` writes the
suite receipt, which is the only red left in `make tip-audit ARGS=--require-tip`.

**Open question:** the observed path's nodeids (`verify-changed` → `observe run`) are unit-tested
against the observer's log layout but only CI can confirm them end to end.

**Last thing that worked:** `make verify-changed BASE=4be8047f5` at `30e625062` — green, 15 of 828
selected, static 8.4 s + tests 118.2 s; the 4000 MB cap was not hit. The Linux container at the same
code: 251 passed, 0 failed (the 20 CI-selected files + `test_tests_reds.py`).

## What this lane changed
- `scripts/tests/test_projection_census.py`: the header-sha test read the local branch `land/final5`;
  CI has only `origin/land/final5` (the ref `arm_trace.ANCHOR_REFS` prefers). That was the CI red.
- `scripts/tests_reds.py` (new, 45 lines): `red_lines` (pytest's own `FAILED`/`ERROR` lines, indented,
  deduped, capped at 10) and `with_observer_logs` (reads `<run>/logs/` named by observe's `summary=…`).
- `scripts/tests_cmd.py` (276/277): `run_guarded` returns the child's lines; a red run prints them.
- `scripts/land_check.py`: `_summary`'s owner-tests pattern matches `tests: N passed` /
  `tests: counts not recorded`, so the counts line is the summary, not `selected 20 of 827`.
- `scripts/tests/test_tests_reds.py` (new, 49 lines) and one test in `test_land_check.py`; `EXPECTED`
  172 → 173 (`test_script_cli_imports.py`); census + reachable pins (`live` 305) + doc rows re-derived.

## Checks to run at the tip
`make tip-audit ARGS=--require-tip`, `make log-lint`, `rederive.py`, `check_sizes --changed
4be8047f5`, `static_delta --base 4be8047f5`.
