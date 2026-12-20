# dx-run-health-kill-1 — work log

**Wall clock:** 2026-12-20T02:41:01-05:00 → 2026-12-20T03:03:00-05:00   **Commands:** ~55   **Guarded seconds:** ~635 (tests)
**Tip at start:** 898b9f10f   **Tip at end:** final lane commit follows this log   **Files touched:** harness visibility code/tests, scripts tests, ADR/docs, worklog/STATE, derived maps/budgets

## LOG

```jsonl
{"t": "2026-12-20T02:41:01-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, AGENT-SKILLS, HANDOFF §9, DX bottlenecks #2, testing-visibility, killer/summary/lake_ingest/schema/lake/reports_sql/core and existing visibility tests", "exit": 0, "why": "confirmed killer reasoning exists in killer.py/summary but is not persisted in runs or surfaced in run-health; hard-kill summary also lost killer and could read unknown on a fresh heartbeat"}
{"t": null, "stamp": "none", "cmd": "wrote harness/tests/test_visibility_run_kill.py (6 real observer/memguard/receipt/lake/report tests) and ran it at base 898b9f10f", "exit": 1, "why": "red-first: 6 failed in 22.00s (missing killer columns, killed verdict unknown for hard kill, caps/killed_s absent from run-health); committed cb7b37e48"}
{"t": null, "stamp": "none", "cmd": "implemented killer.for_summary/for_receipt/stored/fresh_heartbeat/observer_dead, runs schema columns + migrations, lake_ingest/vitest/receipts persistence, run-health SQL split to reports_sql/health.py, ADR-0200 (renumbered from 0199 in pass2) + docs/testing-visibility.md", "exit": 0, "why": "persist killer/cap/peak/killed_s/killed_count and surface killed rows on run-health; real files only"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_run_kill.py -q -p no:randomly", "exit": 0, "why": "6 passed in 23.57s: cap timeout, memory cap, SIGTERM termination, unreported hard kill, clean observed exit with stale receipt, clean guard receipt"}
{"t": null, "stamp": "none", "cmd": "uv run pytest 8 visibility files + 5 later visibility files + scripts verdict/escape tests", "exit": 0, "why": "focused suites green before splits: 172 passed/3 failed (one description length, one positional test insert, one transient stale edit), then 90 passed and 120 passed/1 skipped after fixes"}
{"t": null, "stamp": "none", "cmd": "split modules to respect size budgets (lake_signatures, lake_receipt_fields, lake_vitest_rows, vt_render, schema_migrations, reports_sql/health, ingestor_registry test, skip_census test); ruff/format/pyrefly check", "exit": 0, "why": "0 over budget / 0 over ceiling growth; kernel files under recorded budgets; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "measured before/after on copied real lake /private/tmp/dxkill-metrics and fresh real receipts+run ingest /private/tmp/dxkill-fresh", "exit": 0, "why": "before run-health 14 rows / 3 killed only by other issues; after migrated copy 107 flagged / 96 killed rows with killed_s; fresh real ingest 63 receipt kill rows carry killer cap/memory + caps/peaks/killed_s and observed killed run carries unreported/124.6s/count 1"}
```

## What changed

