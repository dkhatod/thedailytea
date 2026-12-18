# STATE — lane walls-refresh-orphan-safe-1

**Status: complete on branch `lane/walls-refresh-orphan-safe-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb. Worktree: /tmp/wt-wros1.
Brief: harness-local/agent-workflow/briefs/walls-refresh-orphan-safe-1.md.

## The three mechanisms (red-first + mutation proofs)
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
spawns a new session, strips make's `ARGS`/`MAKEFLAGS` from the child env, prints pid + log path
under the git dir (`walls-refresh-*.log`), and returns; `docs/harness/HOWTO-tooling.md` and
`scripts/tip_stamps.py` docstrings updated.

## Checks at the final tree
- Owning+safety+parity: 117 passed (test_tip_stamps, test_wall_refresh_safety, test_tip_audit,
  test_sabotage, test_static_argv_parity, test_primitive_duplication). `test_wall_signal.py` is
  absent at floor 08386e4eb (belongs to unlanded lane/wall-signal-followups-1).
- `make verify-changed BASE=08386e4eb`: green, 264 passed, 1 skipped, 305.8 s.
- `make verify-static-delta BASE=08386e4eb`: PASS, 0 introduced. `check_sizes --changed 08386e4eb`:
  7 changed, 0 over budget; `scripts/sabotage.py` 681/704, `tip_stamps.py` <700, new
  `wall_process.py` 200.
- Seam check: exit 0 (no seam touches). `rederive.py` at FINAL: every pin matches, 0 of 4 walls stale.
- Walls refreshed detached at a7b50dd38: sabotage 64/64 320.1 s, parameter-proofs 17/17 71.2 s,
  scenarios 49 5.4 s, parity 76 10.2 s. `tip-audit --require-tip`: all four walls ok, 0 stale;
  only RED is the lander's stale `evidence/suite_green.json` receipt (279863bc7d35).
- `log-lint`: own worklog green; full run's only red is pre-existing
  `verify-changed-plugin-edges-1.md` (no §10).

## Next command
- Lander: merge after review; the next lane should know `scripts/wall_process.py` owns the process
  group/SIGTERM restore, and that `make walls-refresh ARGS=--detach` logs under the git dir.

## Last thing that worked
- `make verify-changed BASE=08386e4eb` green; `rederive.py` clean at the final code+stamp tree.
