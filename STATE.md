# Lane repo-hygiene — state

Worktree `/tmp/wt-repo-hygiene` (brief's `/tmp/wt-rh` was occupied by lane/reachable); branch
`lane/repo-hygiene`; base `origin/land/final5` = `c7178e1f5`.

Built `scripts/worktree_prune.py` (view + `--dry-run` / `--apply` pruner, pure `plan()`), tests in
`scripts/tests/test_worktree_prune.py`, `make worktrees`, census row + `census_classes.py` split,
provenance row, selftest registration, docs (`HOWTO-change.md`, `MAP.md`, `MANAGER.md`,
`docs/projection-layer-design.md`), and ran the one-off pruner: 647 -> 441 worktrees, 208 removed,
0 failed; walls re-read green; report page re-derived at the final commit.

Final checks: owning tests 100 passed / 1 skipped; `verify-changed --plan` falls back to the whole
suite because `evidence/projection/census.py` has no static importer (HEAD.md forbids verify-fast in
a lane, so owning tests ran directly); `check-sizes --changed` 0 over budget / 1 named-debt ceiling;
`static_delta` PASS; `tip-audit --require-tip` 65/66 (only suite green stale = lander receipt),
0 of 4 walls stale; `rederive` unchanged at the final commit. No merge, no push.

Open question: none on the code; the one-off's kept 441 are detached 197, unmerged 193, queued 26,
recent/dirty 20, protected 5. The lander removes its own worktree+branch after merge.

Last thing that worked: `uv run python scripts/rederive.py` at the clean tip.
