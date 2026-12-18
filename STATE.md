# STATE — lane/workflow-eval-truth-1

## Done
- `scripts/workflow_eval_evidence.py`: `derive_rot(inputs, rules, root, ref)` now reports
  `landed_drift_rows` (a fix cell naming a landed lane by whole-token ancestor-subject match, or a
  commit sha that is an ancestor of the floor, while the cell says neither landed / in review /
  superseded); `derive_reviews`, `load_superseded`, `_replacement_merge` and `Unmeasured` moved here
  from workflow_eval.py at the 700-line ceiling.
- `scripts/workflow_eval.py`: `--check` refuses a snapshot whose tip is behind `origin/land/final5`
  (exit 1, `snapshot at <sha>, floor <sha> — run workflow_eval`), `--allow-behind` skips the refusal;
  loads `evidence/workflow/superseded_lanes.json` and drops a blocked lane only when git proves the
  replacement landed; `metrics.register.landed_drift`; prints landed-row drift on `--check`.
- `evidence/workflow/superseded_lanes.json`: 12 git-verified blocked->replacement pairs at 8b4a44baa.
- `scripts/workflow_eval_rules.json`: floor 8b4a44baa, 17 thresholds (new `register.landed_drift`),
  why numbers re-measured at the floor; `docs/harness/WORKFLOW-EVAL.md` documents all of it.
- Tests: 3 red-first tests (red commit ffc7b8181), 16 passed.

## Next command
`uv run python scripts/workflow_eval.py --write` from this worktree (writes the shared checkout's
records at floor 8b4a44baa), then regenerate `scripts/workflow_eval_floor_snapshot.json` from it and
run `make verify-changed BASE=8b4a44baa`.

## Last thing that worked
`uv run pytest scripts/tests/test_workflow_eval.py -q` -> 16 passed (before the extract refresh).
