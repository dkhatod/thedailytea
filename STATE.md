# STATE — lane ci-owner-tests-red-pass2

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/ci-owner-tests-red-pass2`; worktree
`/tmp/wt-ciot2`; stacking `lane/ci-owner-tests-red` @ `ddfd51cd6` (2 blockers + followups).

**Next command:** fix blocker 1 (`tests_cmd.py:259` passes `code` as `limit` — pass `RED_SHOWN`),
blocker 2 (`land_check._summary` owner-tests pattern `\d+ of \d+` matches cap_line — anchor it),
followups 3 (`arm_trace.py` CLI validates default local branch before `resolve_anchor`) and 5 (new
local regression test pinning `origin/land/final5`), then re-derive at the final commit.

**Open question:** whether followup 4 (`run_guarded` whole-log buffer) fits `tests_cmd.py` 276/276.

**Last thing that worked:** merge of `ddfd51cd6` resolved (census/doc/stamps to ours, STATE rewritten,
`test_script_cli_imports` EXPECTED 174 with both scripts named).
