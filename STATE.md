# Lane `land-train-derive-budgets` — state

**Stack merged** onto `34d5c55b4`: `lane/land-train-derive-docs` @ `9fbe1c1de` + `lane/land-train-tree-provision`
@ `c818f3222`, derived conflicts resolved --ours and re-derived (`630a846c7`, `1f5341c48`).

**In progress:** the budget cluster (`scripts/size_budgets.json` + `scripts/tests/test_check_sizes_write_tree.py`)
in `rederive.DOC_PINS` / `land_train.DERIVED` via a new `scripts/size_pins.py` (--check/--write).

**Last thing that worked:** merged stack tests 52 passed (test_rederive*, test_land_train*); the only red is
`test_check_sizes_write_tree.py` PINNED_WRITTEN_50 — the stacked new >=50 files (the derive-docs scripts), which
is exactly what the new writer re-pins.

**Checks owed at the end:** verify-changed, sizes, static, seam, rederive at the FINAL commit, `tip-audit --require-tip` (the lander's suite receipt), `make log-lint`.

**Next command:** commit the derived census/docs and run the real-train integration.
