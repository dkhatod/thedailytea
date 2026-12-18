# STATE — lane wall-signal-followups-1

**Status: code + docs + tests + worklog committed; re-derive and final gate in progress on branch
`lane/wall-signal-followups-1` (no merge, no push).**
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
- Checks so far: owning tests 101 passed; check_sizes 0 over; static_delta PASS; seam exit 0;
  tip-audit 82/83 (1 red = lander suite receipt); verify-changed at d81132368 had 3 census-stale
  reds after the explain_gate_lane edit + 1 timing flake (green on re-run).

## Next command
`uv run python scripts/rederive.py` on the clean tree at this commit; commit the re-derived
census/quotes (+ `scripts/tip_stamps.json` if the worklog moved the sabotage census input); then
re-run `make verify-changed BASE=9c079cb3b`, update this STATE + worklog with the final numbers.

## Open
- Re-run `make tip-audit ARGS=--require-tip` at the final commit: the 1 red is the lander's suite
  receipt (expected in a lane).
