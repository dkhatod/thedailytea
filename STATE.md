# STATE — lane/workflow-eval-truth-1-pass2

## Done
- `evidence/workflow/superseded_lanes.json`: +2 git-proven rows at floor `8b4a44baa` —
  `base-reds-fix-pass2` -> `base-reds-fix-redo-1` (redo-1 brief + worklog §1 carry 3de1e22e5's
  three doc truth fixes from the pass2 stack; branch tip and review sha a17500e63b3 are ancestors of
  the floor) and `base-reds-fix-redo-1-pass2` -> `docs-art-direction-recuth-1` (recuth-1 brief and
  worklog §1 re-cut its one surviving truth edit; branch tip and review sha d029e2104fe are ancestors
  of the floor). `base-reds-fix` stays counted: its tracked diff is verified-date bumps plus
  census/wall churn, its tip is unmerged, and no artefact names a replacement for it.
- `scripts/workflow_eval.py`: `--check` refuses any snapshot whose `tip` differs from the floor
  as `STALE` (behind, ahead or on another branch); `--allow-behind` still runs the comparison.
- `scripts/workflow_eval_evidence.py`: status words and fix-state matching are whole-token
  (`landed-systemic-1` no longer reads as `landed` and cannot suppress a drift report).
- `scripts/tests/test_workflow_eval.py`: 3 new tests — differing non-ancestor tip refuses STALE;
  a land-77 `Merge commit '<sha>'`-subject landed row (found through the lane's ancestor commit
  subject) plus the `landed-systemic-1` token; the shipped ledger's rows are git-proven at its
  `measured_at` floor.
- Shared snapshot + rules + floor snapshot regenerated at the manager's row-8 SELF-IMPROVE edit:
  as_of 2026-12-18T21:59:50Z, tip 8b4a44baa — awaiting_rereview 4, awaiting_superseded 14,
  awaiting_unverified_claims [], register.landed_drift 0, blocker rate 51/181 = 0.2818, rereview
  49/120 = 0.4083, wall_cost 376.5 s (after this lane's wall re-reads), 652 unverified docs (the new
  worklog page); `scripts/workflow_eval_floor_snapshot.json` synced to that snapshot; rules why
  numbers re-measured. The shared store moved while this lane ran (179 -> 181 reviews), so the
  review-time counts were 3/14/0 and the shipped snapshot is 4/14/0.
- Docs: `docs/harness/WORKFLOW-EVAL.md` freshness wording (tip differs, not just behind) and
  ledger count/names; pass-1 worklog line-count citation corrected (607 / 537 at its reviewed tip,
  542 after this pass's whole-token helper).
- Worklog: `evidence/worklogs/lanes/workflow-eval-truth-1-pass2.md`.

## Checks at the final tree
- Owning tests: `uv run pytest scripts/tests/test_workflow_eval.py -q` — 19 passed.
- `uv run python scripts/workflow_eval.py --check` — exit 0, `snapshot matches this tree (as_of
  2026-12-18, tip 8b4a44baa)`.
- `make verify-changed BASE=8b4a44baa` — green: 30 passed, 0 failed, 0 skipped (4 test files
  selected: test_workflow_eval.py + three declared by the change).
- `uv run python scripts/static_delta.py --base 8b4a44baa` — PASS (0 introduced).
- `uv run python scripts/check_sizes.py --changed --base 8b4a44baa` — 4 changed, 0 over budget,
  0 over ceiling.
- `uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa` — exit 0, no seam.
- `scripts/rederive.py` — walls refreshed at c7335a1db (parameter-proofs 63.9 s, scenarios 7.3 s)
  and every pin matches the tree.
- `scripts/tip_audit.py --require-tip` — 91/92, 0 of 4 walls STALE; the one red is the suite
  receipt (lander's `make land-suite`).
- `make log-lint` — 0 red (221 tracked logs).
- `scripts/context_map.py --write` — run last after all docs/worklog/STATE edits.

## Next command
Land the lane (no merge/push was done here). The lander runs `make land-suite` at the landed tree
for the suite receipt and re-runs `workflow_eval --write` if the floor moves.

## Last thing that worked
`make verify-changed BASE=8b4a44baa` -> exit 0, 30 passed, 133.6 s; `workflow_eval --check` -> 0.