- `killer.py` now owns the persisted kill record: `for_summary` (hard kills use `MEMGUARD_RECEIPT` and event span without inventing a kill on a clean exit), `for_receipt` (124 = cap/timeout_s, 137 = memory/cap_mb, else exit), `stored` (typed columns), `fresh_heartbeat`/`observer_dead` (pid liveness prevents a dead observer's fresh heartbeat reading as still running).
- `runs` gains `killer`, `killer_reason`, `killer_cap_s`, `killer_cap_mb`, `killer_peak_mb`, `killed_s`, `killed_count` via schema DDL + additive migrations; `lake_ingest`, `lake_vitest_ingest` and `lake_receipts` write them through the production ingest paths.
- `run-health` flags killed rows (verdict killed, a non-exit killer, or receipt exit 124/137), emits killer/cap/peak/killed_s/killed_count and an issues sentence naming the killer/cap; older rows get `killed_s` from `finished_at - started_at`, never for clean exits.
- `summary.py`/`vtsummary.py` publish the same killer record; `docs/testing-visibility.md` §1b-ii, §I-need-X, §2 and §11 + ADR-0200 record the contract (gated docs path: ADR + review).

## Before/after measured

- **Before (base 898b9f10f, real lake copy):** `run-health` matched 14 rows; only 3 were killed (all four showed other issues), no killer/cap/seconds columns; 33 observed killed runs and 63 receipt kill exits were absent.
- **After (same copy migrated + fresh real ingest):** migrated copy matches 107 flagged rows, 96 killed rows surfaced (33 observed killed + 63 receipt kill exits) with per-row `killed_s`. Fresh ingest of the real 3,304-line `receipts.jsonl` + real killed run `20261220T065520-a2098ff5df` persisted 63 receipt kill rows with `killer=cap`/`memory`, cap (e.g. 600s, 1200s, 4000 MB, 6000 MB), peak, and `killed_s`; the observed run persisted `killer=unreported`, `killed_s=124.6`, `killed_count=1`. Sample report row: `receipt-1684d70ac24e0a89 ... killer=cap killer_cap_s=600 killed_s=602 killed_count=1 issues=killed: cap 600s`.

## Tests and checks

- Red-first: 6 failed at base (`test_visibility_run_kill.py`); after implementation 6 passed 23.57s.
- Existing impacted suites before final split/import cleanup: 90 passed (lake/reports/skip/escape/verdict sources/e2e), 120 passed/1 skipped (federation/windows/run_completion/receipts/adoption/blobs/vitest_ingest/secrecy/terminal/redaction); broad visibility sweep 348 passed/1 skipped/11 failed/1 error, all failures were split/fixture wiring (receipt JSON wrapping, redaction owner module, moved registry fixture) fixed and rerun: 115 passed 61.06s + 15 passed 27.60s (includes all 6 real-artifact kill tests, redaction owner, receipts/adoption, reports, verdict sources, primitive-duplication pin).
- Sizes: 0 over budget, 1 named debt `harness/tests/test_visibility_lake.py` (over 700 ceiling, lowered budget 1087→1053); 27 changed files recorded with `check_sizes --write`.
- Comments: 0 unmarked. Lint/format/pyrefly: 0 errors on changed Python. `make verify-static-changed BASE=898b9f10f` green for 27 files (ruff/format/pyrefly 0, primitive duplication 20 passed 5.96s, vulture 0, sizes 0 over, import-contracts skipped, comments 0, context-map green); `make verify-static-delta BASE=898b9f10f` PASS 0/0/0; `make log-lint` 0 red; rederive dirty-tree pins green.

## Friction (one measured)

Adding seven columns to `runs` broke seven test fixtures that inserted positional 11-column rows, and every helper file on the path sat at or near its recorded line budget, forcing six module splits and test-file extraction before a cross-cutting visibility change could pass `check_sizes --changed`. Cost: ~25 minutes of detour and churn in unrelated tests. Smallest fix: shared `seed_insert_run` helper in harness tests (already in `seedutil.py` for lake tests) and a documented additive-budget path for intentionally additive schema visibility work.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (read named owners directly)
- make explain — not_used (read the Makefile targets and tests)
- make cost — not_needed (bounded real processes measured directly)
- make verdict — not_run (no merge/push)
- make lanes — not_used (single worktree)
- make verify-fast / make verify-full — not_run (focused owning tests + verify-static-changed used)

## Ambition and reframe

- **Altitude:** the goal beyond the goal is no killed run disappearing from the record: every observer or guard kill is attributable to its actual cap/signal/unreported cause and its lost seconds are queryable from the lake, not re-derived by hand from temp receipts.
- **Depth:** drove real pytest runs under real `scripts/memguard.sh` for timeout, memory, SIGTERM, unreported hard kill and clean exit; measured before/after on the real lake copy and a fresh ingest of the real receipts file; fixed the dead-observer fresh-heartbeat misclassification at its owner.
- **Range:** borrowed the observability practice of a typed kill event with measured cost, and used the repo's size-budget split pattern rather than raising budgets.
- **Reframe term:** this was **kill attribution and lost-cost accounting** in the run lake (one typed kill record on `runs`, surfaced by `run-health`), not a new monitoring page or a parser rewrite.
