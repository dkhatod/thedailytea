# STATE — lane/repo-scaffolding-2-renames-1

## Done
- Final sha: see `git log -1` (last commit updates this state/worklog; sabotage/parameter-proofs/parity walls signed at 16d93e92f, scenarios at 39e094c61, report at bdf01ac6a, vulture whitelist at 6e0bdbaae).
- Stage commits: cheap renames + dev->probes; runtime memo/fanout; flow sub-roles pour/settle/pages/measure; docs/contracts/context/budgets/pins + `make where REL=`; selftest registration for where; vulture `__getattr__` whitelist; walls + report.
- Checks: lint-imports 14/0; check_sizes --changed 0 over budget; static_delta PASS 0 introduced; seam exit 0; rederive clean; tip-audit 91/92 (suite receipt only), 0/4 walls STALE green; log-lint 0 red; context-map/inventory/concepts green.
- verify-changed BASE=8b4a44baa: static red only at the floor rename-cap (`check_comments --changed` diffs `--no-renames` -> 611 comments in moved files counted as added); owning tests pass directly.

## Next command
- Land after review; re-warm corpus plan cache when corpus tests are run (flow module hash changed).

## Open question
- services/ by domain split (170 importers) split out as its own lane; `render_memo.py` stayed in flow.

## Last thing that worked
- Walls refresh green 4/4 (scenarios at 39e094c61, the other three at 16d93e92f); clean rederive every pin matches; tip-audit 0/4 stale.
