# STATE — lane/precheck-doc-bounds-1 (2 followups from land-precheck-merged-1-pass2)

**State: edits proven; final checks pending at this commit.** Lane `lane/precheck-doc-bounds-1`
off `origin/land/final5` @ `08386e4eb`, merged with `lane/land-precheck-merged-1-pass2` @
`220d02054` at `ee91bcc4b` (the floor lacks `scripts/land_precheck.py` and
`scripts/tests/test_land_precheck.py`). Worktree `/tmp/wt-pdb1`. Code commit `1828c5a11`.

## What this lane adds

- `docs/harness/LANDING.md` — one sentence after the budget-kill paragraph: pytest exit 5
  (`collected no tests`) prints `skipped — …` and the precheck exits **0** with `1 skipped`,
  matching `stage_owning_tests` and the two exit-5 tests.
- `scripts/tests/test_land_precheck.py` — `test_a_new_script_with_a_stale_expected_pin_reds_the_pins_stage`
  and `test_a_clean_tree_is_green_on_all_six_stages` no longer assert wall-clock `took < 90`.
  A stage-line seconds bound was tried and measured failing under load 43 (stale-pin wall 90.3 s,
  derived-pins stage 62.6 s > 60), so both now assert load-independent details: stale-pin that
  `rederive: reachable` is in stdout (pins-only in-process, not the full rederive subprocess);
  clean-tree that no stage is `skipped —`, owning-tests is `test file(s) attributable, green`
  and derived-pins is `pins match this tree (rederive --pins-only byte-identical)`. The depth
  case keeps `_stage_seconds` + `STAGE_SECONDS = 60.0`.

## Proofs (shared logs in harness-local/agent-workflow/evidence/lanes/precheck-doc-bounds-1/)

- Load 43 green: 2 passed in 218.03 s (stale-pin 86.41 s, clean 131.53 s calls).
- Mutations: M1 remove `derived-pins` → 2 failed; M2 full-pins detail → 2 failed on the new
  detail assertions; M3 owning-tests budget-skip → clean failed on `skipped —`.

## Next command

Run final checks at the commit after worklog: `make verify-changed BASE=08386e4eb`, owning
tests `scripts/tests/test_land_precheck.py` + `scripts/tests/test_land_check.py`,
`rederive.py`, `tip_audit.py --require-tip`, `worklog_lint.py`; commit pins/STATE, report sha.
