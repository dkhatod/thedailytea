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

**Proved in a provisioned train tree.** 2-lane scratch train (`coverage-fixture-pollution`,
`scrub-home-paths`) against a scratch bare remote: exit 0 in 37 s, merged both, receipt committed
alone, pushed `412164c44` (ls-remote == HEAD); tree had `.env`, `frontend/node_modules`,
`harness-local/corpus|AGENTS.md|review`; `scripts/tests/test_check_search_truth.py` 7 passed in
0.40 s. The dead-code-prune-1 merge's per-branch `verify_changed` selected `make tests-fe`; the
frontend suite passed (11 Playwright smoke in 12.4 s, Vitest green) with no
`ERR_MODULE_NOT_FOUND`. Origin `land/final5` stayed at `34d5c55b4`; both scratch train worktrees
were removed.

**Next command.** Final checks at this commit (`make verify-changed BASE=34d5c55b4`, `check_sizes
--changed 34d5c55b4`, `static_delta --base 34d5c55b4`, seam gate, `rederive.py`, `tip-audit
--require-tip`, `make log-lint`) and land the branch (single landing: trains are not usable until
this lands).

**Open question (next lane).** The 4-lane scratch train still stops at `dead-code-prune-1` on 3
page-hash tests red (`backend/tests/test_page_hashes.py::test_the_three_cheap_days_still_hash_to_their_baseline`
and 2 `test_curated_page_compositions.py` days) after a ~10 min 221-file python selection —
unrelated to provisioning; `rederive` does not own page hashes.
