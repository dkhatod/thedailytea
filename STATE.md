# STATE — lane/ci-red-after-land77-1

## Done
- 0953a30f8 + ff9c13ddd + 24f6073ae: wrap E501 line in scripts/tests/test_skip_guard.py:105, mark why/owner,
  refresh context-map; static_delta --base 3b048f13b PASS (new 0, pre-existing 10).
- 2ab395b45 + 17db22764: deterministic holder tests in scripts/tests/test_receipt_lane.py (waiter-marker
  handshake for queued, hold-until-killed for refused; fixes merge regression of d2c28fb3b's 30 s→6 s holder).
- Worklog evidence/worklogs/lanes/ci-red-after-land77-1.md written; evidence in
  harness-local/agent-workflow/evidence/ci-red-after-land77-1/ and command log logs/ci-red-after-land77-1.jsonl.

## Proof
- Before: 80 hogs queued test wait_s 0<2; 120 hogs refused test 0==75. After: same load both pass 40.10 s.
- Fresh clone CI-like 8b4a44baa (mac): 4 workers 2407 passed/10 skipped 545.0 s; 2 workers 963.7 s; after-fix
  fresh clone running at 2ab395b45 (expected green).

## Next command
- Run rederive.py at the prose commit (clean tree), commit derived pins/stamps, then final checks:
  static_delta --base 8b4a44baa, verify-static-changed, verify-changed BASE=8b4a44baa, seam, sizes, tip-audit
  --require-tip (receipt lander's), log-lint. Report final sha.

## Open finding
- CI land-suite log's "observer: 2 receipt(s) folded into the lake" is the auto-ingest line (2 guard receipts),
  not a failure count; observer hides pytest stdout and land_check looks for the wrong junit path, so a red CI
  log names no tests. Consider land_check printing observer nodeids (near 700-line ceiling).
