# STATE — lane/merge-resolution-audit-1

## Done (final tip 93734ef31, branch lane/merge-resolution-audit-1 off 8b4a44baa)
- `scripts/merge_audit.py` (661/700 lines, gate, owner landing): for each first-parent merge in
  `base..tip` it reads `diff(mainline, M)` and `diff(incoming, M)`, minus the incoming lane's own
  diff, and asks them of every lane hunk landed so far; a loss is attributed to the first merge
  that caused it. Derived pins exempt; `harness/merge_audit.json` overrides need a `why` (exit 2).
- `scripts/land_precheck.py`: stage (a) `merge-audit`; seven stages.
- `scripts/tests/test_merge_resolution_audit.py` (14, synthetic repos);
  `scripts/tests/test_land_precheck.py` updated to seven stages.
- `docs/adr/0198-a-merge-resolution-is-audited-against-every-lane-it-lands.md`;
  `docs/harness/LANDING.md` (seven stages + the lander's override sentence);
  `harness/scripts.toml` row + raise (ceiling 209 -> 210, 24 raises); derived pins re-derived;
  walls signed green (sabotage 621baddf1, scenarios 25c63f8d9, parameter-proofs f8b8700ec).

## Next command (for the lander)
`make land-check BASE=<pre-merge sha> ARGS=--precheck` — stage (a) names every dropped hunk in
about 1.5 s; record each deliberate resolution in `harness/merge_audit.json` with its `why`, in
the same commit as the resolution. The suite receipt is the lander's (tip-audit 91/92, that red).

## Open question
- None blocking. Watch the first landing: 45 findings at land-77 is the honest count of what the
  merge superseded, and a lander who cannot read a dropped hunk's override will need it named.

## Last thing that worked
- `scripts/merge_audit.py --base 3b048f13b --tip 8b4a44baa`: 20 lanes, 385 hunks, 45 findings,
  1.5 s, naming `lane/ci-green-after-land76-1 scripts/tests/test_receipt_lane.py hunk 1`
  (+ "    time.sleep(30)") at merge e4fb8afe4.
- `make verify-changed BASE=8b4a44baa`: green, 369 passed, 0 failed, 1 skipped, 375.4 s.
- `make sabotage` at 621baddf1: 69/69 guards bit, 0 baseline red.
