# STATE — lane/pr-base-fallback-fit-1

## Done
- Floor 8b4a44baa worktree /tmp/wt-pbff1 and fresh clone /tmp/pbff1-fresh.
- Measured PR-base db5085eb fallback (CI env, 4 workers) and make land-check end-to-end (42.1 s, 2 of 7 steps red). All numbers in evidence/worklogs/lanes/pr-base-fallback-fit-1.md.
- Verdict: memory fits 6144 MB on CI-isolated HOME (peak 3,051 MB, 4 workers; 2,608 MB, 8 workers); time does NOT fit land_check's 900 s owner-tests cap on 4 vCPU (cpu_s 3,364.7 -> 841 s suite floor + ~86 s measured stages >= 927 s; measured 909.3 s suite + ~86 s under load1 mean 23.5). Floor is also static-red in 4.8 s (11 introduced vs db5085eb) and suite-red with 15 pre-existing failures.
- No code/cap edit; Needs-you ruling drafted for owner (owner-tests cap 900 -> 1200 s, or 8-vCPU runner); floor reds for lander/owner.
- Worklog, STATE, evidence/context-map.json and scripts/tip_stamps.json (scenarios wall read at b603f3e56) committed; rederive byte-identical at final commit (0/4 walls stale).
- Checks at final tree: owning tests 94 passed in 85.00 s; static_delta PASS (0 introduced, 11 pre-existing); sizes whole green 0 over budget (29 over ceiling named debt), changed vacuous (no scoped code); seam exit 0; tip-audit 91/92 with the one red = evidence/suite_green.json stale (receipt is the lander's); log-lint exit 0 (220 logs, 0 red).

## Next command (for lander)
Re-earn evidence/suite_green.json with make land-suite; owner to rule on the 900 s cap / runner; fix floor static and 15 suite reds.

## Last thing that worked
verify-changed BASE=8b4a44baa exit 0 (16.3 s, doc sweeps green, 0 python changed); rederive byte-identical; log-lint 0 red.
