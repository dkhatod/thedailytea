# STATE — lane/ci-land-78-reds-1

- Floor: origin/land/final5 = 746ebe584 (land-78). Branch lane/ci-land-78-reds-1.
- Root causes measured:
  1. `verify_changed` selected `make tests` inherited Makefile `TIMEOUT ?= 600` inside the
     1200 s `land_check.OWNER_TESTS_CAP` step -> killed at 600 s -> NOT MEASURED. Fix: land_check
     sets `TDTOBS_OWNER_TESTS_CAP=1200` on the owner-tests child; verify_changed subtracts the
     measured static seconds + 30 s margin and passes `TIMEOUT=<budget>` to `make tests`.
  2. `test_static_changed` fixtures assumed `git init` default branch is `main` (CI Linux is
     `master`): explicit `git init -q -b main`.
  3. `test_picture_slice::test_the_cheap_pass_leaves_the_cut_out_owed` passed only with a model
     in `~/.cache/thedailytea/models`; CI has none -> cheap pass wrote `cutout_absent=model_absent`.
     Product fix: `_state_cutout` returns before `choice` when `not passes.cutouts`; test pins
     `MATTE_MODEL_DIR` to an empty dir.
  4. `test_land_precheck::test_a_clean_tree_is_green_on_all_seven_stages` failed when UTC date
     moved past the base inventory's `last_change`: `scripts_inventory._last_change` counted
     `scripts/scripts_inventory.json` (same stem) so the derived-pins commit dated itself and one
     re-derive was stale. Fix: only `scripts/*.py`; updated `scripts/scripts_inventory.json`.
- Checks so far: quick owning tests 133 passed normal.
- Next: commit, prove 4 nodeids in CI-like fresh clone (/tmp/ci-cl78) with the
  land_precheck xdist/TZ parity, run full owning files, verify-changed --base 8b4a44baa bounded
  CI-like, checks in brief, worklog + rederive + report.
