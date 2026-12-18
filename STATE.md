# STATE — lane/owner-tests-cap-1200-1

## Done
- scripts/land_check.py: `OWNER_TESTS_CAP = 1200` with dated owner-approved why comment, passed only to
  the `owner-tests` step; the other stages keep `_step`'s 900 s default.
- docs/harness/LANDING.md sentence 900 s → 1200 s owner-tests cap; docs/decisions.md dated
  owner-approved note; land_precheck.py docstring cap prose kept true.
- scripts/tests/test_land_check_workers.py: red-first pin
  `test_owner_tests_step_runs_under_the_owner_approved_1200_s_cap` (failed 900 before, passes 1200).
- Owning tests: 69 passed in 232.14 s (five test_land_check*.py + test_land_precheck.py).

## Next
- `make verify-changed BASE=8b4a44baa`; `check_sizes --changed`; `static_delta --base 8b4a44baa`;
  seam check; context-map LAST; `rederive.py` final; `make tip-audit ARGS=--require-tip`; log-lint;
  worklog commit.

## Open question
- None blocking. Backend job `timeout-minutes: 40` was not edited (owner approved 900 → 1200 only);
  tightness of 40 min for the ~995 s fallback + other CI steps recorded as a follow-up in decisions.md.
