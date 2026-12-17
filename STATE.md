# Lane land-train — state

Building `scripts/land_train.py` + `make land-train LANES="lane/a lane/b"` on top of
`origin/land/final5` = `c7178e1f5`. Worktree `/tmp/wt-landtrain`; branch `lane/land-train`;
worklog `evidence/worklogs/lanes/land-train.md`.

Design (frozen):
- planner/resolver pure; runner thin: `Commands(suite, rederive, per_branch, floor_check, tip_audit, own_tests)`
  injected callables, defaults call `land_check.run_suite`, `scripts/rederive.py`,
  `verify_changed.py --base F` + `check_sizes.py --changed F`, `land_check.run_checks`,
  `tip_audit.py --require-tip`, `pytest scripts/tests/test_land_train.py`.
- `land_check.suite_argv` does NOT exist at this base (unlanded `lane/land-suite-parallel`); the train
  calls `land_check.run_suite` so it never re-owns the pytest argv and inherits the parallel argv
  when that lands.
- intermediate merge commits carry no green receipt (tip-audit reads HEAD only) → per-branch proof
  is the diff-scoped half (owner tests + sizes); full floor + suite at the train tip.
- derived set: census.json, test_script_cli_imports.py, reachable_pins.json, report.{md,html},
  tip_stamps.json (all rederive outputs) + evidence/suite_green.json (rewritten by the tip suite).

Next: write `scripts/land_train.py` + red-first `scripts/tests/test_land_train.py`.
