# STATE — workflow-eval-followups-1 (WIP, red-first)

**Lane:** `lane/workflow-eval-followups-1` at /tmp/wt-wef1; floor `0a8577f81` (pass2 merged; origin/land/final5 was an ancestor).
**Done:** test-only commit: `test_workflow_eval.py` now owns (1) the linked-worktree-claiming-shared refusal
(fixture worktree + local lake; expects exit 2 + 'shared checkout resolved to this linked worktree' +
'tea-shared-checkout') and (2) `test_every_why_names_the_shipped_snapshot_floor` reads a tracked
`scripts/workflow_eval_floor_snapshot.json` plus a local honesty test against the shipped timestamped snapshot.
**Red:** `uv run pytest scripts/tests/test_workflow_eval.py -q -k 'linked_worktree_claiming or every_why or floor_snapshot'` → 2 failed (missing floor snapshot), 1 passed (linked-worktree refusal).
**Next command:** copy the shipped shared `latest.json` (as_of 2026-12-18T11:15:58Z) to `scripts/workflow_eval_floor_snapshot.json`, update `docs/harness/WORKFLOW-EVAL.md`, prove mutation reds (neuter refusal branch; perturb snapshot), record timing/provenance notes in worklog, run checks.
