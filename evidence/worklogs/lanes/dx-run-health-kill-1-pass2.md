# dx-run-health-kill-1-pass2 — work log

**Wall clock:** 2026-12-20T08:20:00Z → 2026-12-20T08:40:00Z   **Commands:** ~30   **Guarded seconds:** ~65 (tests)
**Tip at start:** e01425eb2   **Tip at end:** branch `lane/dx-run-health-kill-1-pass2` tip   **Base:** 898b9f10f
**Files touched:** `harness/bin/tdt_test_visibility/vtsummary.py`, `reports.py`, `harness/tests/test_visibility_kill_followups.py`, `test_visibility_reports.py`, ADR 0200 rename/status, ADR index, STATE, pass1 worklog refs, derived context map, this log.

## LOG

```jsonl
{"t": "2026-12-20T08:20:00Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T08:22:00Z", "stamp": "observed", "cmd": "git coworktree add -b lane/dx-run-health-kill-1-pass2 /private/tmp/wt-dxkill2 lane/dx-run-health-kill-1", "exit": 0, "why": "pass2 worktree from e01425eb2"}
{"t": "2026-12-20T08:24:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_visibility_kill_followups.py -q -p no:randomly", "exit": 1, "why": "red-first: 2 failed in 5.20s (vitest dead-observer fresh heartbeat read unknown; un-migrated run-health printed no lake file)"}
{"t": "2026-12-20T08:25:00Z", "stamp": "observed", "cmd": "edit vtsummary.py observer_dead + killed open-phase liveness; edit reports.py schema-behind error page; rename ADR 0199->0200 proposed; regenerate ADR index", "exit": 0, "why": "fix three review followups"}
{"t": "2026-12-20T08:27:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_visibility_kill_followups.py harness/tests/test_visibility_reports.py::test_pre_column_lake_degrades_until_writable_connect -q -p no:randomly", "exit": 0, "why": "3 passed in 0.96s after fix"}
{"t": "2026-12-20T08:28:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_visibility_run_kill.py harness/tests/test_visibility_kill_followups.py harness/tests/test_visibility_reports.py::test_pre_column_lake_degrades_until_writable_connect harness/tests/test_visibility_schema.py -q -p no:randomly", "exit": 0, "why": "17 passed in 19.42s (6 real kill + 2 followup + pre-column + schema)"}
{"t": "2026-12-20T08:29:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_visibility_reports.py harness/tests/test_visibility_vitest_ingest.py -q -p no:randomly", "exit": 0, "why": "59 passed in 34.71s"}
{"t": "2026-12-20T08:31:00Z", "stamp": "observed", "cmd": "make verify-static-delta BASE=898b9f10f", "exit": 0, "why": "PASS: 0 introduced / 0 pre-existing / 0 fixed across ruff/format/pyrefly/sizes"}
{"t": "2026-12-20T08:32:00Z", "stamp": "observed", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "green at final tree after ruff fixes: 30 changed python files, 20 primitive tests 6.64s, ruff/format/pyrefly 0, sizes/comments/context-map/doc gates green"}
{"t": "2026-12-20T08:33:00Z", "stamp": "observed", "cmd": "make log-lint && uv run python scripts/adr_index.py --check", "exit": 0, "why": "worklog lint and ADR index green (242 ADRs reachable)"}
```

## Fixes

1. **ADR collision / acceptance.** Renamed `docs/adr/0199-a-killed-run-records-what-killed-it-and-what-it-cost.md` to `docs/adr/0200-a-killed-run-records-what-killed-it-and-what-it-cost.md`, heading to ADR-0200, status from lane-claimed `accepted` to `proposed — owner acceptance pending at landing (a lane cannot accept its own ADR)`, Related notes the renumber against cache ADR-0199. Regenerated `docs/adr/README.md` via `adr_index.py --write`, updated STATE/pass1 worklog/context-map. At base 898b9f10f the next unused number is 0199, but cache pass2 tip 3a6023552 owns 0199 (`verify-changed` cache); 0200 is unused on both trees so both land without collision.
2. **Vitest liveness.** `vtsummary.py` now computes `heartbeat_live = fresh_heartbeat(events) and not observer_dead(events)` once and passes it to reconcile and `_killed`; `_killed` also matches summary.py by treating an open phase with no exit and a dead/no-live observer as killed. Removed a redundant no-op discovery branch. New red-first test covers fresh heartbeat + dead pid → killed/unreported and live pid → still_running.
3. **Read-only un-migrated lake.** `reports.run_report` now distinguishes an existing lake whose query failed from a missing lake: it renders a schema-behind/migration page naming the real query error (e.g. missing `killer`), the lake file path, and the writable-connect path (`make visibility-ingest`) without claiming `no lake file` and without writing on read. Missing-lake and caller-supplied-connection pages keep their existing shape. New test creates a pre-killer `runs` table, asserts the truthful page and that the read-only report leaves `runs` un-migrated, then migrates via writable connect and rereads. Additive schema/migrations untouched.

## Reframe + Ambition

- **Reframe:** the three findings are one class — the record must state the truth at the edge instead of falling back to a generic missing-data story (unlive observer must be dead; existing-but-older lake is schema-behind, not missing). Fixed at the owners (`killer.observer_dead` consumed by vtsummary; reports error formatter), not in callers.
- **Altitude:** every killed vitest run is attributable like a pytest run; read-only diagnostics never require a write to tell the truth.
- **Depth:** red-first tests used real pid liveness and a real pre-killer DuckDB lake; verified un-migrated columns stay absent after read.
- **Range:** skipped; narrow followup with one right answer.
- **Outside judge:** pytest red→green (2 failed → 3 passed / 17 passed / 59 passed), verify-static-delta PASS, verify-static-changed green, log-lint 0, adr_index 242/242.

## TDD

Wrote `harness/tests/test_visibility_kill_followups.py` first and ran it against the unfixed tree: both tests failed on the same real inputs (vitest fresh heartbeat + dead observer returned verdict `unknown` with `open_phase`/`still_running` instead of `killed`/`unreported`; read-only `run-health` on a pre-killer lake printed `no lake file at`). Then wrote the minimal fixes in `vtsummary.py` (single `heartbeat_live` liveness rule shared by reconcile and `_killed`) and `reports.py` (schema-behind error page for an existing lake), and reran the same tests green: 2/2 followups, 17 focused kill/schema/pre-column tests, 59 reports/vitest-ingest tests. Existing `test_pre_column_lake_degrades_until_writable_connect` was updated to assert the new truthful page instead of `no lake data yet`; no production code was written before its failing test.

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (review JSON named exact files)
- make explain — not_used (read target source directly)
- make cost — not_needed (focused tests under 35s)
- make verdict — not_run (no merge/push)
- make lanes — not_used (private worktree)
- make verify-fast / make verify-full — not_run (focused owning tests + verify-static-changed)
