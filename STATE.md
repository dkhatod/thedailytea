# STATE — lane/workflow-eval-truth-1-pass2

## Done
- `evidence/workflow/superseded_lanes.json`: +2 git-proven rows at floor `8b4a44baa` —
  `base-reds-fix-pass2` -> `base-reds-fix-redo-1` (redo-1 brief + worklog §1 carry 3de1e22e5's
  three doc truth fixes from the pass2 stack; tip and review sha a17500e63b3 are ancestors of the
  floor) and `base-reds-fix-redo-1-pass2` -> `docs-art-direction-recuth-1` (recuth-1 brief and
  worklog §1 re-cut its one surviving truth edit; tip and review sha d029e2104fe are ancestors of
  the floor). `base-reds-fix` stays counted: its tracked diff is verified-date bumps plus
  census/wall churn, its tip is unmerged, and no artefact names a replacement for it.
- `scripts/workflow_eval.py`: `--check` refuses any snapshot whose `tip` differs from the floor
  as `STALE` (behind, ahead or on another branch); `--allow-behind` still runs the comparison.
- `scripts/workflow_eval_evidence.py`: status words and fix-state matching are whole-token
  (`landed-systemic-1` no longer reads as `landed` and cannot suppress a drift report).
- `scripts/tests/test_workflow_eval.py`: 3 new tests — differing non-ancestor tip refuses STALE;
  a land-77 `Merge commit '<sha>'`-subject landed row (found through the lane's ancestor commit
  subject) plus the `landed-systemic-1` token; the shipped ledger's rows are git-proven at its
  `measured_at` floor.
- Rules + floor snapshot regenerated after the manager's SELF-IMPROVE row-8 edit: shared snapshot
  as_of 2026-12-18T21:34:50Z, tip 8b4a44baa — awaiting_rereview 3, awaiting_superseded 14,
  awaiting_unverified_claims [], register.landed_drift 0, blocker rate 50/179 = 0.2793, rereview
  49/118 = 0.4153; rules why numbers re-measured; `scripts/workflow_eval_floor_snapshot.json`
  synced to that snapshot.
- Docs: `docs/harness/WORKFLOW-EVAL.md` freshness wording (tip differs, not just behind) and
  ledger count/names; pass-1 worklog line-count citation corrected (607 / 537 at its reviewed tip,
  542 after this pass's whole-token helper).

## Next command
Commit the worklog/STATE, run the brief's checks (owning tests, `workflow_eval --check`,
`verify-changed BASE=8b4a44baa`, sizes, static delta, seam, rederive, tip-audit, log-lint), then
`context_map.py --write` + `rederive.py` at the final commit. No merge/push.

## Last thing that worked
`uv run python scripts/workflow_eval.py --check` -> 0,
`snapshot matches this tree (as_of 2026-12-18, tip 8b4a44baa)`; owning tests 19 passed.
