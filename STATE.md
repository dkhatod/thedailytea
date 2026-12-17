# STATE — lane verify-changed-parallel

Branch `lane/verify-changed-parallel` (worktree `/tmp/wt-vcp`, base `8abaa7ce6` = `origin/land/final5`).
Worklog: `evidence/worklogs/lanes/verify-changed-parallel.md`; report in the lane's final message.

## What is done

- `scripts/land_check.py`: `worker_flags(width)` owns `-n <width> --dist loadfile -p no:randomly`;
  `clamped_workers()` owns the `LAND_SUITE_WORKERS` knob at the profile clamp (2 laptop-shared,
  4 laptop-solo, knob as asked on `ci`). `suite_argv` passes the knob text (argv unchanged);
  `tests_cmd.child` adds the clamped flags from `PARALLEL_FROM = 2` selected files.
- `scripts/tests_cmd.py` 277 lines (budget 277); receipt/lake half moved to `scripts/tests_record.py`.
- `conftest.py`: `ROOT` on `sys.path` at import — xdist workers skip `_clamp_xdist`, so top-level
  `from harness...` test modules failed worker collection (measured: `test_known_reds.py`).
- Parallel tests: `scripts/tests/test_tests_cmd_parallel.py` (6 tests); clamp tests in
  `scripts/tests/test_land_check.py`; check_sizes pins updated (`test_check_sizes_write_tree.py`).
- Walls refreshed at `dc34bb3e9`: scenarios 49 cases green, parity 76 passed green.
- Proof (11 test files, 175 tests, laptop-shared): serial 198 s / peak 202 MB vs parallel 115 s /
  peak 198 MB, same 174 passed / 1 skipped / 0 failed. Base @8abaa7ce6 serial: 166 passed, 198 s,
  peak 211 MB (the 9 extra are the new owning tests).

## Last thing that worked

`make verify-changed BASE=8abaa7ce6` green (after the split), `make verify-static-changed
BASE=8abaa7ce6` green (6 files, 0 over budget), owning tests 83 passed in 23 s under `-n 2`.

## Next command at the final commit

`make verify-changed BASE=8abaa7ce6`, `make check-sizes-changed BASE=8abaa7ce6`,
`make verify-static-delta BASE=8abaa7ce6`, `make tip-audit ARGS=--require-tip` (expect 65/66 with the
1 `suite green at this tree` red, which is the lander's — never run `make land-suite`).

## Open question

None blocking. Left for the lander: the `evidence/suite_green.json` receipt and the merge/push.
