# STATE — lane ci-owner-tests-red-pass2

Base = `origin/land/final5` @ `34d5c55b4`; branch `lane/ci-owner-tests-red-pass2`; worktree
`/tmp/wt-ciot2`. Commits: stack merge `dc8660e21`, blockers+followups `0865d13b8`, census/reachable/doc
`96133e266`, walls `f17d64bb0`, worklog `ef2b41891`; worklog-aware census 93/46 + doc 307 and the
sabotage re-read at `9930ca9e1` landed at `a92ffc7eb`; this worklog/STATE edit on top.

**Next command (lander):** `make land-suite` on a clean tree at this tip — the only red left in
`make tip-audit ARGS=--require-tip` (69/70, 0 of 4 walls STALE) is the suite receipt, which is the
lander's. No merge, no push, no land-suite/verify-fast/verify-full were run here.

**Open question:** none. Review's 2 blockers closed and re-proved red→green; followups 3, 4, 5 done
(`arm_trace` validates the resolved origin-first anchor; `run_guarded` keeps only the
`tests_reds.TAIL_BYTES` tail at 276/276; new `test_projection_census_ci_ref.py` 37 lines).

**Last thing that worked:** at `a92ffc7eb`: `rederive.py` every pin matches (census 96 universe,
EXPECTED 174, reachable 306, report --check green, walls 0 of 4 stale), `verify-changed BASE=34d5c55b4`
green (19 of 831 selected, 250 passed / 1 skipped, peak 767 MB, 265.6 s), `check_sizes --changed`
0 over / 0 over ceiling (tests_cmd 276/276, test_projection_census 700/700, 3 tiny files exempt),
`static_delta --base` PASS, seam gate no touches; worklog at
`evidence/worklogs/lanes/ci-owner-tests-red-pass2.md`.
