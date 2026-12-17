# STATE — lane/repo-hygiene-pass2

**Lane:** `lane/repo-hygiene-pass2` · base `lane/repo-hygiene` @ `96cc33350` (not yet landed in
`origin/land/final5`; 14 commits ahead).

**What this lane did:** closed the one BLOCKER in `reviews/repo-hygiene.json` — the final worklog
commit `96cc33350` added a LOG row naming a file the `explain` consumer grep matches, so committed
`evidence/projection/census.json` was stale and `test_the_committed_census_is_what_the_script_prints_now`
exited 1. Re-derived the census at the final tree, updated projection doc §6, stated the rule in
`docs/harness/WORKLOG.md`. Also fixed a pre-existing red reproduced at the base tip:
`test_check_sizes_write_tree.py` (the split's shrunk budget 929 → 781 was never recorded with
`--write`, and `PINNED_WRITTEN_50` was behind three >= 50 files).

**Next command:** none — the lane is ready to hand over. The lander rebases derived-only conflicts
onto `origin/land/final5` and re-runs `scripts/rederive.py` at the merged tree.

**Open question:** the 4 review followups are untouched (out of scope per the brief).

**Last thing that worked:** `uv run python scripts/rederive.py` green at the final commit;
`uv run pytest scripts/tests/test_projection_census.py -q` green; the 7-file owning selection
`100 passed, 1 skipped`; `make verify-changed BASE=96cc33350` exit 0 (12.1 s); `static_delta` PASS.
