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
- **Followup 3 — NULL counts** (dc98fb737). `scripts/land_rows.py` `_count` reads `skipped`/`xfail`
  NULL as 0 (uniform with the existing `xfail` rule); `passed`/`failed` stay raw and `run_suite`'s
  green-truth-run guard still refuses them. `scripts/land_check.py` `tests` is now the plain sum
  `passed + failed + skipped + xfail` (611 -> 610 lines, budget re-recorded, doc §3 and census
  line count re-derived). New test
  `test_a_null_count_in_the_truth_run_row_reads_as_zero_never_as_a_dropped_term` (red first: the
  receipt wrote `skipped: null`, "green — 2 passed, None skipped").
- **Pins after the worklog**: census record count 34 -> 35 (the worklog names tip-audit),
  projection §6 tip-audit consumers 77 -> 78 / sum 290, sabotage re-read at 80ba8dc11.

## Final checks (at 945799376, tree clean)

- `uv run pytest scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_land_check.py
  scripts/tests/test_escape_rate.py scripts/tests/test_escape_rate_json.py -q`: 30 passed (15.5 s).
- `make verify-changed BASE=d2f149c95`: green, 11 of 827 test files, 167 passed / 1 skipped /
  0 failed, static 9.7 s + tests 186.2 s = 198.7 s.
- `check_sizes --changed d2f149c95`: 4 changed files, 0 over budget, 0 over ceiling; the same
  per-file `--write` a second time is byte-identical (idempotent).
- `check_sizes_delta --base d2f149c95`: 4 at or under budget, 0 over, 0 debt unchanged.
- seam gate `harness.py check --fail-on-seam --base d2f149c95`: no seam touches.
- `rederive.py`: census 96, EXPECTED 176, reachable {live 310, manual 9, one-shot 1, orphan 2},
  report green, 0 of 4 walls to re-read (sabotage 47/47 BITE, parameter-proofs 18/18).
- `make tip-audit ARGS=--require-tip`: 70/71 — the 1 red is the suite receipt (the lander's;
  never `make land-suite` in a lane), 0 walls stale.

## Next command

Nothing in this lane: the lander owes the fresh `make land-suite BASE=<tip>` receipt and the
rebase onto `origin/land/final5` (pass-2 followup 1, out of scope).
