# STATE — lane floor-land-check-sizes-base (q67: sizes stage `--base` floor at HEAD == BASE)

Base = `origin/land/final5` @ `4be8047f5`; branch `lane/floor-land-check-sizes-base`; worktree
`/tmp/wt-fcsb`; worklog `evidence/worklogs/lanes/floor-land-check-sizes-base.md`.

## Red first

`scripts/tests/test_land_check_sizes.py` (new file; `test_land_check.py` stays at 550 lines):
- `test_run_checks_passes_the_sizes_stage_one_base_for_change_set_and_floor`: exact sizes argv
  equals `verdict_sources.SIZES_COMMAND`'s tail (currently missing `--base <base>`).
- `test_an_empty_diff_at_the_base_is_the_vacuous_green_not_a_refusal`: real child through
  `run_checks` at HEAD == BASE; currently `sizes · exit 2 · size: name a base to measure the
  branch`.
- `test_a_non_empty_diff_still_measures_the_change_set_against_the_base`: neighbour — adding
  `--base` must leave a real 701-line breach red.

## Next command

Fix `scripts/land_check.py:410` (`--changed base --base base`) and the same missing flag in
`land_gate.py`, `ops_queue.py`, `quick.py`, `Makefile` callers; then run the named checks.

## Last thing that worked

`uv run python scripts/check_sizes.py --changed 4be8047f5 --base 4be8047f5` → exit 0, vacuous
green; same command without `--base` → exit 2 refusal.
