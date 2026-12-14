# STATE — lane/claim-prune

**Last thing that worked:** `scripts/tests/test_lanes.py` — 45 passed, 0 failed.
`--prune` (three witnesses + `--dry-run`/`--window`), and dir/glob expansion both green.

## Fix 1 — root cause and rule
`owner()` records the nearest non-wrapper ancestor, so every subagent of one session records the
**same** harness pid (`89513`: 6 claims, `41754`: 4 — both alive hours after those lanes died).
`alive(pid)` was therefore never a death witness. Now:
- clock past TTL -> prune, line `pruned <lane>: <N> min, age over the <ttl> min TTL`;
- pid gone (`no process`) -> prune once `no commit` in the window, line
  `pruned recovery: 62 min, no process, no commit` (the brief's measured case, reproduced);
- pid shared (`no process of its own`) -> ALSO needs age >= `--window` (default 90), so a lane
  reading 80 branches for 45 min keeps its claim;
- a commit touching the claimed paths inside the window keeps the claim.
Every keep prints its reason. `--dry-run` prints `would prune`; nothing is silent.

## Fix 2 — expansion
`expand()` turns a directory or a glob into files, cap 5, prints `expanded <dir> -> N file(s)`
and `claim: make lanes CLAIM="…" LANE=<lane>`. Over the cap prints `N over` / `keep these 5:` /
`over the limit:` (the `friction-fixes` shape).

## Fix 3 — docs/adr/README.md: NOT STARTED
231 files, 69 routed (30%), no README. Need six sections routed by question + generated file list.

## Next command
`make lanes ARGS='--prune --dry-run'` then build `docs/adr/README.md`.
