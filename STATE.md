# STATE — lane/slow-test-timeout-policy-1

## Done
- b4454b904: red-first tests in `backend/tests/test_hang_guard.py` (slow 2.2 s with `-o timeout=1` red,
  `-n 2 --dist loadfile` red, slow deadline constant red; unmarked sleeper still killed).
- Root `conftest.py`: `SLOW_TIMEOUT_S = 900.0`, one `_is_slow` predicate for SIGALRM exemption and
  pytest-timeout marker, marker applied in the existing collection hook; session line names both deadlines.
- Docs/tests: `pyproject.toml` why marker; `docs/testing-and-deployment.md`, `docs/testing-visibility.md`,
  `docs/harness/LANDING.md`, `docs/decisions.md` provisional entry.

## Proof
- Owning tests via make tests 3 files: 22 passed, 40 s, exit 0.
- Slow gate proxy via make tests 2 files `EXTRA="-o timeout=1"`: 2 passed 4 s; unmarked sleeper exits 1
  (9 failed worker crashes). Mutation removing marker loop: 2 policy tests fail; restored green 7 passed.
- Red run before fix: 3 failed, 4 passed (23.42 s).

## Next command
- Commit, run verify-static-changed/static_delta/sizes/seam/check_comments/rederive/context_map/tip_audit,
  write worklog/STATE, clean `.cache/gate-proof` (ignored), final review handoff.

## Open question
- No owner ruling on the 600 s memguard cap; policy keeps it and notes residual tightness at 566 s.
