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

Next command: commit this tree, run clean `rederive.py` (report/stamps), commit any pin movement,
then `make land-suite` with `PATH="/Users/dkat/.pi/agent/bin:$PATH"` on the clean tree; commit the
receipt; re-run `rederive.py`, `check_sizes --changed`, `static_delta --base 0aab0be8e`,
`verify-changed`, `make tip-audit ARGS=--require-tip` (expect 66/66).

Open question: whether the wall stamps need one refresh (Makefile moved for the parity wall).
