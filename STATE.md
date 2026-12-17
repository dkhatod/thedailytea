# STATE — lane selection-shadow-dedupe

**Branch:** `lane/selection-shadow-dedupe` (worktree `/tmp/wt-ssd`), based on
`lane/selection-record-default` @ `f5d410729` (not in `origin/land/final5` —
`git merge-base --is-ancestor f5d410729 origin/land/final5` → NO). Worklog:
`evidence/worklogs/lanes/selection-shadow-dedupe.md`.

## What exists

- **One shadow row per run.** `_record_shadow(base, pr)` moved out of `_record_selection` (per
  stage) to `main()`, called once after the stages block; `_record_selection`/`_run_stage` lost the
  now-unused `base` parameter. The file-level cost row stays one per stage.
- **Followup 2:** `verify_selection._with_lake_write` skips the sleep after the final attempt
  (`0.15 x (1+…+7)` = 4.2 s, was 5.4 s); a non-lock lake error is attempted once (new test kills the
  "retry all exceptions" mutant).
- **Followup 3:** `verify_selection` module + `record_shadow` docstrings and
  `selector.compute_escapes` docstring now say the join is `created_at` only — `head_sha` is recorded,
  never compared. A test pins it (a later run on a different commit still escapes).
- **Followup 4:** `docs/testing-visibility.md` §2 + the `selection_runs` table row name the missing
  dirty column.
- **Tests:** `scripts/tests/test_verify_changed_selection.py` (455 lines, 11 tests) +
  `scripts/tests/test_selection_lake_write.py` (329 lines, 4 tests) — 15 passed.

## Next command

None for the lane. Owner handoff: `make walls-refresh` at the final clean commit (stales the
`sabotage`/`scenarios` walls, ~154 s), then the lander's `make land-suite` for the suite receipt.
`make verdict BASE=f5d410729` is UNKNOWN/escalated by design (both edited files are on the lake list).

## Last thing that worked

`make verify-changed BASE=f5d410729` → green · static 8.0 s + tests 72.8 s = 83.7 s · 16 of 823 test
file(s) · shadow row 292 nodeids; `check_sizes --changed --base f5d410729` 5 files 0 over budget;
`static_delta --base f5d410729` PASS; probe SHADOW ROWS 2 (base) → 1 (fixed), COST ROWS 2.
