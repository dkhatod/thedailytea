# STATE — lane stale-wall-stamp-signal-1

**Status: in progress on branch `lane/stale-wall-stamp-signal-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-swss1.
Brief: harness-local/agent-workflow/briefs/stale-wall-stamp-signal-1.md.
Review read: harness-local/agent-workflow/reviews/ci-green-after-land74-1-pass2.json.

## What exists
- `scripts/tip_stamps.py`: `current` / `clause` (inputs digest at HEAD *and* the stamp's `sha`'s
  tree), `at_ref`, `_moved`, `_dirty`, `signal` + `--signal` mode. Reads HEAD's certificate,
  never the worktree copy; never writes.
- `scripts/tip_audit.py`: `inputs_digest(..., ref="HEAD")`, `walls()` grades through
  `tip_stamps.current`, `certs()` clause through `tip_stamps.clause`. (`_moved`/`_moved_clause`
  moved to tip_stamps - tip_audit was at its 613/613 budget.)
- `Makefile`: `verify-static-changed` runs `uv run python scripts/tip_stamps.py --signal` in both
  arms (0-changed and python-changed).
- `scripts/tests/test_wall_signal.py`: 10 tests (signal red/green/uncommitted/dirty/never-writes,
  sha unknown + other-tree, CLI dispatch, Makefile both-arms mutation guard).

## Next command
`cd /tmp/wt-swss1 && uv run pytest scripts/tests/test_tip_audit.py scripts/tests/test_tip_stamps.py
scripts/tests/test_wall_signal.py -q` then `make verify-changed BASE=9c079cb3b`.

## Open
- rederive at final commit (will move walls: Makefile touched -> all 4 walls stale until refresh).
- worklog + report at final commit.
