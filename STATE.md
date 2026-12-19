# STATE — lane/curated-more-source-truth-1-pass2

- Worktree /tmp/wt-more1p2 from lane/curated-more-source-truth-1 @ 1e444d6e7 (corpus present).
- DONE: prose-only count corrections in test_curated_rundown_source_line.py (257 items; 10 raw domain / 17 merged rows; 138 items; 19 raw entries / 17 printed rows) and test_curated_short_entry_landings.py (10 host rows, `theverge.com, 18 more` + nine companions, AniList 10/7/6 -> 23; three `# why: ... · ADR-0101` lines); shared audit cluster 15 dated correction note. No logic/assertion change. Worklog written.
- Measured at 1e444d6e7 (live-2026-11-16): 19 raw entries, 257 items, 17 merged rows, 10 domain rows, 138 items in host rows, theverge 18, AniList 10/7/6 -> 23, a4/phone 17 rows.
- Checks green: sizes 0 over (186/186, 210/212); comments 0 unmarked; static_delta PASS.
- Next: commit worklog, run rederive (clean tree), context_map --write, verify-static-changed BASE=1e444d6e7, log-lint, tip_audit, final sha; no merge/push.
