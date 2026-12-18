# STATE — lane/workflow-eval-truth-1

## Done
- `scripts/workflow_eval_evidence.py`: `derive_rot(inputs, rules, root, ref)` reports
  `landed_drift_rows` (a fix cell naming a landed lane by whole-token ancestor-subject match, or a
  commit sha ancestor of the floor, while the cell says neither landed / in review / superseded);
  `derive_reviews`, `load_superseded`, `_replacement_merge` and `Unmeasured` moved here from
  workflow_eval.py at the 700-line ceiling.
- `scripts/workflow_eval.py`: `--check` refuses a snapshot whose tip is behind
  `origin/land/final5` (exit 1, `snapshot at <sha>, floor <sha> — run workflow_eval`),
  `--allow-behind` skips the refusal; loads `evidence/workflow/superseded_lanes.json` and drops a
  blocked lane only when git proves the replacement landed; `metrics.register.landed_drift`; prints
  landed-row drift on `--check` stdout.
- `evidence/workflow/superseded_lanes.json`: 12 git-verified blocked->replacement pairs at
  8b4a44baa; the base-reds-fix family and backend-reds-at-land77-1 stay counted (unproven).
- `scripts/workflow_eval_rules.json`: floor 8b4a44baa, 17 thresholds (new
  `register.landed_drift`), 34 `floor_metrics` paths, whys re-measured at the floor;
  `scripts/workflow_eval_floor_snapshot.json` refreshed (as_of 2026-12-18T20:45:46Z);
  `docs/harness/WORKFLOW-EVAL.md` updated in the same commits.
- Fresh shared snapshot written at floor 8b4a44baa: awaiting_rereview 4 (12 superseded),
  register.landed_drift 1 (row 8), blocker rate 49/177, walls, reds live-open 23.
- Checks: owning tests 16 passed; verify-changed BASE=8b4a44baa green 27 passed (static 32.2 s +
  tests 159.3 s); static_delta PASS; seam exit 0; rederive green; tip-audit 91/92 (suite receipt is
  the lander's); log-lint 0 red; sizes 0 over; walls current.

## Next command
Land the lane (no merge/push was done here); run `make land-suite` at the landed tree to sign the
one red tip-audit row, then re-run `uv run python scripts/workflow_eval.py --write` if the landing
moves the floor again.

## Last thing that worked
`make verify-changed BASE=8b4a44baa` -> exit 0, 27 passed, 196.0 s. `workflow_eval --check` -> 0,
printing the row-8 landed-row drift and `snapshot matches this tree (as_of 2026-12-18, tip 8b4a44baa)`.
