# STATE — lane/backend-reds-at-land77-1-pass2

## Done
- Pass 2 on top of reviewed 22a024a07 (code/tests unchanged): worklog corrections
  (parse_offload flake, LAND_SUITE_WORKERS), review follow-ups + supersedes note
  recorded; `context_map.py --write` is the last content step so the derived
  map describes this tree. Gates re-run at the clean final sha; see lane report.
- Base lane: floor 8b4a44baa; 35 baseline reds fixed at root (15 fast fixes + 19 slow
  + 1 teardown error; the 16th fast baseline red was a load flake, unchanged;
  baselines 1113.66 s fast / 464.34 s slow). See work log §3 for each cause+fix.
- Fresh-clone AFTER (fresh DB, npm ci, CI=true): slow 811 passed/45 skipped, 275.29 s,
  exit 0; fast 5793 passed/226 skipped/856 deselected/4 xfailed, 655.86 s, exit 0.

## Next command (for the lander)
- Land this branch (with land-suite-coverage-gap-1's land_suite_config.py/land_check.py/
  verify.yml changes, untouched here); the suite receipt evidence/suite_green.json is yours.

## Last thing that worked
- Worklog/STATE final, `context_map.py --write` + `rederive.py` green at final tree;
  map check 0 at final sha.
