# STATE — lane/repo-scaffolding-2-renames-1

## Done
- Commits: stage1 cheap renames + dev->probes; stage2 runtime memo/fanout; stage3 flow sub-roles pour/settle/pages/measure; docs/contracts/seams/context/budgets/pins and `make where REL=`; worklog + this state.
- Moves: see worklog §9. `lint-imports` 14/0; `check_sizes --changed` 0 over; rederive pins green on working tree (second pass); context map refreshed; census_classes has the context_map one-off row; harness.toml declares `settle/arrange.py`.

## Next command
- Stage and commit, then run `uv run python scripts/rederive.py` on the clean tree (report + stamps), commit the regenerated report if any, run tip-audit and verify-changed BASE=8b4a44baa.

## Open question
- Corpus plan cache needs a re-warm after the flow module hash changed; corpus tests timed out at 120 s.

## Last thing that worked
- 109 fixture flow tests passed; explain/naming/section 49 passed; ruff clean on changed files (vulture 16 pre-existing E501); docs citations green; ADR read-cut trims hit baseline.
