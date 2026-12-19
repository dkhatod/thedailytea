# STATE — lane/owner-tests-cap-1200-1

## Done
- scripts/land_check.py: `OWNER_TESTS_CAP = 1200` with two marked why/owner lines, passed only to
  the `owner-tests` step; other stages keep `_step`'s 900 s default (694/700 lines).
- docs/harness/LANDING.md "1200 s owner-tests cap", docs/decisions.md dated owner-approved row,
  scripts/land_precheck.py docstring kept true.
- scripts/tests/test_land_check_workers.py red-first pin
  `test_owner_tests_step_runs_under_the_owner_approved_1200_s_cap` (900 before, 1200 after);
  touched-file I001 blank line fixed.
- Red-first proof: before the cap, that test failed `AssertionError: {'wall-signal': 900, 'owner-tests': 900}`;
  after it passes.
- Owning tests: 69 passed in 232.14 s (five test_land_check*.py + test_land_precheck.py).
- Final gates at d93fee19d: `make verify-changed BASE=8b4a44baa` green (351 passed, 0 failed,
  1 skipped; 27 files; static 18.9 s + tests 451.1 s = 473.9 s); check_sizes --changed 0 over
  (land_check.py 694/700); static_delta PASS (0 introduced, 10 pre-existing); seam 0; context-map
  --check green; rederive final idempotent green (0 of 4 walls to re-read); tip-audit
  --require-tip 91/92 (1 red = suite receipt, lander's; all four walls read green); log-lint 0 red.
- Derived pins committed: inventory, census, projection quotes, report page, wall stamps (sabotage
  green 69/69 at b3181b3bd, parameter-proofs green, scenarios green, parity green) and context map.

## Next
- Hand off to the lander: no merge/push in this lane. Receipt `evidence/suite_green.json` stays
  the lander's; tip-audit's one red is that receipt.

## Open question
- Backend job `timeout-minutes: 40` unchanged on owner's instruction; tightness of 40 min for the
  ~995 s fallback plus other CI steps recorded as a follow-up in docs/decisions.md.
