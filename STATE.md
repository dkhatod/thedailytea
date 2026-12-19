# STATE — lane/slow-test-timeout-policy-1

## Done
- Red-first tests in `backend/tests/test_hang_guard.py`: slow-marked 2.2 s test with `-o timeout=1` fails
  (killed by pytest-timeout 300-s default too); `-n 2 --dist loadfile` loses the slow marker; slow-deadline
  constant absent. Red run: 3 failed, 4 passed in 23.42 s.
- Unmarked 2.2 s sleeper still fails at 1 s; existing hang/fixture/default pins green.

## Next command
- Implement root `conftest.py` slow policy: `SLOW_TIMEOUT_S = 900.0` applied as pytest-timeout marker on
  `slow` items (same marker predicate as SIGALRM exemption), update session line + docs/tests.

## Open question
- Whether land-79 (verify_changed/land_check moved there) keeps 600 s memguard / 1200 s owner cap; docs note
  outer bounds without raising them.
