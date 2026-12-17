# Lane repo-hygiene — state

Worktree `/tmp/wt-repo-hygiene` (brief's `/tmp/wt-rh` was occupied by lane/reachable); branch
`lane/repo-hygiene`; base `origin/land/final5` = `c7178e1f5`.

Built `scripts/worktree_prune.py` (view + `--dry-run` / `--apply` pruner, pure `plan()`), tests in
`scripts/tests/test_worktree_prune.py`, `make worktrees`, census row + `census_classes.py` split,
provenance row, selftest registration, docs (`HOWTO-change.md`, `MAP.md`, `MANAGER.md`,
`docs/projection-layer-design.md`), and ran the one-off pruner: 647 -> 441 worktrees, 208 removed,
0 failed; walls re-read green; report page re-derived at the final commit.

Next command: `make verify-changed BASE=c7178e1f5`, `make check-sizes-changed BASE=c7178e1f5`,
`make verify-static-delta BASE=c7178e1f5`, `make tip-audit ARGS=--require-tip` (65/66: suite green
is the lander's land-suite receipt, 0 of 4 walls stale).

Open question: none on the code; the one-off's kept 441 are detached 197, unmerged 193, queued 26,
recent/dirty 20, protected 5. The lander removes its own worktree+branch after merge.

Last thing that worked: `uv run python scripts/rederive.py` at the clean tip.
