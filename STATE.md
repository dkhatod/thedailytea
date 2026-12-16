# STATE — lane/quick-clean-tree-sizes-pass2

**Base:** `origin/land/final5` = `9b6d5adb5` (rebased onto the floor tip; the reviewed tip was
`7f4e16a67`, branched from `b88af8a04`). **Worktree:** `/tmp/wt-qcs2`. **Branch:**
`lane/quick-clean-tree-sizes-pass2` (unpushed, no merge).

**Next command:** none — handoff. Re-run `make land-suite` only after any tracked-file edit at
this tip (its receipt digest covers `git ls-files -s` minus the receipt itself).

## What exists (pass 2, complete)

- **Blocker 1 closed.** `docs/projection-layer-design.md` matches the census at the rebased tip:
  quick.py 697, check_sizes.py 435, explain `84/40/11/20/13`, tip-audit `60/25/3/11/21`, sum
  `84 + 82 + 60 + 43 = 269`. `test_projection_census.py`: 2 failed / 8 passed before → 10 passed.
- **Blocker 2 closed.** `PINNED_WRITTEN_50` re-pinned with the test's own formula (1746 names,
  `bde4707f6eb1cf6cbda656b968589d11c164ae6589b9ab1eb1fcf39fdfb3cdbc`) after
  `test_check_sizes_clean_tree.py` (133) and the grown `scripts/check_sizes_base.py` moved the
  written >= 50 set. `PINNED_ROWS_50` unchanged. Owning tests: 1 failed / 95 passed before → 97
  passed.
- **Followup 1.** `docs/harness/HOWTO-tooling.md` reworded: a dirty working tree with
  `--changed HEAD` checks normally; vacuous green is only the empty diff with a claim or `--base`.
- **Followup 2.** `--changed` refuses every git spelling of HEAD (`HEAD`, `@`, `HEAD~0`, `HEAD^0`,
  `@~0`, `@{0}`) through `check_sizes_base.is_head_spelling` (via `harness.core.proc.run`); a named
  ref at HEAD stays a vacuous green. Red-first test added in `test_check_sizes_clean_tree.py`
  (1 failed / 3 passed → 4 passed).
- Size budgets recorded for `scripts/check_sizes.py` 439 → 435; census re-derived; walls re-read at
  `3914d7953` (parameter-proofs 17/17, scenarios 49, parity 76); land-suite green at this tip
  (1846 passed, 4 skipped, 0 failed); tip-audit `--require-tip` **66/66** at `6c296d595`.

## Open question

None. `verify-docs` stops at `harness.py scrub` on four pre-existing home-path findings in files
this lane did not touch (`arm-b1.md`, `scripts-roles.md`, `test-value-queue.md`,
`test_arm_trace.py`); the doc checks after scrub (`check_doc_citations`, `adr_index`, `harness_docs`,
`vocab`) were run individually and are green.
