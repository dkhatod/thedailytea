# STATE — lane wall-signal-followups-1

**Status: code + docs + tests implemented; checks in progress on branch `lane/wall-signal-followups-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b (merged lane/stale-wall-stamp-signal-1 @ 41397087c first).
Worktree: /tmp/wt-wsf1.
Brief: harness-local/agent-workflow/briefs/wall-signal-followups-1.md.
Review read: harness-local/agent-workflow/reviews/stale-wall-stamp-signal-1.json.

## What shipped
- `tip_stamps.py --signal` (followup 1): probes `git rev-parse --is-shallow-repository`; a stamp
  whose recorded inputs match HEAD's tree but whose recorded sha is absent from the shallow history
  is `wall-signal: NOT MEASURED` (exit 2) naming the wall, sha and the deepen remedy
  (`git fetch --unshallow`, CI `fetch-depth: 0`) instead of `RED … needs a fresh certificate`.
  Inputs that moved still red exit 1 at any depth. Tests: shallow clone red-first, deepen clears.
- `land_check.py` (followup 2): new first stage `wall-signal` runs
  `scripts/tip_stamps.py --signal` (calls `verify_changed.py` directly, so the Makefile recipe
  line did not run in the floor); one-line-per-stage shape and 900 s cap untouched; stage count
  6 -> 7 updated in land_check docstring/tests/docs/explain_gate_lane. Signal is HEAD-tree based.
- `test_wall_signal.py` (followup 3): real four-wall table + real stamps current at HEAD (green),
  and a real wall moved to a real older tree on a scratch stamps path (red naming real wall +
  moved input), proven by mutating the real `WALLS` table (2 real tests fail, 13 others pass).

## Next command
Run owning checks, verify-changed BASE=9c079cb3b, check_sizes --changed, static_delta, seam,
rederive at final commit, tip-audit --require-tip, log-lint, then commit worklog + final STATE.

## Open
- Re-derive at the final commit; if census/worklog moves a wall input, refresh + commit
  scripts/tip_stamps.json once at the end.
