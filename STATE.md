# STATE — lane ci-walls-baseline-1-pass2

**Status: complete on branch `lane/ci-walls-baseline-1-pass2` (no merge, no push).**
Floor: origin/land/final5 @ dc03238a2 (59 sabotage anchors); merges lane/ci-walls-baseline-1 @
29462af45, origin/land/final5 @ d07086b32, 18fa51fe7 and dc03238a2.
Worktree: /tmp/wt-cwb1p2 (uv sync --frozen; .venv present).
Brief: harness-local/agent-workflow/briefs/ci-walls-baseline-1-pass2.md.
Review: harness-local/agent-workflow/reviews/ci-walls-baseline-1.json.

## Blocker closed
- Merge conflicts were only in `scripts/tip_stamps.json` (plus derived `census.json` / projection
  quotes on the later floors); resolved by re-reading at the merged tree, not picking a side.
- Walls page denominator stayed **82 checks** on every merged floor (59 sabotage anchors:
  59+18+2+1+1+1); final5's a00754497 had already re-recorded `tip-audit checks` 70 -> 82, so the
  pin in `evidence/projection/census.py` is 82. Re-generated `evidence/projection/census.json`
  at the final floor (tip-audit 142 mentions / 92 records) and re-derived the projection doc
  quotes; §2 table row 82 checks, §7 row 70/70 -> 78/78 -> 82/82 at 59 anchors, §7 note 82
  checks / 59 anchors, test docstring 82 checks (59 anchors).
- Walls re-read at the final merged tree 115f25663: sabotage 59/59, parameter-proofs 17/17,
  scenarios 49 cases, parity 76 passed (all green); rederive clean reaches 0/4 walls (exit 0).

## Records published (followup 2)
- `evidence/worklogs/lanes/ci-walls-baseline-1.md` (root cause, reproduction, fix, red-first +
  mutation, trial-merge note, ## LOG, ## 10).
- This STATE.md for pass2.

## Followup 3 — recorded for the harness owner (not changed here)
- `scripts/static_delta.py` is exactly at its 341-line budget in `scripts/size_budgets.json`, so
  extending the unmeasured guard to current-side tool exit 2 (and adding the red test) needs a
  budget/refactor decision by the static_delta / verify-static owner; no ceiling raised, no code
  compressed. The gap remains: a bare worktree with no synced `.venv` gets current-side `uv`
  exit 2 and a PASS with zero findings.

## Checks at the final tree (1a97aee2e)
- `scripts/view.py walls` clean: `tip-audit: 81/82 check(s) pass · 1 red · 0 of 4 wall(s) STALE ·
  staleness checked · at 1a97aee2e · tree clean` (82 = pin 82 + 0 stale + 0 hand; 590 B with the
  suite-red line; 413 B when the suite receipt is fresh — the lane cannot run land-suite; the
  receipt belongs to the lander). Dirty-tree probe: 81/82 · 1 red · 0/4 stale · tree dirty
  (same identity 82 == 82 + 0 + 0).
- Owning tests green (run after the final merge, see report): test_view.py 44 passed / 1 skipped
  (clean-branch byte check skipped while the suite receipt is stale; the strengthened guard runs
  on any tree), test_projection_census.py, test_tip_audit.py, test_tip_stamps.py,
  test_tip_inputs.py, test_land_check.py.
- `check_doc_citations.py` exit 0; `rederive.py` exit 0 and 0/4 walls; `check_sizes.py` 0 over
  budget; `verify-static-changed BASE=dc03238a2`; `verify-changed BASE=dc03238a2`; seam;
  `tip-audit --require-tip` (receipt = lander's); `log-lint` own log green.

## Next command
- Lander: re-run `make land-suite` at the landed tree to refresh `evidence/suite_green.json`;
  then the walls clean page returns to 413 B with 0 red.

## Last thing that worked
- `rederive.py` clean at 1a97aee2e: 0 of 4 walls to re-read, exit 0.
