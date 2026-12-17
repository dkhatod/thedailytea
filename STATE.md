# Lane repo-hygiene — state

Worktree `/tmp/wt-repo-hygiene` (brief's `/tmp/wt-rh` was occupied by lane/reachable); branch
`lane/repo-hygiene`; base `origin/land/final5` = `c7178e1f5`.

Built `scripts/worktree_prune.py` (view + `--dry-run` / `--apply` pruner, pure `plan()`), tests in
`scripts/tests/test_worktree_prune.py`, `make worktrees`, census row, selftest registration,
docs (`HOWTO-change.md`, `MAP.md`, `MANAGER.md`).

Next command: wait for the background `--apply` one-off to finish, record before/after counts, then
run `make verify-changed BASE=c7178e1f5`, `make tip-audit ARGS=--require-tip` and re-derive at the
final commit.

Open question: one-off count — merged+clean candidates minus recent/protected; verify the plan
names every live lane (`/tmp/wt-plb` recent, `lane/reachable`, queued verdicts).

Last thing that worked: `uv run pytest scripts/tests/test_projection_census.py -q` → 10 passed
(census 96 universe / 88 orphans / 24 views / 14 groups; projection doc and view budget re-derived).
