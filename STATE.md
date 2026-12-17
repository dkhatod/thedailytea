# STATE — lane escape-at-landing

Worktree `/tmp/wt-eal`; branch `lane/escape-at-landing`, based on `origin/land/final5` =
`c0ca5ef29` with `lane/ci-calls-floor-pass2` and `lane/escape-line-semantics` merged `--no-ff`
(derived-only conflicts resolved to final5, re-derived at the tip). Worklog
`evidence/worklogs/lanes/escape-at-landing.md`.

## What is built

- `scripts/land_check.py::run_suite` runs `scripts/tests` through `observe run land-suite -- <pytest
  argv>` (no `--junitxml`), reads `passed/failed/skipped/verdict/stage` back from the `runs` row
  and writes `evidence/suite_green.json` `{digest, sha, passed, failed, skipped, seconds, workers,
  run, when}` (a red suite or a non-green/missing row writes no receipt). `BASE=<tip>` (`make
  land-suite BASE=<sha>`) first records the landing's nodeid-level shadow selection at the head sha
  through `observe affected --record --base <BASE> --head <sha> --pr <sha> --json`.
- `escape_scoring.TRUTH_STAGE = "land-suite"`: a truth run is the landing's full clean
  `stage='land-suite'` observed run at the selection's `head_sha`; another stage at the same sha
  never judges a selection. The base-failure exclusion still reads any clean run at `base_sha`.
- `impact_numbers.escape_scores` / `escape_totals` split out of `escape_report` (one scorer, two
  printers).
- `scripts/escape_rate.py` + `make escape-rate`: `[--last N] [--from <lake.duckdb>] [--json]`,
  reader (exit 0, NOT MEASURED included; exit 2 only on an argument it cannot honour).
- Walls: `harness/selftest.toml` `escape-rate` instrument row, `harness/parameter_proofs.toml` +
  `scripts/parameter_inputs_escape_rate.py`, `explain_non_gates_lane.py` + `explain_provenance*`
  rows, `census_tables.py` (census.py 929 -> 645) + `census.py` view group `escape-rate`.

## Last thing that worked

`make tip-audit ARGS=--require-tip`: 70/71, the 1 red is the suite receipt (the lander's; never run
`land-suite` in a lane). Walls: sabotage 47/47 BITE, parameter-proofs 18/18, scenarios 49, parity
76, all recorded at `bd4fd4d5b`. `rederive.py` green at the tip.

## Next command

The lander runs `make land-suite BASE=<integration tip>` on the merged clean tree (records the
selection + the observed truth run + the receipt), commits the receipt alone, then `make
tip-audit ARGS=--require-tip` (71/71) and `make land-check BASE=<base>`.

## Final checks at 0b64fffd5 + this commit

- `make tip-audit ARGS=--require-tip`: 70/71; the 1 red is the suite receipt (never run `land-suite`
  in a lane).
- `verify_changed --base c0ca5ef29`: 95 of 826 test files selected; 1454 passed / 2 failed in the
  second run, both fixed (provenance import cycle -> `explain_provenance_row.py`; re-pinned the >=50
  written set). Re-run the owning tests after the last commit.
- `check_sizes --changed c0ca5ef29`: 0 over budget; `static_delta --base c0ca5ef29`: PASS; seam
  gate: no seam touches.
- Mutation red-proofs (throwaway worktree): drop stage filter / mode filter / receipt digest check /
  run-row stage check each reddened its named test.
- `make escape-rate` on the shared lake: 3 recorded selections, 0 judged -> NOT MEASURED, exit 0.
