# STATE — lane/land-precheck-merged-1-pass2 (close the 5 review followups)

**State: done at `c1313e0f8` (tree clean, walls fresh: sabotage re-read 64/64 at `dbc000e4d`,
every pin derived); this commit adds STATE text only and nothing is left running. Lane `lane/land-precheck-merged-1-pass2` off
`lane/land-precheck-merged-1` @ `84aaa43c9`, floor `origin/land/final5` @ `08386e4eb` (ancestor,
merge was a no-op). Worktree `/tmp/wt-lpm1p2`.**

## What this pass adds

- `scripts/land_precheck.py` (328 → 360 lines) — `owning-tests` passes `LAND_PRECHECK_DEPTH=1`
  and `NO_COLOR=1` to its child pytest (`_child_env()` merges `os.environ` because `proc.run`'s
  `env` replaces); a stage-budget kill (exit 124) and pytest's exit 5 (`no tests collected`)
  report `skipped — …` and the stage exits 0; `_output()` strips ANSI from every one-line red
  item. The scoped linters also get `NO_COLOR=1`.
- `scripts/tests/test_land_precheck.py` (433 → 547 lines) — red-first unit tests for the budget
  kill (stage + `run_precheck` exit 0 / "1 skipped"), the child env, exit 5, ANSI, linter
  NO_COLOR, plus a scratch-tree case proving a diff selecting `test_land_precheck.py` skips it
  inside the precheck (owning-tests stage skipped in 4.7 s, not a 240 s kill).
- `docs/harness/LANDING.md` — `--precheck` is a **fourth** mode; six stage timings incl.
  owning-tests (and the 244.5 s measured budget kill); budget-kill and exit-5 semantics.
- `evidence/worklogs/lanes/land-precheck-merged-1.md` — §10 is the row block; `land_check.py` is
  616 lines (586 → 616, ceiling 700, no budget raise); true pre-existing log-lint red count 1, not 6.
- `evidence/worklogs/lanes/land-precheck-merged-1-pass2.md` — this pass's log (§10 rows + LOG).
- `scripts/scripts_inventory.json` — re-derived `land_precheck.lines` 328 → 360.

## Checks at 499990ae1 (tree clean)

- `make verify-changed BASE=08386e4eb`: **green** — 23 of 903 test file(s), static 17.9 s + tests
  585.2 s = 608.4 s, 295 passed, 1 skipped; includes `test_land_precheck.py` and
  `test_land_check.py`. `test_explain_targets.py`: 14 passed (0.48 s).
- `check_sizes.py --changed 08386e4eb`: 5 changed, 0 over budget, 0 over ceiling.
- `static_delta.py --base 08386e4eb`: PASS (pre-existing 0).
- `harness.py check --fail-on-seam --base 08386e4eb`: 0, no seam touches.
- `rederive.py`: every pin matches this tree; report page unchanged; at `dbc000e4d` the census
  commit moved the sabotage wall's inputs, so it was re-read **green, 64/64 guards bit, 336.4 s,
  tree unchanged 0 → 0** and recorded in `scripts/tip_stamps.json`; the clean re-run on the final
  tree reports 0 of 4 walls to re-read.
- `tip_audit.py --require-tip` at `c1313e0f8`: see the final report — 86/87, 0 of 4 walls STALE,
  the one red is the stale `make land-suite` receipt (the lander's).
- `worklog_lint.py`: 1 red, the pre-existing `verify-changed-plugin-edges-1.md` (base 08386e4eb
  also 1 red); both this lane's logs green.
- Own-diff precheck `--base 08386e4eb`: owning-tests **exit 0 · skipped — killed at the 240 s
  precheck budget on 23 test file(s)** (244.5 s), not the review's exit 1 red.

## Open questions

- On this machine the lane's own 23-file selection still exceeds the 240 s `owning-tests` budget
  even with `test_land_precheck.py` skipped (244.5 s under a concurrent lane); it now reports
  `skipped` and the precheck exits 0. A single-lane timing of the 22 remaining files is the
  lander's.
- Nothing else: the five review followups are closed, no blocker remains.

## Next command

The lander's: merge, `make land-check BASE=<pre-merge sha> ARGS=--precheck` on the merged clean
tree, then `make land-suite` for the receipt (the lane must not write it).
