# STATE — lane/backend-reds-at-land77-1

## Done
- Floor 8b4a44baa. Fresh-clone baselines: fast 16 failed/5777 passed/226 skipped (1113.66 s,
  no npm ci — vitest e2e needs CI's npm ci); slow 19 failed/792 passed/45 skipped + 1 error
  (464.34 s). All 16 fast + 19 slow reds fixed at root (see work log §3); 35 reds vs 16
  handoff items because the prior lane branch d922ee52b was never landed at floor.
- Fixed fresh-clone AFTER (dailytea_br77_after, npm ci done): slow 811 passed/45 skipped
  (275.29 s, exit 0) at 1c394de55; fast 5793 passed/226 skipped/856 deselected/4 xfailed
  (655.86 s, exit 0) at 99d0b9916. Static delta PASS (new 0, pre-existing 9), sizes 23
  changed/0 over, comments 0, seam clean.
- Code commits: aca7c093f (first batch), 3fb30a169 (remaining + pins), 1c394de55 (plan wire
  version), 99d0b9916 (static). Worklog + STATE in this commit.

## Next command (for the lander)
- Run `make verify-changed BASE=8b4a44baa` after this commit (tip_stamps must be refreshed
  first: run `uv run python scripts/rederive.py` and commit scripts/tip_stamps.json/report),
  then `uv run python scripts/tip_audit.py --require-tip` (only lander receipt may be red).

## Last thing that worked
- Fresh-clone after suites green both; worklog log-lint 0 red (block + §10 rows + LOG rows);
  worklog under 8 KB (8127 B).
