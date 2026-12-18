# STATE — lane/pr-base-fallback-fit-1

## Done
- Floor 8b4a44baa worktree /tmp/wt-pbff1 and fresh clone /tmp/pbff1-fresh.
- Measured PR-base db5085eb fallback (CI env, 4 workers) and land-check end-to-end; all numbers in the worklog.
- Verdict: memory fits 6144 MB on CI-isolated HOME (peak 3,051 MB); time does NOT fit land_check's 900 s owner-tests cap on 4 vCPU (cpu_s 3364.7 -> 841 s suite floor + ~86 s stages >= 927 s; measured 909.3 s suite + ~86 s under load 23.5). Floor is also static-red in 4.8 s (11 introduced vs db5085eb) and suite-red with 15 pre-existing failures.
- No code/cap edit; Needs-you ruling drafted for owner (900 -> 1200 s, or 8-vCPU runner); floor reds for lander/owner.
- Worklog + STATE written; derived pins and checks in flight.

## Next command
Run rederive at final commit, commit derived pins, then verify-changed BASE=8b4a44baa, sizes, static_delta, seam, tip-audit, log-lint; rerun owning tests if needed.

## Last thing that worked
Owning tests: 94 passed in 85.00 s (scripts/tests/test_verify_changed*.py, test_land_check*.py, test_verify_stages*.py).

## Open question
None blocking; final sha after derived commit.
