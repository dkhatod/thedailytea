# STATE — lane/ci-owner-tests-red

**Next command:** the Linux container re-run at the final commit (red before / green after), then
`make tip-audit ARGS=--require-tip` and `make log-lint`; hand the branch to the lander.

**Open question:** the observed path's nodeids (`verify-changed` → `observe run`) are unit-tested
against the observer's log layout but only CI can confirm them end to end.

**Last thing that worked:** `make tests FILES="<19 owning files>"` on the committed tree — no failures
from this lane; `make verify-changed BASE=4be8047f5` is the wide proof (may hit the 4000 MB cap).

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
