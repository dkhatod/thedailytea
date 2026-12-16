# STATE — lane/quick-clean-tree-sizes-pass2

**Base:** `origin/land/final5` = `9b6d5adb5` (rebased onto the floor tip; the reviewed tip was
`7f4e16a67`, branched from `b88af8a04`). **Worktree:** `/tmp/wt-qcs2`. **Branch:**
`lane/quick-clean-tree-sizes-pass2` (unpushed, no merge).

**Next commands (in this order):**
    make walls-refresh                  # clean tree; commit scripts/tip_stamps.json
    make land-suite                     # clean tree; commit evidence/suite_green.json
    make tip-audit ARGS=--require-tip   # expect 66/66

## What exists (pass 2)

- **Blocker 1 closed.** `docs/projection-layer-design.md` matches the census at the rebased tip:
  quick.py 697, check_sizes.py 435, explain `84/40/11/20/13`, sum
  `84 + 82 + 59 + 43 = 268`. `test_projection_census.py`: 2 failed / 8 passed before → 10 passed.
- **Blocker 2 closed.** `PINNED_WRITTEN_50` re-pinned with the test's own formula (1746 names,
  `bde4707f6eb1cf6cbda656b968589d11c164ae6589b9ab1eb1fcf39fdfb3cdbc`) after
  `test_check_sizes_clean_tree.py` (133) and the grown `scripts/check_sizes_base.py` (82) moved
  the written >= 50 set. `PINNED_ROWS_50` unchanged. Owning tests: 1 failed / 95 passed before →
  97 passed.
- **Followup 1.** `docs/harness/HOWTO-tooling.md` reworded: a dirty working tree with
  `--changed HEAD` checks normally; vacuous green is only the empty diff with a claim or `--base`.
- **Followup 2.** `--changed` refuses every git spelling of HEAD (`HEAD`, `@`, `HEAD~0`, `HEAD^0`,
  `@~0`, `@{0}`) through `check_sizes_base.is_head_spelling`; a named ref at HEAD stays a vacuous
  green. Red-first test added in `test_check_sizes_clean_tree.py` (1 failed / 3 passed → 4 passed).
- Size budgets recorded for `scripts/check_sizes.py` 439 → 435 (the split and the hoisted import);
  census re-derived at this tree (orphan_lines 38938).

## Open question

None. Walls and the suite receipt are re-read at this tip before handoff.
