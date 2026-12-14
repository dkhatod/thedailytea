# STATE — lane/claim-prune

**DONE. All three fixes green; sizes 0 over; `make explain` 0 unclassified.**

| Check | Result |
|---|---|
| `pytest scripts/tests/test_lanes.py scripts/tests/test_lanes_prune.py` | 45 passed |
| `check_sizes --changed 1084f1eaa` | 0 over budget, 0 over ceiling |
| `python3 scripts/adr_index.py --check` | 230/230 reachable |
| `make explain` | 0 unclassified (32 gates) |
| `make lanes ARGS='--prune --dry-run'` (shared ledger) | 4 kept (commit witness), 9 would prune |

**Module split (the sizes gate, not a preference).** `scripts/lanes.py` hit 860/700 lines, so:
- `scripts/lane_paths.py` — what a claim may cover (claimable/expand/over_cap/free_said)
- `scripts/lane_time.py` — age/clock/expiry/expiring
- `scripts/tests/test_lanes_prune.py` — the prune + expansion sections, importing test_lanes' fixtures
No ceiling was raised and no assertion was weakened.

## Open for the lander
- 9 reds in `scripts/tests` (test_concepts, test_sabotage, test_verdict_end_to_end, test_who) are
  in files this lane never touched; `test_who` names `_duckdb`. Reproduce on `1084f1eaa` to confirm.
- `evidence/recovery/` does not exist in a fresh worktree, so the brief's own example claim answers
  "holds no file" — correct and surprising.
