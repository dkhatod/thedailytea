# STATE — lane escape-at-landing-pass3

Worktree `/tmp/wt-eal3`; branch `lane/escape-at-landing-pass3`, based on
`lane/escape-at-landing-pass2` = `d2f149c95` (not an ancestor of `origin/land/final5`, so based on
the lane branch as the brief says). Closes the 1 BLOCKER + followup 3 of
`harness-local/agent-workflow/reviews/escape-at-landing-pass2.json`. Worklog
`evidence/worklogs/lanes/escape-at-landing-pass3.md`.

## What is built

- **Blocker — budgets + pin re-recorded** (983c68e19). `scripts/check_sizes.py --write
  scripts/escape_rate.py` once and `--write scripts/land_check.py` once (never bare: the bare write
  drops the 247 sub-50 rows): `scripts/escape_rate.py` 148 -> 147, `scripts/land_check.py` 641 ->
  611, 1 669 rows kept. `PINNED_WRITTEN_50` re-pinned `72a89c18…` -> `67677a6fa71c61028c2bcc97c011a37467265097ac1495adb1f0909022d7d1e9`
  (file held at 55 lines; `PINNED_ROWS_50` unchanged — the two new >= 50 files carry no recorded
  budget, the same as the 347 other unrecorded >= 50 files in the tree).
- **Followup 3 — NULL counts.** `scripts/land_rows.py` `_count` reads `skipped`/`xfail` NULL as 0
  (uniform with the existing `xfail` rule); `passed`/`failed` stay raw and `run_suite`'s
  green-truth-run guard still refuses them. `scripts/land_check.py` `tests` is now the plain sum
  `passed + failed + skipped + xfail` (610 lines, re-recorded 611 -> 610): no silent `isinstance`
  drop. New test `test_a_null_count_in_the_truth_run_row_reads_as_zero_never_as_a_dropped_term`
  (red first: receipt wrote `skipped: null`, "green — 2 passed, None skipped").

## Next command

The checks block (`make verify-changed BASE=d2f149c95`, `check_sizes --changed`, static delta, seam
gate, `rederive.py`, `make tip-audit ARGS=--require-tip`), then the worklog and a re-derive at the
final commit.

## Last thing that worked

`uv run pytest scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_land_check.py
scripts/tests/test_escape_rate.py scripts/tests/test_escape_rate_json.py -q`: 30 passed (15.5 s).
