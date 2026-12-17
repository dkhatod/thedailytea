# STATE — lane compose-prefix-cache-1-pass3 (WIP)

Base `origin/land/final5`; lane branches from `lane/compose-prefix-cache-1-pass2` @ `d8cd7f7ce`.
Worktree `/tmp/wt-cpc1p3`; branch `lane/compose-prefix-cache-1-pass3`. **No merge, no push.**

## Done

- Both pass2-review red tests diagnosed as stale test seams (not behaviour regressions):
  - `test_curated_fill_ladder.py::test_the_ladder_runs_on_the_settled_paper_and_fills_it`:
    `fill_ladder` imports `_fill_openings` by value from `settle_ends`; patch `fill_ladder._fill_openings`.
  - `test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`:
    `_search_crowned` moved to `arrange_compat`, which delegates `templates_for` to `search.templates_for`;
    patch `search.templates_for` (the owning name).
- Red at d8cd7f7ce (2 failed) → green after seam fix (2 passed in 0.12s).

## Next

- Merge origin/land/final5 (12 conflicts), resolve pyproject contract union deliberately.
- Followups: per-guard mutation coverage in test_curated_budget.py; rederive --worktree consistency if cheap.
- Checks: owning, verify-changed BASE=0ddc4e9c1, sizes, static, seam, rederive at FINAL, tip-audit --require-tip, log-lint; worklog.
