# STATE — lane/ci-land-78-reds-1

- Floor: origin/land/final5 = 746ebe584 (land-78). Branch lane/ci-land-78-reds-1.
- Fixes (code at 5d4e33a9d, plus derived pins/stamps/worklog/context-map commits):
  1. `land_check` sets `TDTOBS_OWNER_TESTS_CAP=1200` on owner-tests; `verify_changed` appends
     `TIMEOUT=<cap - static - 30 s>` to selected `make tests` (manual default remains 600).
  2. `test_static_changed.make_repo` uses `git init -q -b main`.
  3. `picture_passes._state_cutout` returns before model choice when `not passes.cutouts`; test pins empty
     `MATTE_MODEL_DIR`.
  4. `scripts_inventory._last_change` reads only `scripts/*.py`; new pin
     `scripts/tests/test_scripts_inventory_last_change.py`; derived pins refreshed.
  5. Sabotage anchor updated and new guard row `verify-changed-owner-tests-timeout`; walls refreshed green;
     context map and report/page re-derived; tip-audit only suite_green.json (lander's) red.
- Proof: 4 nodeids pass CI-like (4 passed 85.93 s) and normal worktree (4 passed 91.14 s); full owning files
  148 passed; full test_land_precheck 30 passed; verify-changed scoped 113 selected/884, 1310 passed 1 skipped,
  497.9 s (MEM=14000; default MEM=4000 killed at 366 s peak 4821 MB, recorded only); CI-like bounded
  verify-changed base 8b4a44baa 268/884, inner TIMEOUT=1124, 661.8 s total; sizes 0 over; static delta PASS;
  seam 0; rederive green; log-lint green.
- Next command: lander's `make land-suite` receipt after merge (not run in lane); worklog at
  `evidence/worklogs/lanes/ci-land-78-reds-1.md`. Open: default `MEM=4000` needs an owner ruling.
