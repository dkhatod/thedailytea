# STATE — lane/owner-tests-cap-1200-1

## Done
- scripts/land_check.py: `OWNER_TESTS_CAP = 1200` with two marked why/owner lines, passed only to
  the `owner-tests` step; other stages keep `_step`'s 900 s default (694/700 lines).
- docs/harness/LANDING.md: "1200 s owner-tests cap"; docs/decisions.md dated owner-approved row;
  scripts/land_precheck.py docstring caps prose kept true.
- scripts/tests/test_land_check_workers.py: red-first pin
  `test_owner_tests_step_runs_under_the_owner_approved_1200_s_cap` (900 before, 1200 after);
  removed pre-existing I001 extra blank line the static gate flagged in the touched file.
- Owning tests: 69 passed in 232.14 s (five test_land_check*.py + test_land_precheck.py).
- Static: static_delta PASS (0 introduced, 10 pre-existing); check_sizes --changed 0 over; seam 0;
  comments check 0 unmarked added; ruff check on land_check.py green.

## Next
- Final `uv run python scripts/rederive.py` on clean tree (refreshes census/inventory/quotes and
  stale walls; commit derived pins), then `uv run python scripts/context_map.py --write` LAST
  (commit map), then `make verify-changed BASE=8b4a44baa` green, `make tip-audit
  ARGS=--require-tip` (91/92 expected: suite receipt = lander's), `make log-lint`, sizes/static/seam.

## Open question
- Backend job `timeout-minutes: 40` unchanged on owner's instruction; tightness of 40 min for the
  ~995 s fallback plus other CI steps recorded as a follow-up in docs/decisions.md.
