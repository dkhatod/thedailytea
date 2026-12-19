# STATE — lane/ci-land-78-reds-1

- Floor: origin/land/final5 = 746ebe584 (land-78). Branch lane/ci-land-78-reds-1.
- Fixes committed at 5fe6dbde2 (plus worklog/STATE/stamp follow-ups):
  1. `land_check` sets `TDTOBS_OWNER_TESTS_CAP=1200` on the owner-tests step; `verify_changed` passes
     `TIMEOUT=<cap - measured static - 30 s>` to selected `make tests` (manual default stays 600).
  2. `test_static_changed.make_repo` uses `git init -q -b main`.
  3. `picture_passes._state_cutout` returns before model choice when `not passes.cutouts`; test pins empty
     `MATTE_MODEL_DIR`.
  4. `scripts_inventory._last_change` only reads `scripts/*.py` (derived JSON no longer dates the script); new
     pin `scripts/tests/test_scripts_inventory_last_change.py`; derived pins refreshed.
- Proof: 4 nodeids pass CI-like (/tmp/ci-cl78, TZ=UTC, isolated HOME, TDTOBS_PROFILE=ci) and normal worktree;
  full owning files 148 passed; full test_land_precheck.py 30 passed; sizes 0 over; static delta PASS; seam 0;
  bounded CI-like verify-changed selected 268 of 884, static 45.4 s + tests 594.5 s = 661.8 s, inner TIMEOUT 1124 s.
- Next command: `make walls-refresh` on a clean tree, commit stamps; then final context_map/rederive/tip-audit/log-lint
  at final sha. Open: walls refresh will clear stale sabotage/parameter-proofs/scenarios and suite receipt stays lander's.
