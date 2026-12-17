# STATE — lane floor-land-check-sizes-base (q67: sizes stage `--base` floor at HEAD == BASE)

Base = `origin/land/final5` @ `4be8047f5`; branch `lane/floor-land-check-sizes-base`; worktree
`/tmp/wt-fcsb`; worklog `evidence/worklogs/lanes/floor-land-check-sizes-base.md`.

## Fixed

- `scripts/land_check.py`: sizes stage argv is now
  `(python, "scripts/check_sizes.py", "--changed", base, "--base", base)`, matching
  `verdict_sources.SIZES_COMMAND`.
- Same pair added to the other callers: `scripts/land_gate.py` (`GATES`), `scripts/quick.py`
  (`stage_sizes`), `scripts/ops_queue.py` (`branch_gates`), `Makefile` (`check-sizes-changed` via
  `$(if $(BASE),--base $(BASE))` to keep the no-BASE refusal, and `verify-static-changed`).
- Tests: new `scripts/tests/test_land_check_sizes.py` (4 tests: exact argv, real HEAD==BASE
  vacuous green, non-empty diff breach red, other callers' argv); `test_check_sizes_write_tree.py`
  written hash re-pinned to include the new >= 50-line test file.
- Doc: `docs/testing-visibility.md` sizes paragraph names the floor's `--changed … --base …` pair.

## Next command

Run the brief's checks (verify-changed, check_sizes, static_delta, seam, rederive, tip-audit,
log-lint), write worklog, final commit, report.

## Open question

None. `check_sizes` refusal kept: its docstring says `--changed` with no `--base`, no claim and no
diff is "nothing measured"; the floor has a base, so the caller names it.
