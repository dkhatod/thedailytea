# dx-lake-ingest-schema-fix-1 — work log

**Wall clock:** 2026-12-20T04:41:42-05:00 → 2026-12-20T04:47:01-05:00   **Commands:** ~35   **Guarded seconds:** ~100 (tests)
**Tip at start:** b37b1d98b   **Tip at end:** lane commit follows this log   **Files touched:** harness visibility code/tests, worklog, derived context map
**Base/worktree/branch:** land/land-79 `b37b1d98b42de880a32e1d530ad3346449b715a1` (current clean tip; `7e2736bc9` is an ancestor) · `/private/tmp/wt-lakeingest` · `lane/dx-lake-ingest-schema-fix-1`

**Premise correction (reframe):** the brief's observed `runs 18 columns but 11 values` failure belongs to the older slow-tests base `392819c82` (it lacks `d6db51910`). Current clean land/land-79 tip `b37b1d98b` already has the named-column production fix from `d6db51910`; the same 18-column-lake repro fails on `392819c82` and succeeds on `b37b1d98b`. What remained was the brief's shared-owner/regression hardening: `lake_ingest` and `lake_receipts` duplicated separate named-column `INSERT INTO runs` strings, and no test pinned the full migrated `runs` column shape through production clean/killed ingest.

## LOG

```jsonl
{"t": "2026-12-20T04:41:42-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read brief, AGENTS.md, AGENT-SKILLS.md, HANDOFF §9/§19/§22/§51/§92, SWARM-BOARD, docs/testing-visibility.md, schema/schema_migrations/lake_ingest/lake_vitest_ingest/lake_receipts/lake/killer/schema_migrate and visibility tests", "exit": 0, "why": "verified base ancestry and schema/writer shapes; found b37 already has named columns from d6db51910, duplicate runs insert owner in lake_receipts, and no full-schema/migration ingest regression test"}
{"t": null, "stamp": "none", "cmd": "git archive 392819c82 harness/bin/tdt_test_visibility + harness/core into /private/tmp/dx-lakeingest-scratch/code392; prepped 18-col lake with current schema; ran 392 ingest into same lake/run fixture", "exit": 1, "why": "red reproduction of observed bug: BinderException table \"runs\" has 18 columns but 11 values were supplied; current b37 ingest same lake/run succeeded (row repro-clean green, 18 cols)"}
{"t": null, "stamp": "none", "cmd": "wrote harness/tests/test_visibility_runs_schema.py shared-owner test; uv run pytest harness/tests/test_visibility_runs_schema.py -q -p no:randomly", "exit": 1, "why": "red-first: ImportError cannot import name lake_run_row; shared runs insert owner did not exist"}
{"t": null, "stamp": "none", "cmd": "added lake_run_row.insert_run_row (validated named columns); routed lake_ingest._write_run_tx (generic/pytest/vitest) and lake_receipts.ingest_receipts through it; ran test file", "exit": 0, "why": "green: 1 passed; writer calls carry 18 ingest columns / 13 receipt columns by name"}
{"t": null, "stamp": "none", "cmd": "added fresh+migrated full 18-column schema test and migrated pre-killer lake clean+killed ingest test; uv run pytest harness/tests/test_visibility_runs_schema.py -q -p no:randomly", "exit": 0, "why": "3 passed in 0.24s: fresh/migrated runs columns exact; legacy 11-col row preserved NULL killer fields; clean exit killer=exit killed_count=0; killed cap killer_cap_s=2 killed_s=3.5 killed_count=1"}
{"t": null, "stamp": "none", "cmd": "uv run pytest 13 focused visibility/schema/ingest/kill/report/coverage/federation/lake/receipt/vitest-ingest files -q -p no:randomly", "exit": 0, "why": "168 passed, 1 skipped in 33.95s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest redaction_owner/vitest_e2e/skip_reason/scripts verdict+escape+review_brief -q -p no:randomly", "exit": 1, "why": "86 passed, 1 failed (vitest_e2e manifest versions 'unavailable' because worktree has no frontend/node_modules; fails before lake ingest, unrelated environment red)"}
{"t": null, "stamp": "none", "cmd": "committed 091f8a0a5; ran ruff/format/pyrefly, check_comments --changed b37b1d98b, check_sizes --changed b37b1d98b --base b37b1d98b, make verify-static-changed BASE=b37b1d98b", "exit": 1, "why": "ruff/format/pyrefly green, comments 0 unmarked, sizes 0 over budget/ceiling (lake_ingest 618/620, lake_receipts 117/118, new module 22 lines exempt); static red only context-map stale before last write"}
```

## What changed

- Added `harness/bin/tdt_test_visibility/lake_run_row.py`: one `insert_run_row(conn, values)` owner that builds a named-column `INSERT INTO runs` from a column mapping, rejects empty/unsafe identifiers, and cannot drift with positional column counts.
- `lake_ingest._write_run_tx` (used by generic/pytest and vitest ingest) and `lake_receipts.ingest_receipts` now call that one owner with named columns; the 18 ingest fields and 13 receipt fields are unchanged in value, including all seven kill columns.
- Added `harness/tests/test_visibility_runs_schema.py`: shared-owner routing test; fresh + migrated full 18-column schema pin with legacy row preservation; migrated pre-killer lake production clean+killed ingest assertions.
- Remaining positional non-runs inserts reported, not changed (scope targeted runs): `lake_ingest.py` `git_snapshots VALUES (6)` and `signatures VALUES (6)` match their schema today; `selector.py`/`verify_selection.py` `selection_runs VALUES (11)` match their schema today; tests with hand-written pre-migration DDL intentionally keep positional rows matching that old DDL.

