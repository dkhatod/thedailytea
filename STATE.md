# STATE — lane/merge-resolution-audit-1

## Done
- `scripts/merge_audit.py` (gate, owner landing): audits every first-parent merge in `base..tip`
  against the hunks of every lane merged up to it, reading both parents' losses and subtracting
  the incoming lane's own diff; derived pins exempt; `harness/merge_audit.json` overrides with a
  required `why` (exit 2 without one).
- `scripts/land_precheck.py`: stage (a) `merge-audit`, seven stages.
- Tests: `scripts/tests/test_merge_resolution_audit.py` (14, synthetic repos) +
  `scripts/tests/test_land_precheck.py` updated to seven stages.
- ADR-0198, `docs/harness/LANDING.md` (seven stages + the lander's override sentence),
  `harness/scripts.toml` row + raise (ceiling 209 -> 210), derived pins re-derived.

## Next command (for the lander)
`make land-check BASE=<pre-merge sha> ARGS=--precheck` — stage (a) names every dropped hunk in
about 1.5 s; record a deliberate resolution in `harness/merge_audit.json` with its `why`.

## Open question
- The sabotage wall's 3 BASELINE RED at f8b8700ec: `context-map-check` was one (fixed);
  8 candidate global guards re-run individually were green; the wall re-read was re-run at this
  tree and signed in `scripts/tip_stamps.json`.

## Last thing that worked
- `scripts/merge_audit.py --base 3b048f13b --tip 8b4a44baa`: 20 lanes, 385 hunks, 45 findings,
  1.5 s, naming `lane/ci-green-after-land76-1 scripts/tests/test_receipt_lane.py hunk 1`
  (+ "    time.sleep(30)\n") at merge e4fb8afe4.
