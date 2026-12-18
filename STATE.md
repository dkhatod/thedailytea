# STATE — lane/land-precheck-merged-1-pass2 (close the 5 review followups)

**State: code and docs done; checks in flight (tree clean at the commit below).**

## What this pass adds

- `scripts/land_precheck.py` (328 → 360 lines) — `owning-tests` passes `LAND_PRECHECK_DEPTH=1`
  and `NO_COLOR=1` to its child pytest (`_child_env()` merges `os.environ` because `proc.run`'s
  `env` replaces); a stage-budget kill (exit 124) and pytest's exit 5 (`no tests collected`)
  report `skipped — …` and the stage exits 0; `_output()` strips ANSI from every one-line red
  item.
- `scripts/tests/test_land_precheck.py` (433 → 548 lines) — red-first unit tests for budget kill
  (stage + `run_precheck` exit 0 / "1 skipped"), child env, exit 5, ANSI, linter NO_COLOR, plus a
  scratch-tree case proving a diff selecting `test_land_precheck.py` skips it inside the precheck.
- `docs/harness/LANDING.md` — `--precheck` is a **fourth** mode; six stage timings incl.
  owning-tests; budget-kill and exit-5 semantics.
- `evidence/worklogs/lanes/land-precheck-merged-1.md` — §10 is the row block; `land_check.py` is
  616 lines (586 → 616, ceiling 700, no budget raise); true pre-existing log-lint red count 1, not 6.
- `evidence/worklogs/lanes/land-precheck-merged-1-pass2.md` — this pass's log (§10 rows + LOG).
- `scripts/scripts_inventory.json` — re-derived `land_precheck.lines` 328 → 360.

## Next command

`make verify-changed BASE=08386e4eb` (scoped); then `scripts/tests/test_explain_targets.py`,
`scripts/tip_audit.py --require-tip`, `scripts/rederive.py` at the FINAL commit,
`harness/devx/worklog_lint.py`, and a clean-tree `land_check.pins(pins_only=True)`.

## Open questions

- On this machine, the lane's own 23-file selection still exceeds the 240 s `owning-tests`
  budget even with `test_land_precheck.py` skipped (244.5 s under a concurrent lane); it now
  reports `skipped` and the precheck exits 0. A single-lane timing of the 22 remaining files is
  the lander's to measure.
- The own-diff precheck's `derived-pins` refused on a dirty tree only because the untracked
  pass2 worklog existed during that run; the clean-tree pins mode is re-measured after the commit.

## Last thing that worked

Own-diff precheck `--base 08386e4eb`: static 0.5 s, doc-freshness 2.1 s, static-delta 13.1 s,
sizes 0.5 s, owning-tests **exit 0 · skipped — killed at the 240 s precheck budget on 23 test
file(s)** (244.5 s). `static_delta` PASS, `check_sizes --changed` 0 over, seam 0, log-lint 1
pre-existing red.
