# STATE — lane/small-guards-1

## Done
- Fix 2 on this branch: eec9e529f (map refresh + MAP_CHECK wiring + the verify-static-changed chain
  fix), 00c2eb14e (docs/README.md verified date + map), 672447b69 (sabotage catalogue row for the
  map guard + rederive), 9debb2382 (inventory dates), bf35735cb (all four walls re-read green at
  9debb2382), plus the worklog commit.
- Fix 1 and fix 3 are NOT on origin/land/final5; they are committed on branches off the unlanded
  reviewed lanes:
  - lane/small-guards-1-shallow off lane/wall-signal-followups-1 (7a90a7856) -> 248e79014
  - lane/small-guards-1-cache off lane/fresh-clone-corpus-red-1 (e44d21c29) -> 16cdc2787

## Next command (for the lander)
Carry the two side-branch commits when their lanes land, then land this branch; the suite receipt
(evidence/suite_green.json) is yours.

## Last thing that worked
Final verify-changed BASE=08386e4eb: static 24.5 s + tests 194.5 s = 224.1 s, 234 passed, 1 skipped,
exit 0. Walls at 9debb2382: sabotage 65/65, parameter-proofs 17/17, scenarios 49, parity 77.
tip-audit 87/88 (the one red is the land receipt). static_delta PASS, seam exit 0, sizes 0 over.
