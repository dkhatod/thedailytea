# STATE — lane/slow-test-timeout-policy-1

## Done
- b4454b904: red-first tests in `backend/tests/test_hang_guard.py` (slow 2.2 s under `-o timeout=1` red;
  `-n 2 --dist loadfile` red; slow deadline constant absent; unmarked sleeper still killed). Red: 3 failed,
  4 passed in 23.42 s.
- 1f891853a: root `conftest.py` `SLOW_TIMEOUT_S = 900.0`, one `_is_slow` predicate shared by SIGALRM
  exemption and pytest-timeout marker, marker applied in the existing collection hook; session line names
  both deadlines. Docs: testing-and-deployment policy + measured numbers/outer bounds, testing-visibility
  sentence, LANDING precheck note, decisions.md provisional entry (19 Dec 2026).
- d5b08884e: `scripts/sabotage_catalogue_gates.py` context-map-check anchor moved to `verified: 2026-12-19`
  → `2026-12-18` (doc date change broke the row; tip_audit caught INEFFECTIVE).
- Derived settled: context-map (601693972), scripts inventory (7b19fff4b), tip stamps green sabotage wall
  (3e4e87bf6; 74/74 guards bit, 288.9 s, 0 of 4 walls stale).
- Worklog updated with full LOG rows and honest numbers; `make log-lint` green (0 red).

## Proof
- Owning tests: `make tests FILES="backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py"`
  → 22 passed, 40 s, peak 243 MB, exit 0.
- Gate proxy: `make tests FILES=".cache/gate-proof/test_slow_probe.py .cache/gate-proof/test_fast_probe.py" EXTRA="-o timeout=1"`
  → 2 passed in 2.83 s (4 s guarded); unmarked sleeper selection exits 1 (1 passed 9 failed, 15 s).
- Mutation (marker loop removed): 2 policy tests fail; restored → 7 passed in 13.13 s.
- Static: verify-static-changed BASE=746ebe584 green for 3 changed python files; static_delta PASS new 0
  pre-existing 0; sizes 0 over; seam 0; comments 0 unmarked; rederive every pin matches, walls-refresh 0 stale.
- tip_audit --require-tip: 96/97 checks pass; only lander-owned suite_green receipt stale; 0 walls STALE.

## Next command
- Commit this STATE/worklog, rerun rederive (expect 0 stale), verify-static-changed BASE=746ebe584,
  static_delta, sizes, seam, log-lint, comments, then context_map --check LAST; report final sha and hand
  to review(`slow-test-timeout-policy-1`).

## Open question
- 600 s `make tests` memguard stays per owner ruling; a 566 s node leaves ~34 s headroom under load.
- land-79 conflicts to record: docs/testing-and-deployment.md (verified date + section), docs/decisions.md,
  docs/harness/LANDING.md, STATE.md; no file this lane edited is in land-79's verify_changed/land_check/land_rows.
