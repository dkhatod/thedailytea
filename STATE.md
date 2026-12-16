# Lane land-q56 — state

# Lane land-suite-parallel — state

Base `origin/land/final5` = `0aab0be8e`. Branch `lane/land-suite-parallel`; worktree `/tmp/wt-lsp`.

Landed work so far: `scripts/land_check.py` owns the parallel suite argv
(`-n auto --dist loadfile -p no:randomly`) and `LAND_SUITE_WORKERS` (default `auto`, refuses
invalid values with exit 2); `scripts/known_reds.py` reuses that argv for the nightly
`scripts-tests`; receipt now carries `workers`. Shared-repo writers in `scripts/tests` were
isolated in a throwaway HEAD worktree (`head_tree` fixture / two checkouts) so parallel workers
cannot see each other's temp edits.

Next command: `make verify-changed BASE=0aab0be8e`; re-derive pins; run the clean-tree parallel
`make land-suite` (with `rg` on PATH) and compare counts/pass-set to the serial baseline; commit
the receipt; re-run `rederive.py` and `make tip-audit ARGS=--require-tip`.

Open question: whether the wall stamps need one refresh (Makefile moved for the parity wall).
