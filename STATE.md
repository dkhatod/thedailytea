# STATE — lane compose-prefix-cache-1-pass2 (FINAL)

Base `origin/land/final5` @ `0ddc4e9c1` merged onto the trimmed lane; stack base
`lane/compose-walk-speed-1-pass2` @ `92bc9d187` intact. Worktree `/tmp/wt-cpc1p2`; branch
`lane/compose-prefix-cache-1-pass2`. **No merge, no push.**

## Result

- **Trimmed per the gate-failed decision.** The decision-grade bench (review: interleaved
  ABABAB+BA, base `92bc9d187` vs tip `85b8e0289`, pool_sha 3227f638) gave a median paired
  per-issue delta **+270.5 ms**, 3/5 issues regressing, median p50 7439 → 8899 ms — fails the
  ≤ −150 ms / ≤ 1 regression rule. A1 dropped: block render content keys, `flow/pour_cached.py`
  + pour counters, `flow/part_ops.py`, `number_stamp.py` extraction and inline word count,
  `test_curated_flow_prefix.py`. Dropped commits: `b53732b20` wholly, A1 parts of
  `4a3c91228` and `4e3adec09`.
- **Kept (proven, tested):** A2 compose-key witness matrix, A3 width invariance, A4
  `flow/budget.py` + `book.compose(..., deadline_s=...)` + loop-head guards + `layout.budget_expired`
  + R10 + no-deadline byte-identical (`test_curated_budget.py`), MeasureMemo true-LRU (independent
  of A1; eviction test in `test_curated_flow_memo.py`), C5 RSS doc in `fanout.py`, C3–C6 probe
  records.
- Identity at the trimmed tree (n=5, pool_sha 3227f638): `edition_items` per-issue sha identical
  to `base-final2.json` (rows 95, 92, 94, 80, 80), normalised `page_plan` bytes identical,
  sha differs only by the random `binding` on issues 2/5. Data:
  `records/studies/data/compose-prefix-cache-1/pass2-trim.json`.
- Study fixed (row counts 94,92,92,80,80 → 95,92,94,80,80; gate-failed bench + trim disposition)
  and docs updated (`docs/composition-engine-operating.md`, ADR 0088 citations). Worklog:
  `evidence/worklogs/lanes/compose-prefix-cache-1-pass2.md`.
- Checks: owning tests 85 passed / 1 xfailed; red-first at `92bc9d187` (budget ImportError, LRU
  test failed, width test absent); sizes 0 over budget (111 changed); static delta PASS; seam
  clean; verify-changed static-changed green 9.3 s, its 600 s pytest stage timed out at
  2154/7311 nodes with 0 failing (exit 124; owning+static stand in per brief); rederive at FINAL
  commit (0 walls stale); tip-audit `--require-tip` only
  lander's suite receipt red; log-lint green.

## Next command

None for the lancer: reviewer reads the worklog, shared study/data and branch
`lane/compose-prefix-cache-1-pass2`.
