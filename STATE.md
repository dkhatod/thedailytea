# STATE — lane ci-owner-tests-red-pass2

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/ci-owner-tests-red-pass2`; worktree
`/tmp/wt-ciot2`; stacking `lane/ci-owner-tests-red` @ `ddfd51cd6` (2 blockers + followups 3, 4, 5).

**Next command:** re-derive at the final commit — `uv run python scripts/rederive.py`, re-quote
`docs/projection-layer-design.md` §6 (consumer sum), `make walls-refresh` if inputs moved, then
`make verify-changed BASE=34d5c55b4`, `check_sizes --changed`, `static_delta --base 34d5c55b4`,
seam gate, `tip-audit --require-tip`, `make log-lint`; write the lane worklog.

**Open question:** none for blockers; followup 4 fixed in place (`run_guarded` holds only the
`tests_reds.TAIL_BYTES` tail, `tests_cmd.py` stays 276/276).

**Last thing that worked:** owning tests green — `test_tests_reds`, `test_arm_trace`,
`test_script_cli_imports` (EXPECTED 174), `test_land_check`, `test_verify_changed*`,
`test_projection_census_ci_ref`; only census/doc derived pins remain (expected after the fixes).
