# STATE — lane refresh-10x-1 (grabbing of sources 15.87 s -> <= 1.6 s)

Branch `lane/refresh-10x-1` from `origin/land/final5` = `90565a148`. Worktree `/tmp/wt-rf1`.

## Next command

Write the grab probe (`scripts/probes/refresh_ab.py` or keep in records/studies/data) and run the base
measurement on a scratch DB seeded from dev pool profile `8eb9da88` (16 sources).

## Open question

- What is the per-source breakdown of the 15.87 s refresh wall (network floor vs local vs tail)?
- Is the pool connection pool (default 5+10 overflow) starving 16 concurrent source sessions?

## Last thing that worked

Read brief, HEAD.md, tenx-programme and build-time-measure studies, refresh/ingest/store/picture_sizes/worker.
