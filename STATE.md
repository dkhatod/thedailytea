# STATE — lane `claims-gate`

Worktree `/tmp/wt-cgate`, branch `lane/claims-gate`, base `lane/claims` @ `673752b64`
(**not** `land/queue` @ `3796715ab`: `harness/bin/claims.py` exists only on `lane/claims`, so the
object this lane gates is not on the integration tip yet. Stacked on purpose — see the work log).

## Last thing that worked
The gate is live and red: `python3 harness-local/agent-workflow/briefs/lint.py` names all 71 active
briefs (none carries a `## CLAIMS` block or the opt-out line yet). `make claims ARGS='--check
--lane claims-gate'` prints `lane/claims-gate: 2 rows, 0 held, 2 open`; the retro-fit guard is red
on my own row until this lane's commit exists — the honest state, not a bug.

## Next command
`make claims ARGS='--score --lane claims-gate'` after the commit → expect the guard green, 2 open.

## Open question
`--lane` applies to `--check`/`--score` only. Should lane close also require the tally line in the
report (a lint rule on reports), or stay a paste-by-hand habit? Left out: that is a report-shape
change, not a claims one.

## Deleted / not done
- No retro-fit of the other 70 briefs (each needs one `## CLAIMS` block or one opt-out line).
- `scripts/tests/test_briefs_lint.py` skips where `harness-local/` is absent (CI), by design.
