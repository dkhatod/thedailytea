# STATE — lane tip-audit-pin-auto-1

**Status: in progress on branch `lane/tip-audit-pin-auto-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b (sabotage catalogue 60 anchors, walls page 83/83).
Worktree: /tmp/wt-tapa1.
Brief: harness-local/agent-workflow/briefs/tip-audit-pin-auto-1.md.

## Done
- `scripts/tip_audit.py`: `run_checks()` is the one six-check list the page, `view._audit` and
  the census writer use; `checked_count()` returns the clean-tree denominator (`len(findings)`).
- `evidence/projection/census.py`: `RECORDED_BASELINES` no longer carries a hand-recorded
  `tip-audit checks`; `measure_pages()` derives it through `tip_audit.checked_count(ROOT)` and
  writes it into `census.json.byte_baselines`; `projection_quotes.py` re-quotes the doc from it.
- `scripts/tests/test_view.py`: guard (`total == checks + stale + hand`) and byte comparison
  unchanged; its failure line now names `scripts/rederive.py` instead of hand re-recording.
- Red-first test: `test_projection_census.py::test_a_new_catalogue_row_moves_the_derived_tip_audit_pin`
  failed on the floor with `83 -> 83`; green after the writer derives (to re-run at this commit).
- Unit test: `test_tip_audit.py::test_the_derived_check_count_sums_the_checks_and_moves_with_a_catalogue_row`.

## Next
- Run owning tests at this commit, mutation disable-derive red, re-derive at final commit, static,
  sizes, seam, `tip-audit --require-tip`, log-lint; write the lane worklog + final STATE.
