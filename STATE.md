# STATE — dx-run-health-kill-1 (killed run reason and seconds in runs/run-health)

- Worktree /private/tmp/wt-dxkill; branch lane/dx-run-health-kill-1; base 898b9f10f; no merge/push.
- Persisted `killer`/`killer_reason`/caps/peak/`killed_s`/`killed_count` on `runs` (schema DDL + additive migrations); summary/vitest ingest read `killer.py` records; lake_receipts maps guard exit 124→cap/timeout_s, 137→memory/cap_mb, else exit; clean exit stores killer=exit, killed_s NULL, killed_count=0.
- run-health (split to `reports_sql/health.py`) flags verdict killed, non-exit killer, or receipt 124/137; emits killer/cap/peak/killed_s/killed_count and named issues; older rows coalesce killed_s from timestamps; clean exits excluded.
- Hard-killed dead observer recognized via pid liveness (fresh heartbeat alone no longer reads unknown).
- Real-artifact red-first tests in `harness/tests/test_visibility_run_kill.py`: 6 failed at base, 6 passed 23.57s after; focused suites 90 passed + 120 passed/1 skipped before splits; rerun after splits and static checks before final commit.
- Measured before/after: base run-health 14 rows (3 killed only by other issues, 33 observed killed + 63 receipt kills invisible); migrated real lake copy 107 flagged / 96 killed rows; fresh real ingest persists 63 receipt kill rows with cap/memory/killed_s and observed killed run unreported 124.6s/count 1.
- Docs: `docs/testing-visibility.md` §1b-ii/§I-need-X/§2/§11 plus ADR-0199 (gated docs: ADR + review); worklog `evidence/worklogs/lanes/dx-run-health-kill-1.md`.
- Sizes: 0 over budget, 1 pre-existing named debt `test_visibility_lake.py` lowered; comments 0; splits: lake_signatures, lake_receipt_fields, lake_vitest_rows, vt_render, schema_migrations, reports_sql/health, ingestor_registry test, skip_census test.
- Checks: verify-static-changed BASE=898b9f10f green (27 files, 20 primitive tests 5.96s, ruff/format/pyrefly 0, sizes 0 over, comments 0, context-map green); verify-static-delta PASS 0/0/0; log-lint 0 red; rederive dirty pins green; real-artifact kill tests 6 passed; post-fix impacted tests 115 passed 61.06s + 15 passed 27.60s. Commit clean; no merge/push.
