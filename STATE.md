# STATE — lane escape-at-landing-pass2

Worktree `/tmp/wt-eal2`; branch `lane/escape-at-landing-pass2`, based on
`lane/escape-at-landing` = `78da8f061`. Closes followups 1–4 of
`harness-local/agent-workflow/reviews/escape-at-landing.json`. Worklog
`evidence/worklogs/lanes/escape-at-landing-pass2.md`.

## What is built (in this lane, wip)

- Followup 1: `test_run_suite_with_base_records_the_selection_and_escape_report_scores_it`
  calls `run_suite(root, base=base)` through the real observer (temp repo + temp lake),
  asserts the `selection_runs` row at head sha + the `land-suite: selection ·` line, and
  scores both a green truth run (judged, 0 pairs) and a red one whose failing test was not
  selected (`1/1`, escaped).
- Followup 2: `scripts/escape_rate.py` missing-lake refusal prints prose only when
  `not as_json`; `--json` emits one JSON object. Tests assert `json.loads` on no-lake,
  no-truth-run and missing `--from` paths.
- Followup 3: `run_row` reads `runs.xfail`; receipt `evidence/suite_green.json` gains
  `xfail` (excluded from `skipped`) and `tests` (sum of passed+failed+skipped+xfail from
  the run row). Real-observer test runs 2 passed / 1 skipped / 1 xfail and asserts
  `(passed, failed, skipped, xfail, tests) == (2, 0, 1, 1, 4)`.
- Followup 4: `run_row` joins `git_snapshots` (`sha`, `dirty`); `run_suite` refuses exit 2
  and writes no receipt when the snapshot sha is not this tree's head or `dirty` is not
  false. Bad-row loop covers other-sha and dirty rows.
- Size split (check_sizes budget): `scripts/land_rows.py` owns the truth-run reads
  (`run_row`, `published_run_id`), re-exported from `land_check.py`; the `--json` path tests
  moved to `scripts/tests/test_escape_rate_json.py`. `check_sizes --changed 78da8f061`:
  0 over budget (land_check 611/641, escape_rate 147/148, test_land_check 665/700).

## Next command

`rederive.py` again on the clean tree (report page + wall stamps), then seam gate,
`make verify-changed BASE=78da8f061`, `make tip-audit ARGS=--require-tip` (the 1 suite-receipt
red is the lander's), worklog.

## Final checks (see worklog for the command block)

- `uv run pytest scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py
  scripts/tests/test_escape_rate_json.py -q`: 28 passed (13.4 s).
- `check_sizes --changed 78da8f061`: 5 changed files, 0 over budget, 0 over ceiling
  (land_check 611/641, escape_rate 147/148, test_land_check 665/700).
- `static_delta --base 78da8f061`: PASS, 0 introduced.
- `rederive.py`: census 96, EXPECTED 175 -> 176, reachable live 309 -> 310; report/stamps
  re-read sabotage (47/47 BITE) + parameter-proofs (18/18) at 8ee7f88e8.
- `docs/projection-layer-design.md` §3 line counts re-derived: escape_rate 148 -> 147,
  land_check 641 -> 611 (`test_projection_census.py` 10 passed).
- Seam gate `harness.py check --fail-on-seam --base 78da8f061`: no seam touches, exit 0.
- `make verify-changed BASE=78da8f061` at the final commit: exit 0, 13 of 827 test
  files selected, 178 passed / 1 skipped / 0 failed, static 9.4 s + tests 253.3 s = 265.7 s.
- `tip-audit --require-tip` at 4d1941121: 70/71, the 1 red is the suite receipt (lander's;
  never run `land-suite` in a lane), 0 walls stale.
- Final commit aca857fc6 (projection §6 sums after the pass2 worklog): census 96, EXPECTED 176,
  reachable live 310, report page unchanged, walls green; `test_projection_census.py` 10 passed.

## Last thing that worked

`uv run pytest scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py -q`:
25 passed (13.9 s). Mutation red proofs: dropping the `if base:` selection call reds both
parametrized e2e cases; disabling the snapshot identity guard reds the bad-row loop (the
other-sha row writes a receipt).
