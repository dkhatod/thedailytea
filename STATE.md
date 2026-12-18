# STATE — lane log-lint-preexisting-2 (finish the log-lint sweep at the moved floor)

Branch `lane/log-lint-preexisting-2`, worktree `/tmp/wt-llp2`, based on `lane/log-lint-preexisting-1`
`1fd088849` merged with `origin/land/final5` `9c079cb3b` (merge commit `cb96ceac4`; the three derived
conflicts `docs/projection-layer-design.md`, `evidence/projection/census.json`,
`scripts/tip_stamps.json` resolved to the floor side and re-derived).

Repaired the 4 post-base red logs (`curated-prune-axes-trials.md`, `demo-sample-removal.md`,
`demo-sample-removal-pass2.md`, `test-taxonomy-subset.md`) with derived §10 blocks and `## LOG`
opening rows; dropped 5 inferred `exit: 0` keys from the lane-1 derived command rows; corrected the
two stale lane-1 worklog assertions. Re-derived census tip-audit **153/103** (doc row
`153 | 29 | 4 | 17 | 103`, sum 400) after adding this lane's worklog; re-read the sabotage wall
green in **155.0 s** (60/60 guards bit) at `fccf1f29b` and recorded it in `scripts/tip_stamps.json`.
Every pin matches; 0/4 walls stale; `make log-lint` rc 0 tree-wide (§10 145 of 156, LOG 146 of 156,
0 red); 56 worklog/lane-start tests pass; `make tip-audit ARGS=--require-tip` 82/83 with the one red
the lander's suite receipt (`evidence/suite_green.json` read at `cf67759f20ad`) — `make land-suite`
is the lander's and was not run. No merge, no push; land-suite/verify-fast/verify-full never run.
