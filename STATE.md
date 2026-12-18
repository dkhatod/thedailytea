# STATE — lane/ci-green-after-land75-1

Floor: 08386e4eb (origin/land/final5). Final code tip: a4e484c95 (+ this worklog/STATE commit).

## Proof (fresh clone at a4e484c95, no harness-local, 6 local workers, CI env)
- `make land-check BASE=db5085eb`: owner-tests **exit 0** (whole suite green, static 28.6 + suite 28.6 = 818.7 s; pytest 8639 passed/247 skipped/4 xfailed/0 failed in 662.92 s; Vitest 1752 + 12 Playwright smoke); parity/sizes/static delta/pins exit 0; tip-audit 86/87 red = suite receipt stale (lander re-earns). EXIT 2, 902 s.
- `make land-check BASE=9c079cb3b`: owner-tests **exit 0** (selected 14 of 241 frontend; python 6721 passed/275 skipped/4 xfailed/0 failed in 477.02 s; 548.1 s); parity/sizes/static delta/pins exit 0; tip-audit 86/87 receipt stale. EXIT 2, 619 s.
- `make land-suite`: **green — 2153 passed, 6 skipped in 379.4 s**; receipt written digest 709249de8483, sha a4e484c959b3.

## Local cap records (not edited)
- verify-fast with 4-5 workers exceeded its 6144 MB memguard cap (peaks 6482/8389/8667 MB) and the owner-tests 900 s step timeout (suite green at 807.65 s); proof used `TDTOBS_PROFILE=ci PYTEST_XDIST_AUTO_NUM_WORKERS=6 KIT_CAP=24576`; 9c used `TIMEOUT=1800 MEM=16000` for the known 600 s/4 GB `make tests` cap.
- Push run CI artifact shows that cap killing the 642-file python selection at receipt exit 124 (599.5 s).

## Fixed in this lane
- evidence namespace leak (6 sys.modules entries) + bare evidence imports; red-first tests.
- backend job installs Chromium; workflow comments audited; explain setup prerequisite declared; browser step test.
- land-75 floor reds exposed by verify-fast: telemetry scope copy, capacity tests ambient CI profile, edition_reel corpus skip, reason-coverage unmeasured/stale allowlist, dev skeleton + reader fixtures, duplicate flow/cuts stem, formroute/desk-source stale tests, showcase corpus skip, class-based junit_key observer mapping, curated import-linter boundary (15 kept/0 broken), receipt-lane/check_examples/test_view timing flakiness, doc freshness dates.

## Next command
- Re-run `make rederive` after this commit; final checks: verify-changed scoped, sizes, static_delta, seam, log-lint, tip-audit.
