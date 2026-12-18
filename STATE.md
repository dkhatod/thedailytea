# STATE — lane/land-precheck-merged-1-pass2 (close the 5 review followups)

**State: in progress at the first pass2 commit (worktree /tmp/wt-lpm1p2, base 84aaa43c9 + floor
08386e4eb).**

## What this pass adds

- `scripts/land_precheck.py` — `owning-tests` passes `LAND_PRECHECK_DEPTH=1` and `NO_COLOR=1` to
  its child pytest/linters; a stage-budget kill (exit 124) and pytest's exit 5 (`no tests
  collected`) report `skipped — …` and the precheck exits 0 with "1 skipped" — not a red defect;
  `_output` strips ANSI from every one-line red item.
- `scripts/tests/test_land_precheck.py` — red-first unit tests for the budget kill, the child env,
  ANSI, exit 5, plus a scratch-tree case proving a diff selecting `test_land_precheck.py` skips it
  inside the precheck (no nested 240 s precheck).
- `docs/harness/LANDING.md` — `--precheck` is a **fourth** mode; six stage timings incl.
  owning-tests; budget-kill semantics.
- `evidence/worklogs/lanes/land-precheck-merged-1.md` — §10 is the row block; `land_check.py` is
  616 lines (586 → 616); true pre-existing log-lint red count is 1, not 6.

## Next command

`uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly`; then
`scripts/rederive.py`, `verify-changed BASE=08386e4eb`, sizes/static delta/seam, `tip_audit`.

## Open questions

- The lane's own 14-file landing diff now runs `owning-tests` on 23 files with
  `test_land_precheck.py` skipped by depth (~172 s, under the 240 s budget) — the next precheck
  run measures it.

## Last thing that worked

Red-first: 6 new unit tests failed before the `land_precheck.py` edit and pass after it;
`worklog_lint.py` reports 1 red (pre-existing `verify-changed-plugin-edges-1.md`), own log green.
