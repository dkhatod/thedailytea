# STATE — lane land-train-tree-provision

Base = `origin/land/final5` @ `34d5c55b4`; worktree `/tmp/wt-lttp`; branch
`lane/land-train-tree-provision`; worklog `evidence/worklogs/lanes/land-train-tree-provision.md`.

**Done.** `scripts/worktree_provision.py` is the one owner for opening a temp worktree:
`git coworktree add` when `git-coworktree` is on PATH, else `git worktree add --detach` + copy of
the `.worktreeinclude` entries; a tree still missing an entry returns a non-zero `Ran`. Both
`land_train.py` (`open_tree` for its `land-train-*` holder) and `verify_commit.py`
(`prepare_tree`) call it. Red-first tests in `scripts/tests/test_land_train_tree.py` (5 pass);
existing `test_land_train.py` (18) + `test_land_train_refusals.py` (5) + `test_verify_commit.py`
(19) pass. `land_train.py` 681/685, `verify_commit.py` 564/565; new budgets recorded and
`test_check_sizes_write_tree.py` pins moved.

**Next command.** `make verify-changed BASE=34d5c55b4`, `check_sizes --changed 34d5c55b4`,
`static_delta --base 34d5c55b4`, seam gate, rederive at the final commit, `tip-audit
--require-tip`, `make log-lint`, then the end-to-end train proof (dry-run first).

**Open question.** Whether the 4 trainable lanes are still unlanded at the tip, and whether a
real train can run now (must not push; no merge/push in this lane — only the scratch
`--dry-run`/fixture proof).
