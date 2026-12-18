# STATE — lane tip-audit-pin-auto-1

**Status: complete on branch `lane/tip-audit-pin-auto-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b (60 sabotage anchors, walls page 83/83).
Worktree: /tmp/wt-tapa1. Brief: harness-local/agent-workflow/briefs/tip-audit-pin-auto-1.md.

## Mechanism landed
- `scripts/tip_audit.py`: `run_checks(root)` is the one six-check list `main`, `view._audit`
  and `checked_count(root)` use; `checked_count` is the page's clean-tree denominator
  (`len(findings)`), so a new sabotage catalogue or parameter-proofs row moves it.
- `evidence/projection/census.py`: `RECORDED_BASELINES` no longer hand-records
  `tip-audit checks`; `measure_pages()` adds `bytes_out["tip-audit checks"] =
  tip_audit.checked_count(ROOT)`, which flows into `census.json.byte_baselines`.
  `projection_quotes.py` re-quotes doc §2/§7 from census.json; `rederive.py` updates both.
- `scripts/tests/test_view.py`: strengthened guard (`total == checks + stale + hand`) and
  clean-page byte assertions unchanged; failure line names `uv run python scripts/rederive.py`.
- Budgets recorded in `scripts/size_budgets.json`: census.py 778 -> 784 (named debt at recorded
  budget, ceiling unchanged), tip_audit.py 613 -> 634 (under 700). New writer test moved to
  `test_rederive_docs.py` so `test_projection_census.py` stays at its 700-line budget; the
  `test_tip_audit.py` unit test keeps the file at 699/700.

## Tests and proofs
- Red-first: `test_rederive_docs.py::test_a_new_catalogue_row_moves_the_derived_tip_audit_pin`
  failed `83 -> 83` on the floor; green after (84, doc re-quoted to 84 checks).
- Unit: `test_tip_audit.py::test_the_derived_check_count_sums_the_checks_and_moves_with_a_catalogue_row`.
- Mutation `31cd0fa30` (`return 83` disabling the derive) red the fake-row test `83 -> 83`;
  reset to derived commit, green.
- Worklog: `evidence/worklogs/lanes/tip-audit-pin-auto-1.md` (LOG, checks, §10).

## Checks at df6dc5cc1
- Owning tests (test_view, test_tip_audit, test_projection_census, test_projection_quotes,
  test_rederive_docs): 112 passed, 1 skipped (clean-byte branch skipped: suite receipt stale
  because a lane cannot run land-suite; guard passed 83 = pin 83 + 0 stale + 0 hand).
- `rederive.py` clean: exit 0, 0 of 4 walls; `check_sizes.py --changed 9c079cb3b`: exit 0,
  0 over budget; `static_delta.py --base 9c079cb3b`: PASS; seam check exit 0; doc citations
  exit 0; `tip-audit --require-tip`: exit 1, 82/83, 1 red suite receipt (lander); log-lint own
  green (31 pre-existing reds unchanged).

## Next command
- None in the lane; lander runs `make land-suite` / merge and re-runs `rederive.py` clean.
