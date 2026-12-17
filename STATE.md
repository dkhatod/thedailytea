# STATE — lane ci-owner-tests-red-pass2

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/ci-owner-tests-red-pass2`; worktree
`/tmp/wt-ciot2`; stacking `lane/ci-owner-tests-red` @ `ddfd51cd6`; stacking commit `dc8660e21`;
fix `0865d13b8`; derived `96133e266`; walls `f17d64bb0`; worklog + this STATE on top.

**Next command (lander):** `make land-suite` on a clean tree at this tip (the only red left in
`make tip-audit ARGS=--require-tip`, 69/70, is the suite receipt) — no merge/push done here.

**Open question:** none. Review's 2 blockers closed and re-proved; followups 3, 4, 5 fixed
(`arm_trace` validates the resolved origin-first anchor; `run_guarded` keeps only the
`tests_reds.TAIL_BYTES` tail at 276/276; new `test_projection_census_ci_ref.py` 37 lines).

**Last thing that worked:** `rederive.py` green at `96133e266` (census 96 universe, EXPECTED 174,
reachable 306, walls 4/4 re-read green), `verify-changed BASE=34d5c55b4` green (19 of 831 selected,
250 passed / 1 skipped, peak 609 MB), `check_sizes --changed` 0 over, `static_delta --base` PASS,
seam gate no touches; worklog at `evidence/worklogs/lanes/ci-owner-tests-red-pass2.md`.
