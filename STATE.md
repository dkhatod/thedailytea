# STATE — lane size-pins-rollback-1

**Status: followup 3 closed in code + test; lane checks running (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-spr1. Branch: lane/size-pins-rollback-1.
Brief: harness-local/agent-workflow/briefs/size-pins-rollback-1.md.
Review: harness-local/agent-workflow/reviews/land-train-derive-budgets.json (followup 3).

## Next command
`make verify-changed BASE=9c079cb3b` in /tmp/wt-spr1, then `make verify-static-delta BASE=9c079cb3b`,
the seam check, `rederive.py` at the final commit, `make tip-audit`, `make log-lint`.

## The change (what is already committed)
- `scripts/size_pins.py`: the post-write `except` now catches `SystemExit` too and reports
  `_why(exc)` (prose for `SystemExit("size: cannot read ...")`, `the verification exited 2` for a
  bare code), restoring both `scripts/size_budgets.json` and the pin test and returning 2.
- `scripts/tests/test_size_pins.py`: `test_a_systemexit_in_the_verifying_pass_restores_both_files_and_exits_2`
  — a shrink (lowers a row) plus a new >= 50 file (moves a pin), so both files are written before
  the verifying `tracked_files` is blinded (the measured file chmod 000, the real
  `check_sizes.lines` raises). Red at 9c079cb3b (`SystemExit` escaped the run), green after;
  mutation (drop `SystemExit` from the tuple) reds it again.
- `scripts/size_budgets.json`: the two raised rows this lane owns, recorded by hand
  (scripts/size_pins.py 253 -> 261, scripts/tests/test_size_pins.py 339 -> 378) — `size_pins`
  refuses a raise by design, a single-lander lane records it.

## Last thing that worked
`uv run python -m pytest scripts/tests/test_size_pins.py scripts/tests/test_check_sizes_write_tree.py -q`
-> 13 passed in 9.11 s; `uv run python scripts/size_pins.py --check` -> exit 0.

## Open question
None on the code. The brief's parenthetical (`lane/land-train-derive-budgets` @ 5b0d5f305 rebased
onto the floor) was not part of this lane's instruction — that lane is not an ancestor of the floor
and stays unlanded.
