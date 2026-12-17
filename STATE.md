# STATE — lane compose-walk-speed-1

**Lane:** `lane/compose-walk-speed-1` @ base `origin/land/final5` = `90565a148`.
**Worktree:** `/tmp/wt-cws1`.

## Stack merged (done)
- `lane/curated-prune-templates` (`5849a1a17`)
- `lane/curated-prune-levers-2` (`4c17a7db4`)
- `lane/curated-prune-axes-trials-pass2` (`11192737a`)
- `lane/perf-loop-b-bench-followups` (`3b223b1d2`) — arrange.py conflict resolved: prune
  semantics + stage timers + arrange_compat; derived pins resolved to ours, rederive later.

## Next command
Freeze bench pool (`uv run python scripts/probes/compose_bench.py --freeze-pool`), then
`make bench` at the stacked tip (1 warm-up + 5 issues) and profile one compose.

## Open question
Whether the bench's `compose_bench` reads the dev DB profile 8eb9da88 (16 sources) and the
merged prune tip composes cleanly after the conflict resolution.

## Last thing that worked
Merges committed, `arrange.py` compiles (py_compile).
