# STATE — lane legacy-composer-s3

**Branch:** `lane/legacy-composer-s3` off `origin/land/final5` (`8abaa7ce6`) with stack merges
`lane/legacy-composer-s2-backend-pass2` (`0b9c59888`) and `lane/legacy-composer-s2-frontend`
(`d849dc357`). **Worktree:** `/tmp/wt-s3`. Worklog: `evidence/worklogs/lanes/legacy-composer-s3.md`.

## Next command

`uv run python scripts/rederive.py`, `make concepts ARGS=--write`, `make report ARGS=--write`,
`make walls-refresh` at the merge commit; then the S3 deletion work from
`records/studies/legacy-composer-cutover-2026-12-16.md` §4 S3.

## Last thing that worked

Both S2 stack branches merged `--no-ff`; derived-only conflicts resolved (projection design page
and its census test take the derived/no-numbers shape plus final5's `head_tree` isolation; census,
concepts, report, tip_stamps re-derived after the merge commit).
