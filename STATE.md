# STATE — lane/ci-red-after-land77-1

## Done
- E501 fix scripts/tests/test_skip_guard.py:105 (comment wrapped to <=100, marked why/owner),
  context-map refreshed (0953a30f8 + 8b...).
- Deterministic holder tests in scripts/tests/test_receipt_lane.py: a fixed-sleep holder raced
  guard startup under load (queued wait_s>=2 read 0; refused 0==75). Holder now waits for the
  guard's own waiter marker / until killed. Restores the merge-regressed holder window (d2c28fb3b
  set 30 s; land-77 merge reverted it to 6 s).

## Proof
- Before: under 80 CPU hogs + nice 19 queued test failed wait_s=0; under 120 hogs refused test
  failed assert 0 == 75. After: same load, both pass (40.1 s).
- Fresh clone CI-like at 8b4a44baa (mac, 4 workers): green 2407 passed/10 skipped 545 s; 2 workers:
  green 2407 passed/10 skipped 963.7 s. CI land-suite red is load-dependent, not deterministic here.

## Next command
- Commit worklog + STATE; run remaing checks (verify-changed BASE=8b4a44baa, verify-static-changed,
  static_delta --base 8b4a44baa, seam, sizes, rederive at FINAL commit, tip-audit, log-lint),
  fresh-clone after-fix land-suite.

## Open question / finding
- CI log's "observer: 2 receipt(s) folded into the lake" is the observer auto-ingest line (2 guard
  receipts), not a failure count; land_check._summary fell back to it and named no failing test
  (observer hides child stdout; junit lives in .cache/tdt-visibility/runs/<id>/native/pytest.xml).
