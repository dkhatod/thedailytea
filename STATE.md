# STATE — lane/claim-prune

**Last thing that worked:** wired `--prune` reading confirmed; root cause of fix #1 found.

## Root cause, fix #1 (measured)
`stale_reason()` judges a claim live if `alive(claim["pid"])`. But `owner()` deliberately records
the **nearest non-wrapper ancestor** — for every subagent that is the `pi` harness (`89513`, also
`41754`). Both are ALIVE now. Ledger proof: `capacity.json` and `recovery.json` both carry
`pid: 89513`, dead lanes, printed `live since 12:13 (1h 14m ago)` by `make lanes`.
So a dead lane's claim looks live until the 90-min clock expires. Fix: add witnesses.

## Rule (MANAGER.md "A claim cannot tell writing from died writing")
prune = **no process with that lane** + **no commit in the window** + older than the budget.
Default 90 min. Print every prune with its age; `--dry-run` prints `would prune`.

## Open question (fork, flagged in report)
The brief's example prints `pruned recovery: 62 min` (62 min < the 90-min budget). MANAGER says
"older than the brief's budget (default 90 min)". Both cannot hold with one threshold. Chosen:
`--window` governs both the commit window and the quiet-age floor (conservative, reversible);
the 62-min case is reproducible with `--window 60`. Provisional.

## Next command
`make lanes CLAIM="scripts/lanes.py scripts/tests/test_lanes.py docs/lanes.md" LANE=claim-prune`

## Fixes 2 and 3
2. `claimable()` refuses dir/glob by design (friction-fixes *chose* refusal + better message).
   Brief reverses that: expand, cap 5, print exact CLAIM line + friction shape. Brief wins.
3. `docs/adr/` = 231 files, no README.md.
