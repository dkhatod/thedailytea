# STATE — lane tip-audit-pin-auto-1

**Status: implementing on branch `lane/tip-audit-pin-auto-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b (60 sabotage anchors, walls page 83/83).
Worktree: /tmp/wt-tapa1.
Brief: harness-local/agent-workflow/briefs/tip-audit-pin-auto-1.md.

## Done
- `scripts/tip_audit.py`: `run_checks()` is the one six-check list; `main`, `view._audit` and
  `checked_count()` use it, so a new check moves the page and its derived count together.
- `evidence/projection/census.py`: no hand `tip-audit checks` in `RECORDED_BASELINES`;
  `measure_pages()` derives it through `tip_audit.checked_count(ROOT)` into census.json;
  `projection_quotes.py` re-quotes the doc from census.json.
- `scripts/tests/test_view.py`: guard (`total == checks + stale + hand`) + clean byte compare
  unchanged; failure line now names `uv run python scripts/rederive.py`.
- Red-first `test_projection_census.py::test_a_new_catalogue_row_moves_the_derived_tip_audit_pin`
  failed `83 -> 83` on the floor, green after (84 + doc 84 checks). Unit test in
  `test_tip_audit.py` proves `checked_count` sums all six and moves with a catalogue row.
- Mutation `31cd0fa30` (return 83 hardcoded) red the fake-row test `83 -> 83`; reset.
- Worklog published: `evidence/worklogs/lanes/tip-audit-pin-auto-1.md`.

## Next commands
1. `uv run python scripts/rederive.py` on clean tree -> commit derived census/doc deltas.
2. Run it clean again -> sabotage wall stamp refresh (~200 s); commit stamps/report.
3. Owning tests (test_view, test_tip_audit, test_projection_census, test_projection_quotes,
   test_rederive_docs), sizes, static, seam, `tip-audit --require-tip`, log-lint; rederive final.
