# STATE — lane wall-signal-followups-1

**Status: complete on branch `lane/wall-signal-followups-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b (merged lane/stale-wall-stamp-signal-1 @ 41397087c first).
Worktree: /tmp/wt-wsf1. Tip: 630e4a727 (code+docs+derived+refreshed stamp); this worklog/STATE
update is the docs commit after it.
Brief: harness-local/agent-workflow/briefs/wall-signal-followups-1.md.
Review read: harness-local/agent-workflow/reviews/stale-wall-stamp-signal-1.json.
Work log: evidence/worklogs/lanes/wall-signal-followups-1.md.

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
- Derived: census + projection quotes committed at b7b7edd32 (census moved by the
  explain_gate_lane step count, tip_stamps/land_check line counts, land_check ir and this
  worklog); sabotage wall re-read green 60/60 in 180.3 s, stamp at b7b7edd32 committed 630e4a727.

## Checks at 630e4a727
- `make verify-changed BASE=9c079cb3b`: **GREEN** — 41 of 894 test files, 593 passed, 1 skipped,
  0 failed, 230 s tests / 245.9 s total; first line `wall-signal: 4 wall(s) current`.
- Owning tests: 4 files 101 passed in 52.96 s; `test_wall_signal.py` + `test_land_check.py`
  36 passed in 9.94 s.
- `check_sizes --changed 9c079cb3b`: 8 changed files, 0 over budget, 0 over ceiling.
- `static_delta --base 9c079cb3b`: PASS, 0 introduced. Seam: exit 0, no seam touches.
- `rederive.py` twice (2195b1332 dirty-derived, b7b7edd32 clean report+walls): all pins match tree.
- `make tip-audit ARGS=--require-tip`: 82/83 pass, 1 red = lander suite receipt (expected in lane),
  0 of 4 walls STALE.
- `make log-lint`: own `wall-signal-followups-1.md` green; 31 pre-existing red logs are other lanes'.

## Next command
Nothing owed on code. Lander: merge, run `uv run python scripts/rederive.py` at the merged tip
and commit any re-derived pin / `scripts/tip_stamps.json`, then `make land-check BASE=<floor>`
(the signal stage runs first; HEAD-committed-tree based, exit 2 = shallow NOT MEASURED,
exit 1 = stale stamp).
