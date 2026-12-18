# STATE — lane/merge-resolution-audit-1-pass2

## Done (branch off `lane/merge-resolution-audit-1` @ 7e1623f90)
- `scripts/merge_audit.py` `_outward`: subtracts the incoming lane's own added files from `back`
  and its added lines from `added` (symmetry with `gone`/`removed`). Lane/a deletes + lane/b
  re-adds, and lane/a removes + lane/b restores, are now 0 findings (both scratch repos /tmp/mra1-sc3
  sc4 exit 0; red-first tests in `scripts/tests/test_merge_resolution_audit.py`, now 16 tests).
- Stale-override line prints `merge-audit: 1 override(s) matched nothing: lane/x nope.py` (readable
  list, not tuple repr), exit still 0.
- Timing prose corrected to measured 2.89 s land-77 / 3.44 s land-76 (ADR 0198, LANDING.md,
  docstring, pass1 worklog).
- Floor re-measured after the fix: land-77 (3b048f13b..8b4a44baa) 20 lanes, 385 hunks, **44**
  findings (was 45; fanout.py hunk 3 was a line-based `"""` coincidence with the incoming lane's own
  added docstring line); land-76 (08386e4eb..3b048f13b) 19 lanes, 1879 hunks, **441** (was 443;
  editions.py hunks 17/23 `)` coincided with the incoming lane's own `)` addition). Headline
  test_receipt_lane.py time.sleep(30) and compose.py findings stand.
- Checks: two-file pytest 46 passed in 224.76 s; `make verify-changed BASE=8b4a44baa` green
  (371 passed, 0 failed, 1 skipped, 440.8 s); sizes 0 over (merge_audit 671/700); static_delta PASS;
  seam 0; context-map rederived last; rederive.py green (0 walls to re-read); tip-audit 91/92
  (suite receipt red = the lander's); log-lint 0 red.

## Next command (for the lander)
`make land-check BASE=<pre-merge sha> ARGS=--precheck` — stage (a) names every dropped hunk in
about 3 s; record each deliberate resolution in `harness/merge_audit.json` with its `why`, in
the same commit as the resolution.

## Open question
- The brief's premise that the `_outward` fix changes 0 floor findings is false: it removes 1
  land-77 finding and 2 land-76 findings (all line-text coincidences with the incoming lane's own
  added lines) and re-attributes 4 land-77 findings to the later merge that actually restored the
  line. Evidence in the pass2 worklog.

## Last thing that worked
- `uv run python scripts/merge_audit.py --base 3b048f13b --tip 8b4a44baa`: 20 lanes, 385 hunks,
  44 findings, 2.51–2.74 s (three warm runs), naming `lane/ci-green-after-land76-1
  scripts/tests/test_receipt_lane.py hunk 1 — +"    time.sleep(30)\n"` at merge e4fb8afe4.
