# Lane land-q56 — state

# Lane land-suite-parallel — state

Base `origin/land/final5` = `0aab0be8e`. Branch `lane/land-suite-parallel`; worktree `/tmp/wt-lsp`.

Done and committed: `scripts/land_check.py` owns the parallel suite argv
(`-n auto --dist loadfile -p no:randomly`) and `LAND_SUITE_WORKERS` (default `auto`, refuses
invalid values with exit 2); `scripts/known_reds.py` reuses that argv for nightly `scripts-tests`;
receipt carries `workers`. Shared-repo writers in `scripts/tests` run in a throwaway HEAD worktree
(`scripts/tests/git_fixtures.py::head_tree`; `test_static_delta_base_env` uses two
`head_checkout()` worktrees), so parallel workers never see each other's temp edits. Pins
re-derived on the dirty tree; docs updated (HOWTO-tooling, Makefile, projection-layer-design).

Pins: census, projection doc, concepts ledger and all four wall stamps refreshed on clean commits;
`rederive.py` is idempotent at `8df2a7a80`.

Next command: `make land-suite` with `PATH="/Users/dkat/.pi/agent/bin:$PATH"` on the clean tree,
commit the receipt, then `make tip-audit ARGS=--require-tip` (expect 66/66), `check_sizes
--changed 0aab0be8e`, `static_delta --base 0aab0be8e`.

Open question: none; final receipt wall is the committed `evidence/suite_green.json` `seconds`.
