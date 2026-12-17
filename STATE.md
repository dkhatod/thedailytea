# STATE — lane compose-prefix-cache-1-pass3 (WIP)

Base `origin/land/final5` merged onto pass2 @ `d8cd7f7ce`; worktree `/tmp/wt-cpc1p3`;
branch `lane/compose-prefix-cache-1-pass3`. **No merge, no push.**

## Done

- Both pass2-review red tests diagnosed stale test seams (not behaviour regressions):
  - `fill_ladder` imports `_fill_openings` by value from `settle_ends`; test now patches
    `fill_ladder._fill_openings`.
  - `_search_crowned` moved to `arrange_compat`, which delegates `templates_for` to
    `search.templates_for`; test now patches `search.templates_for` (owning name).
  - Red at d8cd7f7ce (2 failed) → green after seam fix (2 passed, 0.12 s).
- Merge `origin/land/final5` (`ab6df69e9`): derived/docs/state resolved to final5; `docs/decisions.md`
  keeps both telemetry entries and ADR-0196; `pyproject.toml` union = final5 curated contracts
  + `Product code never imports telemetry` + named `app.curated.fanout -> app.config`
  exception (Settings.compose_workers / TDT_COMPOSE_WORKERS). `lint-imports`: 15 kept, 0 broken.
- Per-guard budget coverage in `test_curated_budget.py`: 8 new direct guard tests; each of the
  10 `should_stop` call sites individually mutated to `False` reds test_curated_budget.py.
- `rederive_docs._step` now passes every flag (e.g. `--worktree`) to check, write and verify;
  test updated accordingly.

## Next

- Run rederive (dirty/commit), readme/pins; rederive at FINAL commit; owning selection; checks;
  worklog; final commit.
