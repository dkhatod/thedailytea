# STATE — lane ci-walls-baseline-1-pass2

**Status: in progress on branch `lane/ci-walls-baseline-1-pass2` (no merge, no push).**
Floor: origin/land/final5 @ d07086b32 (59 sabotage anchors); merges lane/ci-walls-baseline-1 @ 29462af45.
Worktree: /tmp/wt-cwb1p2 (uv sync --frozen; .venv present).
Brief: harness-local/agent-workflow/briefs/ci-walls-baseline-1-pass2.md.
Review: harness-local/agent-workflow/reviews/ci-walls-baseline-1.json.

## Blocker closed
- Merge conflict only in `scripts/tip_stamps.json`; resolved by re-reading at the merged tree.
- Merged clean walls page: 82/82 checks, 413 B (59 sabotage anchors). Pin 78 reddened the
  strengthened guard (`assert 82 == 78`). Re-recorded `tip-audit checks` 78 -> 82 in
  `evidence/projection/census.py`, regenerated `evidence/projection/census.json`, updated
  `docs/projection-layer-design.md` §2 table row (82 checks), §7 row (70/70 -> 78/78 -> 82/82 at
  59 anchors), §7 note (82 checks; 47 -> 55 -> 59 anchors) and the `test_view.py` docstring.
- Wall re-read: rederive clean refreshed all four wall stamps at the merged tree (sabotage 59/59,
  parameter-proofs, scenarios, parity); rederive reports 0/4 stale.

## Records published (followup 2)
- `evidence/worklogs/lanes/ci-walls-baseline-1.md` (root cause, reproduction, fix, red-first +
  mutation, trial-merge note, ## LOG, ## 10).
- This STATE.md for pass2.

## Next command
- Verify the proof set at the final commit: view walls denominator == census pin == test identity
  (clean and dirty), test_view, test_projection_census, test_tip_audit, test_tip_stamps,
  test_tip_inputs, test_land_check, check_doc_citations, rederive (0/4 walls), verify-static-changed,
  verify-changed BASE=d07086b32, sizes, static delta, seam, tip-audit --require-tip, log-lint.

## Followup 3 — recorded for the harness owner (not changed here)
- `scripts/static_delta.py` is exactly at its 341-line budget in `scripts/size_budgets.json`, so
  extending the unmeasured guard to current-side tool exit 2 (and adding the red test) needs a
  budget/refactor decision by the static_delta / verify-static owner; no ceiling raised, no code
  compressed. The current gap remains: a bare worktree with no synced `.venv` gets current-side
  `uv` exit 2 and a PASS with zero findings.

## Last thing that worked
- `rederive.py` clean after the pin re-record and report commit (bg task j1-rnmd2d774).
