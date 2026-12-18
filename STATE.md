# STATE — lane walls-refresh-orphan-safe-1

**Status: implementation committed at a071a4cf5; worklog/STATE/derived pins pending; no merge, no push.**
Floor: origin/land/final5 @ 08386e4eb. Worktree: /tmp/wt-wros1.
Brief: harness-local/agent-workflow/briefs/walls-refresh-orphan-safe-1.md.

## The three mechanisms (all tested red-first + mutation)
- **No orphans:** `scripts/wall_process.py` owns process groups. `tip_stamps.refresh` runs each wall
  in its own session via `WallRunner(root, RUN_CAP, TERM_GRACE)`, stops the group with SIGTERM, a
  short grace (3 s), then SIGKILL on signal/timeout/KeyboardInterrupt/exception; `sabotage` traps
  SIGTERM/SIGHUP to unwind its existing `finally` restore, and `run_gate` kills its gate session on
  any exception. A signalled refresh returns 128+signum and releases its lock.
- **One refresh at a time:** `$(git rev-parse --git-dir)/walls-refresh.lock` holds
  `{pid, start, lane}`; a live pid refuses (exit 2, message names pid/lane/start and "wait for it
  or kill it first"), a dead pid is cleared as stale, and the owner file is released on exit.
- **Never sign a moved tree:** `_refresh_locked` snapshots full HEAD + porcelain status before the
  walls run and refuses (exit 2, old stamp byte for byte) when they differ after; a wall's own
  mutate/restore run is signed green (neighbour test).

## Ergonomics
`make walls-refresh ARGS=--detach` (or `uv run python scripts/tip_stamps.py --refresh --detach`)
spawns a new session, prints pid + log path under the git dir (`walls-refresh-*.log`), and returns;
`docs/harness/HOWTO-tooling.md` and `scripts/tip_stamps.py` docstrings updated.

## Next command
- Run `uv run python scripts/rederive.py` on the committed tree, commit pins, then detached
  `make walls-refresh ARGS=--detach` (all four walls stale from Makefile/sabotage edits), commit
  `scripts/tip_stamps.json`, re-run rederive at FINAL and `make tip-audit ARGS=--require-tip`.

## Last thing that worked
- `uv run pytest scripts/tests/test_wall_refresh_safety.py -q` 11 passed; mutation proofs 1a/1b/1c/
  2a/2b/3 all reddened the named tests.
