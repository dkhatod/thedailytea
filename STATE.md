# STATE — lane/precheck-doc-bounds-1 (2 followups from land-precheck-merged-1-pass2)

**State: done at `c0ab61485` (code, derived pins and wall stamps); this commit adds the work log,
STATE and a comment-only wording fix in the test file (tree clean, rederive every pin matches, 0
of 4 walls STALE).** Lane `lane/precheck-doc-bounds-1` off `origin/land/final5` @ `08386e4eb`,
merged with `lane/land-precheck-merged-1-pass2` @ `220d02054` at `ee91bcc4b` (the floor lacks
`scripts/land_precheck.py` and `scripts/tests/test_land_precheck.py`). Worktree `/tmp/wt-pdb1`.
Code commit `1828c5a11`; census commit `92c5b1005`; wall-stamp commit `c0ab61485`.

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

- Load 43 green: 2 passed in 218.03 s (stale-pin 86.41 s, clean 131.53 s calls) with faulthandler
  stuck dumps present; wall proof run measured 90.3 s wall / 62.6 s pins stage.
- Mutations: M1 remove `derived-pins` -> 2 failed (128.87 s); M2 full-pins detail -> 2 failed
  (220.54 s); M3 owning-tests budget-skip -> clean failed (143.24 s).

## Checks at c0ab61485 (tree clean)

- Owning tests `scripts/tests/test_land_precheck.py` + `scripts/tests/test_land_check.py`:
  **49 passed in 409.27 s** (29 + 20) under load.
- `make verify-changed BASE=08386e4eb`: 23 of 903 test files selected (includes both owning test
  files). Attempts 1 and 2 stopped at the 600 s tests child cap (exit 124, no test failure, load
  50-58); `env TIMEOUT=1200 make verify-changed BASE=08386e4eb` **green — 295 passed, 0 failed,
  0 error, 1 skipped, tests 659.8 s, static 30.6 s, total 697.3 s, peak 1314 MB**.
- `check_sizes.py --changed 08386e4eb`: 5 changed, 0 over budget, 0 over ceiling.
- `static_delta.py --base 08386e4eb`: PASS (new 0, pre-existing 0).
- `harness.py check --fail-on-seam --base 08386e4eb`: 0, no seam touches.
- `check_doc_freshness.py` 0 expired; `harness_docs.py` 26 old paths; `check_doc_citations.py`,
  `adr_index.py --check`, `vocab.py` exit 0.
- `rederive.py`: at 6ee8a7ac0 census updated (100 in universe) and projection quotes
  `docs/projection-layer-design.md` + `scripts/view.py` updated -> committed 92c5b1005; at
  92c5b1005 report unchanged, walls-refresh 1 of 4 to re-read — sabotage green in 342.5 s,
  64/64 guards bit, tree unchanged 0 -> 0, recorded in `scripts/tip_stamps.json` -> committed
  c0ab61485; clean rederive at c0ab61485 and after this commit: every pin matches this tree,
  0 of 4 walls to re-read.
- `tip_audit.py --require-tip`: 86/87, 0 of 4 walls STALE; sole red is the lander's stale
  `make land-suite` receipt (`evidence/suite_green.json` read at `279863bc7d35`).
- `worklog_lint.py`: 1 red only the pre-existing `verify-changed-plugin-edges-1.md`; own lane
  green (§10 block present, 0 blocks with only the opening row).

## Next command

Nothing for this lane; the lander's next step is `make land-suite` after merge.
