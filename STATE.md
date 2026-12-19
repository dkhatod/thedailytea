# STATE — lane/comment-pins-rebaseline-1

## Done
- Rebaselined `scripts/comment_pins.json` to the counts measured at `746ebe584`
  (`uv run python scripts/check_comments.py --report --json`, 2.0 s): backend 9 124, scripts 4 347,
  harness 2 426, evidence 38, frontend 5 668, other 477 (was 10 200 / 3 988 / 2 388 / 14 / 6 234 / 470).
  Whole-tree gate now exit 0 (was red +428).
- `docs/decisions.md` "Confirmed — one-time rebaseline of the comment pins" (18 Dec 2026): before/after
  per area, why, the no-raise rule resumes.
- `scripts/check_comments.py` docstring states the new rows; `scripts/tests/test_check_comments.py` adds
  `test_whole_tree_write_refuses_a_raise_on_any_row` and `test_docstring_counts_match_the_shipped_pins`
  (27 passed in 0.46 s). `--write`'s refusal was NOT weakened — the rebaseline is a direct data edit.

## Next
- Wire the whole-tree gate into `scripts/land_check.py` (CI runs `make land-check` on every PR;
  `verify-static` is local-only, so nothing in CI ran the pin gate — the cause of the +428).
- Worklog `evidence/worklogs/lanes/comment-pins-rebaseline-1.md`, context-map LAST, rederive.

## Open question
- None blocking. The 18 Dec `OWNER_TESTS_CAP` decisions entry says "the other six stages"; an eighth
  stage makes it seven — noted in the new entry rather than rewriting a dated record.
