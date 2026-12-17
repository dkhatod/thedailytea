# STATE — lane selection-shadow-dedupe

**Branch:** `lane/selection-shadow-dedupe` (worktree `/tmp/wt-ssd`), based on
`lane/selection-record-default` @ `f5d410729` (not in `origin/land/final5` — checked with
`git merge-base --is-ancestor f5d410729 origin/land/final5` → NO). Worklog:
`evidence/worklogs/lanes/selection-shadow-dedupe.md`.

## What exists

- **Red tests written** (`scripts/tests/test_verify_changed_selection.py`):
  - `test_a_both_stage_run_records_exactly_one_shadow_row` — RED today: 2 shadow rows for one
    both-stage run.
  - `test_lock_retries_stop_sleeping_after_the_final_attempt` — RED today: 8 sleeps (5.4 s).
  - `test_a_non_lock_lake_error_attempts_once_and_never_retries` — guard against the surviving
    "retry all exceptions" mutation (passes today, fails under that mutation).
  - `test_escape_scoring_joins_a_later_run_on_created_at_not_head_sha` — pins the followup-3
    truth (the join is `created_at` only; `head_sha` is recorded, not compared).
- **Fix not applied yet** (next command below).

## Next command

`uv run pytest scripts/tests/test_verify_changed_selection.py -q` after moving
`_record_shadow(base, pr)` from `_record_selection` (per stage) to `main()` (once, after the
stages), skipping the final sleep in `verify_selection._with_lake_write`, and rewording the
`created_at`/`head_sha` docstrings.

## Last thing that worked

Red proof on `f5d410729`: `uv run pytest scripts/tests/test_verify_changed_selection.py -q -k
"both_stage or non_lock or final_attempt or created_at_not_head_sha"` → 2 failed, 2 passed.
