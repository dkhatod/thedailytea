# STATE — workflow-eval-followups-1 (implementation committed; checks next)

**Lane:** `lane/workflow-eval-followups-1` at /tmp/wt-wef1; floor `0a8577f81` (pass2 merged; origin/land/final5 was an ancestor).
**Done:** (1) `scripts/tests/test_workflow_eval.py` owns the linked-worktree-claiming-shared refusal: fixture linked
worktree with a local `.cache/tdt-visibility/visibility.duckdb` lake → exit 2, stderr names
`shared checkout resolved to this linked worktree` and `tea-shared-checkout`; mutation `if False:` → test red (exit 0).
(2) `scripts/workflow_eval_floor_snapshot.json` is the tracked floor-metrics extract (33 `floor_metrics` paths,
sha256 94f1d04f…) of the shipped shared snapshot at `as_of 2026-12-18T11:15:58Z`; it avoids `tip_stamps` text so
census/wall input sets do not move. `test_every_why_names_the_shipped_snapshot_floor` reads it with no skip, plus
`test_floor_snapshot_copy_matches_the_shipped_shared_snapshot` compares every leaf + rules refs against the shipped
timestamped copy when present and skips when absent. Red-first commit `bf288df77`; mutations: snapshot blocked
45→44 → 2 failed, rules why 547.3→500.0 → 1 failed; restored hashes verified.
**Next command:** run owning tests, inventory/reachability, --write/--check/--delta (scratch records), verify-changed
scoped, sizes/static/seam/rederive/tip-audit/log-lint; write worklog (## LOG + §10) + pass2 timing addendum + final STATE.
