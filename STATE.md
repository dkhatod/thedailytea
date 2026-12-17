# STATE — lane compose-prefix-cache-1-pass3 (FINAL)

Base `origin/land/final5` @ `ab6df69e9` merged onto `lane/compose-prefix-cache-1-pass2`
@ `d8cd7f7ce`; worktree `/tmp/wt-cpc1p3`; branch `lane/compose-prefix-cache-1-pass3`.
**No merge, no push.**

## Done

- **Both pass2-review red tests are stale test seams, not behaviour regressions** (same source
  behaviour; tests unchanged since 34d5c55b4; splits changed where names are looked up):
  - `test_curated_fill_ladder.py::test_the_ladder_runs_on_the_settled_paper_and_fills_it`:
    `fill_ladder` imports `_fill_openings` by value from `settle_ends`; patch
    `fill_ladder._fill_openings`. Red at d8cd7f7ce (2 failed) → green (2 passed, 0.12 s).
  - `test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`:
    `_search_crowned` moved to `arrange_compat`, whose `templates_for` delegates to
    `search.templates_for`; patch the owning name `search.templates_for`.
- **Merge origin/land/final5 (`ab6df69e9`)**: 12 conflicts; derived/docs/state resolved to final5;
  `docs/decisions.md` keeps both telemetry entries and final5's ADR-0196; `pyproject.toml` union =
  final5 curated contracts + `Product code never imports telemetry` + named
  `app.curated.fanout -> app.config` exception (Settings.compose_workers / TDT_COMPOSE_WORKERS).
  `uv run lint-imports`: 15 kept, 0 broken.
- **Per-guard budget coverage** (`test_curated_budget.py`): 8 new direct guard tests; mutating each
  of the 10 `should_stop` call sites to `False` individually reds `test_curated_budget.py`.
- **`rederive_docs._step`** passes every flag (e.g. `--worktree`) to check, write and verify;
  test updated to the same tree source.
- `test_land_train_derived_docs.py` reads the census view budget dynamically instead of the
  hardcoded 19777 (base-derived pin); fixed after rederive moved `view.py` to 19791.
- Rederive at merged tree: census 96, EXPECTED 182, reachable 322; docs/concepts/projection
  quotes/view updated; report page rederived.
- Checks: sizes 152 changed, 0 over budget, 2 over ceiling named debt; static delta PASS; seam
  gate passed (4 checks: composition, curated, schema); owning tests re-run at final commit;
  `rederive.py` at FINAL commit; `tip-audit --require-tip` (receipt = lander's); `log-lint`.

## Next command

Final commit checks and worklog; lander merges `lane/compose-prefix-cache-1-pass3`.
