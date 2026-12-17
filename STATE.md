# STATE — lane/visuals-10x-2

Base `4be8047f5` (`origin/land/final5`); stacked on `lane/visuals-10x-1` @ `448d6a911` (merges at
`c9b96b43f`). Worktree `/tmp/wt-vis2`; worklog `evidence/worklogs/lanes/visuals-10x-2.md`.

## Last thing that worked
- Merge of `448d6a911` committed (4 conflicts: STATE theirs; design doc + census.json +
  tip_stamps.json ours, to re-derive at the merged tip).
- Baseline `check_sizes --changed 4be8047f5`: 0 over budget, 1 over ceiling named debt
  (census.py 777); matte.py 546/546, explain_provenance.py 700/700,
  test_performance_telemetry.py 287/287 at 100 %.

## Next command
Implement the five brief items red-first:
1. page-need join point (`printed_pictures` from Composed plan, pay printed-and-owed after plan,
   no recompose; identity proof vs no-pass baseline),
2. admission before the matte (memory headroom, peak_mb 12000 enforced, defer with owed reason),
3. subprocess isolation for birefnet-portrait matte (fake-model test, no orphans),
4. owed states pending/failure/success + reason, retry-after does not burn attempt, fair ordering
   oldest first, idempotency key address+params, reader-visible owed count,
5. review followups (owed_rows/owed_lead tests, 5 MB vs 8 MB cap, measured CPU parallelism or
   corrected wording, study wording, explain-table placement, worklog numbers).

## Open question
- Reader-visible owed count surface: edition detail response (additive field) vs plan/colophon.
