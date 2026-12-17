# STATE — lane floor-land-check-sizes-base-pass2 (closes the 2 unpaired size-gate callers)

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/floor-land-check-sizes-base-pass2`;
worktree `/tmp/wt-fcsb2`; stacked on `lane/floor-land-check-sizes-base` @ `3f7571191` (merge
commit `d6d6ae04f`, conflicts resolved to base for derived pins/STATE/report doc).
Worklog `evidence/worklogs/lanes/floor-land-check-sizes-base-pass2.md`.

## Done

- One owner: `verdict_sources.sizes_argv(base, script=...)` returns
  `("scripts/check_sizes.py", "--changed", base, "--base", base)` and `SIZES_COMMAND` derives from
  it. Switched all callers: land_check, land_gate, quick, ops_queue, verdict, verdict_sources,
  static_delta, sabotage_catalogue, verify_commit, land_train (Makefile's two spellings stay pinned
  by `test_the_makefile_size_callers_pair_changed_with_the_same_base`).
- `verify_commit._check_sizes` now measures `--changed <base> --base <base>` and its proof-row
  label names the pair; `land_train.default_per_branch` uses the pair (and the redundant
  `default_suite` wrapper was dropped to stay at budget).
- Red-first tests: `test_land_check_sizes.py` helper/argv/real-HEAD==BASE proof-row/sw
  induction/sweep tests; `test_verify_commit.py`'s vacuous test pins the Fake's `check_sizes.py`
  argv. `executed` moved to `verdict_answer` (pure rule) and re-exported to stay under
  `verdict_sources.py`'s 537 budget; `sabotage_discovery` Makefile guard regex now requires
  `--base`.

## Next command

`rederive.py` on the clean tree after this commit; then re-quote pinned docs/test pins, refresh
only stale walls, `make verify-changed BASE=34d5c55b4`, `check_sizes --changed`, `static_delta`,
seam gate, `tip-audit --require-tip`, `make log-lint`.

## Open question

None. Suite receipt red is the lander's.
