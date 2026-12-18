# STATE — lane/backend-reds-at-land77-1

## Done
- Floor 8b4a44baa; 35 fresh-clone reds fixed at root (16 fast + 19 slow + 1 teardown error;
  baselines 1113.66 s fast / 464.34 s slow). See work log §3 for each cause+fix.
- Fresh-clone AFTER (fresh DB, npm ci, CI=true): slow 811 passed/45 skipped, 275.29 s,
  exit 0; fast 5793 passed/226 skipped/856 deselected/4 xfailed, 655.86 s, exit 0.
- Checks: verify-changed BASE=8b4a44baa green (1854 passed/1 skipped, 164/879 files,
  static 15.3 s + tests 373.5 s = 393.9 s, peak 8723 MB, MEM=14000; default guessed 4000
  cap killed it on an 18-core box); sizes 0 over; comments 0; seam clean; static delta PASS
  (new 0, pre-existing 9); walls re-read at 6eb5f3c8f (sabotage 66/69, 3 baseline red;
  parameter-proofs/scenarios green; parity kept at 36fe6abfc); tip-audit 91/92 (only
  lander's evidence/suite_green.json receipt red); log-lint 0 red; context-map refreshed.

## Next command (for the lander)
- Land this branch (with land-suite-coverage-gap-1's land_suite_config.py/land_check.py/
  verify.yml changes, untouched here); the suite receipt evidence/suite_green.json is yours.

## Last thing that worked
- verify-changed green at 3cd24684f tree; worklog 8190 B; rederive green at final tree.
