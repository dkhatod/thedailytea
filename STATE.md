# STATE — lane/slow-test-timeout-policy-1

## Done
- b4454b904: red-first tests in `backend/tests/test_hang_guard.py` (slow 2.2 s under `-o timeout=1` red;
  `-n 2 --dist loadfile` red; slow deadline constant absent; unmarked sleeper still killed). Red: 3 failed,
  4 passed in 23.42 s.
- aec0ff641 (amended): root `conftest.py` `SLOW_TIMEOUT_S = 900.0`, one `_is_slow` predicate shared by the
  SIGALRM exemption and pytest-timeout marker, marker applied in the existing collection hook; session
  line names both deadlines. Docs: testing-and-deployment policy + measured numbers/outer bounds,
  testing-visibility sentence, LANDING precheck note, decisions.md provisional entry (19 Dec 2026).
- Worklog written (`evidence/worklogs/lanes/slow-test-timeout-policy-1.md`), `make log-lint` 0 red.

## Proof
- Owning tests: `make tests FILES="backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py"`
  → 22 passed, 40 s, peak 243 MB, exit 0.
- Gate proxy: `make tests FILES=".cache/gate-proof/test_slow_probe.py .cache/gate-proof/test_fast_probe.py" EXTRA="-o timeout=1"`
  → 2 passed in 2.83 s (4 s guarded); unmarked sleeper selection exits 1 (1 passed 9 failed, 15 s).
- Mutation (marker loop removed): 2 policy tests fail; restored → 7 passed in 13.13 s.
- Comments: 0 unmarked added since 746ebe584; ruff check/format green on changed python.

## Next command
- Commit worklog/STATE, run rederive and context_map --write, commit derived, then verify-static-changed
  BASE=746ebe584, static_delta PASS, sizes 0 over, seam 0, rederive clean, tip_audit --require-tip,
  context_map --check last. Report final sha.

## Open question
- 600 s `make tests` memguard stays per owner ruling; a 566 s node leaves only ~34 s headroom under load.
  No merge/push; handoff to review(`slow-test-timeout-policy-1`).
