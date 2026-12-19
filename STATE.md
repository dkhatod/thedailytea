# STATE — lane/ci-red-after-land77-1

## Done
- 0953a30f8 + ff9c13ddd + 24f6073ae: wrap E501 line in scripts/tests/test_skip_guard.py:105, mark why/owner,
  refresh context-map; static_delta --base 3b048f13b PASS (new 0, pre-existing 10).
- 2ab395b45 + 17db22764: deterministic holder tests in scripts/tests/test_receipt_lane.py (waiter-marker
  handshake for queued, hold-until-killed for refused; fixes merge regression of d2c28fb3b's 30 s→6 s holder;
  type as subprocess.Popen[str]).
- d9f0b489c + 289c198d4 + bf7bba2c4 + 43430e171 + final docs commit: worklog, STATE, report page, wall stamps
  (scenarios 49 + parity 77 re-read at 289c198d4) and context-map at fixed points.

## Proof
- Before: 80 hogs queued test wait_s 0<2; 120 hogs refused test 0==75. After: same load both pass 40.10 s.
- Fresh clone CI-like 8b4a44baa (mac): 4 workers 2407 passed/10 skipped 545.0 s; 2 workers 963.7 s.
- Fresh clone CI-like after fix at 43430e171: green 2406 passed/11 skipped 684.0 s (auto=4 workers).
- verify-changed BASE=8b4a44baa: green 2 files, 21 passed 84.9 s; static_delta --base 8b4a44baa PASS new 0
  pre-existing 10; verify-static-changed green 2 files; seam exit 0; sizes 0 over; log-lint 0 red; rederive
  idempotent; tip-audit 91/92 (only lander's suite receipt stale, 0/4 walls stale).

## Next command (for the lander)
- Push lane/ci-red-after-land77-1, review, land; run make land-suite at the landed tip to replace the suite
  receipt (tip-audit's only red here is that lander-owned receipt).

## Open finding
- CI land-suite log's "observer: 2 receipt(s) folded into the lake" is the auto-ingest line (2 guard receipts),
  not a failure count; observer hides pytest stdout and land_check looks for the wrong junit path, so a red CI
  log names no tests. Consider land_check printing observer nodeids (near 700-line ceiling).