## TDD red→green

- Original bug repro (same input, old code vs current base): `/private/tmp/wt-lakeingest/.venv/bin/python /private/tmp/dx-lakeingest-scratch/old_ingest.py` against 18-col lake → `BinderException: table "runs" has 18 columns but 11 values were supplied` (exit failure); current base ingest of same lake/run → `ingest ok repro-clean cols 18 rows [('repro-clean', 'green', None, None, None)]`. The existing commit `d6db51910` already fixed the positional production insert at the current base.
- Lane red-first (new code): `uv run pytest harness/tests/test_visibility_runs_schema.py -q -p no:randomly` → exit 1, 1 failed (ImportError missing `lake_run_row`).
- Lane green: same command after implementation → 1 passed; final 3 passed in 0.24s (exit 0).
- Focused visibility/ingest/kill/review batch: 168 passed, 1 skipped in 33.95s; second batch 86 passed, 1 environment-only failure (vitest e2e missing frontend node_modules, fails before lake ingest).

## Performance and scale

- No perf change: one INSERT per run row still, same parameters and transaction; shared helper builds the identical SQL string once per row and adds no lake queries or scans. Test overhead: 3 schema/migration/ingest tests 0.24s; focused 168-pass suite 33.95s.

## Checks and gates

- Ruff check/format, pyrefly: 0 errors on changed Python; `python scripts/check_comments.py --changed b37b1d98b`: 0 unmarked comments added; `check_sizes.py --changed b37b1d98b --base b37b1d98b`: 0 over budget, 0 over ceiling (no budget raised).
- `make verify-static-changed BASE=b37b1d98b` before derived refresh: only context-map stale (new files/worklog not yet indexed).
- Final clean-tip gate at `49aff3e77` (after derived files committed last): `make verify-static-changed BASE=b37b1d98b` exit 0 for 5 files — primitive duplication 20 passed, ruff/format/pyrefly 0, comments 0 unmarked, sizes 0 over budget/ceiling (`lake_ingest` 618/618, `lake_receipts` 117/117, new `lake_run_row` 22 lines exempt), doc sweeps/vocab/citations green, context-map green; residual `make log-lint` red is the pre-existing `land-79-lander-r4.md` missing lane-start row, untouched; own worklog `## LOG`/`## 10` passes preflight.

## Reframe + Ambition (report block)

- **Reframe:** this is **schema/writer drift prevention** for the run lake: one named-column insert owner owns every `runs` row, so an additive migration can add columns without breaking older positional writers or silently shifting values. Neighboring fields: database schema migration discipline and event-sourcing writer ownership; the analogy breaks because this lake is rebuildable local evidence, not durable transactional state. The brief missed that the current base already carried the production fix from `d6db51910`; the better shape was not another positional-to-named patch but removing the duplicate writer and pinning fresh + migrated schema behavior.
- **Ambition:** types used — Altitude (goal beyond: no additive schema change can ever make a real run unjoinable) and Depth (real 392-vs-b37 18-column repro, real migrate-then-ingest path, full 18-column shape/clean/killed fields). Skipped Range (narrow one-right-answer fix) and Speed. Outside judge: the red repro plus the regression tests and focused suites at the final tip; no self-grading.
- **TDD:** red-first shared-owner test failed ImportError; green after `lake_run_row`; original bug red proven on `392819c82` code + 18-col lake and green on `b37b1d98b`.
- **No comments:** no explanatory comments added; only the existing lint-suppression pattern `# noqa: S608` on the validated dynamic SQL line; comments gate 0 unmarked.
- **Perf:** no perf change (same single named INSERT per row, no extra queries).
- **Space/cleanup:** own `/private/tmp/dx-lakeingest-scratch` removed; lane claim released; no old worktrees/storage deleted; worktree kept clean for review.
- **Friction:** brief premise was stale relative to the merged land tip (`392819c82` bug already fixed by `d6db51910` on `b37b1d98b`) → ~10 min spent verifying ancestry, building a historical-code repro and reframing scope → smallest fix: brief generator should stamp the actual current land tip SHA and require a repro on that SHA before dispatch.
- **Limits:** no full suite/`verify-full`/`make verdict`; one unrelated vitest e2e failed on missing frontend `node_modules`; migrated-lake test covers generic ingest clean/killed while receipts shared-owner coverage uses fresh lake; vitest ingest uses the same `_write_run_tx` owner without a separate vitest-specific schema test.

## 10. Tools I did not use, and why

- make find — `not_used` (read named owners directly)
- make explain — `not_used` (read the Makefile targets and owning tests)
- make cost — `not_needed` (bounded real processes measured directly)
- make verdict — `not_run` (no merge/push; lake has no row for this lane sha)
- make lanes — `not_used` (single worktree; claim made)
- make verify-fast / make verify-full — `not_run` (focused owning tests + verify-static-changed used)
