# STATE — lane compose-prefix-cache-1 (FINAL)

Base `origin/land/final5` @ `34d5c55b4`; stacked `lane/compose-walk-speed-1-pass2` @ `9de37df36`
merged (census 97 / 89 / 39, EXPECTED 174, reachable 312, §6 re-quoted; parity green re-read at
1ad949854). Worktree `/tmp/wt-cpc1`; branch `lane/compose-prefix-cache-1`. **No merge, no push.**

## Result

- A1–A4 implemented and tested: `flow/part_ops.py`, `flow/pour_cached.py`, `flow/budget.py`,
  `flow/number_stamp.py`, `flow/crown_rules.py`, `flow/walk_reasons.py`; render memo content key
  (block's own slots, TypeScale content, ItemFacts content); true-LRU `MeasureMemo._bounded`;
  inline atom count in `printed_words_by_item`; faster `_appears`. Tests:
  `test_curated_flow_prefix.py`, `test_curated_budget.py`, witness matrix in
  `test_curated_flow_memo.py`, width invariance in `test_curated_flow_fanout.py`.
- Paired `make bench` n=5 (no `--record`, pool_sha 3227f638, workers 2): base `92bc9d187` p50
  4690 ms (load 9.51–8.29) vs tip p50 4700 ms (load 7.22–8.69): **Δ +10 ms; −0.45 s gate NOT
  met — reported honestly**. Identity: edition_items sha b04f7af9 on all 5 issues; normalized
  page_plan bytes identical every issue (1967270 B last); normalized sha differs only on issues 2
  and 5 by `/score/binding` (random edition id). Data in shared
  `records/studies/data/compose-prefix-cache-1/`.
- Probes recorded: C3 (`c3_c6.json`: 35 passes, 9 stable, 0 tails-only, 0 printed-equal-with-diff),
  C4 (`c4_memo_stores.json`: max briefs 252 / renders 4054 / bands 250 / composed 8), C5
  (`c5_rss.json`: parent 428–469 MB, child 297–302 MB at widths 2/4/8; documented in `fanout.py`),
  C6 (0 of 128 cross-issue compose_key duplicates). Shared study:
  `records/studies/compose-prefix-cache-1-2026-12-17.md`. Worklog:
  `evidence/worklogs/lanes/compose-prefix-cache-1.md`.
- Final checks recorded in the worklog: verify-changed static green / tests killed at 4000 MB
  memguard cap (exit 137, 0 failing; same as compose-walk), sizes 0 over, static_delta PASS,
  seam clean, rederive clean at FINAL commit (walls 0 stale; sabotage 47/47, scenarios 49 re-read
  green), tip-audit 69/70 (only lander's suite receipt), log-lint our log clean (41 pre-existing
  reds unchanged), ADR citations fixed for the plan split.

## Next command

None for the lancer: reviewer reads the worklog, shared study/data and branch
`lane/compose-prefix-cache-1`.
