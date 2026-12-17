# STATE — lane escape-at-landing-pass3

Worktree `/tmp/wt-eal3`; branch `lane/escape-at-landing-pass3`, based on
`lane/escape-at-landing-pass2` = `d2f149c95` (not an ancestor of `origin/land/final5`, so based on
the lane branch as the brief says). Closes the 1 BLOCKER + followup 3 of
`harness-local/agent-workflow/reviews/escape-at-landing-pass2.json`. Worklog
`evidence/worklogs/lanes/escape-at-landing-pass3.md`.

## What is built (wip)

- **Blocker — budgets + pin re-recorded.** `scripts/check_sizes.py --write scripts/escape_rate.py`
  once and `--write scripts/land_check.py` once (never bare: the bare write drops the 247 sub-50
  rows): `scripts/escape_rate.py` 148 -> 147, `scripts/land_check.py` 641 -> 611, 1 669 rows kept.
  `PINNED_WRITTEN_50` re-pinned `72a89c18…` -> `67677a6fa71c61028c2bcc97c011a37467265097ac1495adb1f0909022d7d1e9`
  (file held at 55 lines; `PINNED_ROWS_50` unchanged — the two new >= 50 files carry no recorded
  budget, the same as the 347 other unrecorded >= 50 files in the tree).

## Next command

Followup 3: red test in `scripts/tests/test_land_check.py` (a lake `runs` row with a NULL `skipped`
through the real `land_rows.run_row`), then coerce in `scripts/land_rows.py` (`land_check.py` is at
611/611, no line headroom). Then the checks, the worklog and the re-derive at the final commit.

## Last thing that worked

- `uv run pytest scripts/tests/test_check_sizes_write_tree.py -q`: 1 passed (was RED at base with
  `{'scripts/escape_rate.py': (148, 147), 'scripts/land_check.py': (641, 611)}`).
- `uv run python scripts/check_sizes.py --write scripts/escape_rate.py scripts/land_check.py` a
  second time: byte-identical `size_budgets.json` (idempotent).
- `uv run python scripts/check_sizes.py --changed`: 0 over budget, 0 over ceiling.
