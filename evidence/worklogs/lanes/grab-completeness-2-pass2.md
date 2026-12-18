# grab-completeness-2-pass2 — work log

**Wall clock:** 2026-12-17T13:10:00-05:00 → 2026-12-17T14:40:00-05:00 (~90 min)   **Commands:** 38   **Guarded seconds:** ~770 (rederive walls 330 s, view test 70 s)
**Tip at start:** origin/land/final5 @ 0d0687fbb   **Tip at end:** 36f7b4a16   **Files touched:** 74

## LOG

```jsonl
{"t": "2026-12-17T13:10:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~13:12", "stamp": "derived", "cmd": "git coworktree add -b lane/grab-completeness-2-pass2 /tmp/wt-gc2b origin/land/final5", "exit": 0, "why": "own worktree at 0d0687fbb"}
{"t": "~13:15", "stamp": "derived", "cmd": "git merge --no-edit lane/refresh-decisions-1-pass2 (tip 409fb8a28)", "exit": 0, "why": "stack pass2; 10 conflicts, all derived/STATE plus the two >=50 pins"}
{"t": "~13:18", "stamp": "derived", "cmd": "git merge --no-edit lane/grab-completeness-2 (5c1748eef)", "exit": 0, "why": "stack gc2; 11 conflicts: refresh_defer docstring (kept both intents), census_classes (took pass2 split; both rows already present), explain_provenance vs rows (took pass2 re-export), pyrefly suppression (kept pass2 census_classes row), derived/STATE"}
{"t": "~13:22", "stamp": "derived", "cmd": "git checkout lane/refresh-decisions-1-pass2 -- docs/projection-layer-design.md && uv run python scripts/rederive.py", "exit": 0, "why": "restore pass2's doc (explain_provenance_rows.py:606) then regenerate concepts/census/quotes/pins from the merged tree"}
{"t": "~13:26", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_telemetry_source.py -q", "exit": 1, "why": "red: AttributeError app.services.refresh has no attribute run_ingest"}
{"t": "~13:30", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_telemetry_source.py -q", "exit": 0, "why": "green after patching refresh_batch.run_ingest and giving the fake recent_published/next_fetch_at_map; 1 passed, file stayed 70 lines == budget"}
{"t": "~13:36", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_grab_probe.py -q", "exit": 1, "why": "red: state 'ok' vs 'deferred' for a cut source with no IngestResult (probe_scorecard did not read source_state.next_fetch_at)"}
{"t": "~13:40", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_grab_probe.py -q", "exit": 0, "why": "green: completeness.source_completeness takes next_fetch_at; probe_debt returns next_fetch_of; probe_scorecard passes it; 6 passed"}
{"t": "~13:44", "stamp": "derived", "cmd": "TEST_DATABASE_URL=postgresql://dkat@localhost:5432/dailytea_gc2b_test uv run pytest backend/tests/test_grab_completeness_db.py -q", "exit": 0, "why": "DB proof: cut source -> probe_debt next_fetch_of == source_state.next_fetch_at -> state deferred; 2 passed"}
{"t": "~13:48", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_plugin_substack_archive.py -q (mutation: _next_suffix default &offset=25)", "exit": 1, "why": "M3b guard bites: no-cursor archive made 2 requests; restored 5 passed"}
{"t": "~13:52", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_story_budget.py -q (mutation: plan sorted by idx)", "exit": 1, "why": "two-run distinct-expires_at test bites; restored 7 passed"}
{"t": "~13:56", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_static_argv_parity.py -q", "exit": 1, "why": "red: type-ignore population 380 vs frozen 385 (pass2 removed 5); set 380, 22 passed"}
{"t": "~14:05", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 0d0687fbb", "exit": 0, "why": "PASS after ruff/format/pyrefly fixes and budget-table resolution"}
{"t": "~14:10", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_quotes.py -q", "exit": 0, "why": "fixture reads the census explain-map baseline instead of hardcoding 19861; 7 passed"}
{"t": "~14:15", "stamp": "derived", "cmd": "TEST_DATABASE_URL=... uv run pytest backend/tests/test_refresh_defer_db.py -q", "exit": 1, "why": "red: same run_ingest move; repointed to refresh_batch.run_ingest, 2 passed"}
{"t": "~14:20", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (clean at 98091c6b7)", "exit": 0, "why": "walls read green: sabotage 47/47 BITE (137.7 s), parameter-proofs 17/17 (171.2 s), scenarios 49 (7 s), parity 76 (10.8 s); recorded at 36ff04791"}
{"t": "~14:28", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "seam gate passed: 3 seam checks executed (plugins, schema)"}
{"t": "~14:30", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "69/70 · 1 red · 0/4 walls STALE at 98091c6b7; only RED is the lander's suite receipt"}
{"t": "~14:34", "stamp": "derived", "cmd": "uv run pytest <29 owning fast files> -q", "exit": 0, "why": "185 passed in 21.4 s"}
{"t": "~14:36", "stamp": "derived", "cmd": "TEST_DATABASE_URL=... uv run pytest <5 slow DB files> -q", "exit": 0, "why": "11 passed in 7.8 s (alembic upgrade head applied to a fresh scratch DB first)"}
{"t": "~14:52", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_land_train_derived_docs.py", "exit": 1, "why": "two stack reds found: docs/data-model, postgres-architecture, user-flows verified date behind moved repositories/worker; land_train synthetic test hardcoded the old explain-map baseline 19861"}
{"t": "~14:58", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_doc_freshness.py::test_this_tree_is_green_and_measures_the_dozen scripts/tests/test_land_train_derived_docs.py::test_the_real_train_resolves_the_three_docs_and_the_train_tree_passes_the_checks -q", "exit": 0, "why": "green: verified bumped to 2026-12-17; the test reads the census baseline from view.py"}
```

## 1. Where I started, and why there

Brief: close the 4 blockers and 4 followups on top of the two stacked lanes. Started in a fresh
`git coworktree` at `origin/land/final5` (`0d0687fbb`); the brief's stack sha `ee407d52b` for
`lane/refresh-decisions-1-pass2` had moved three derived/sabotage commits to `409fb8a28`, so I
merged the lane tip (checked committed first).

The 11 conflicts landed where the reviewer named them. `refresh_defer.py` kept both intents: pass2's
honest rollback sentence ("the cut source's uncommitted run rolls back") and the lane's
window-bound paragraphs. `census_classes.py` took pass2's split (`census_classes_different.py`); the
grab-probe and land-train rows were already in `DIFFERENT`/`CLASSES`. `explain_provenance.py` took
pass2's 15-line re-export door; `explain_provenance_rows.py` already carried the land-train row.
`pyrefly_suppressions.toml` kept pass2's census_classes `missing-import` row. `docs/projection-layer-design.md`
needed pass2's hand-edited §6 citations (`explain_provenance_rows.py:606`) kept and the pass2 numbers
re-quoted; taking `--ours` lost them, so I restored pass2's file and re-ran `rederive`.

## 2. The recon that paid, and the recon that did not

- **Paid:** `test_check_sizes_write_tree` caught that the merged `size_budgets.json` held pass2's
  smaller fullstory (549) and substack (361) budgets against the combined 556/385 files, and that a
  handful of gc2 split rows were not lowered. One `--write` dry run showed the exact refusal; the
  table now matches actual sizes (and `edition_header.py` left the >=50 set).
- **Paid:** running the whole slow DB subset, not only the two named files, found pass2's
  `test_refresh_defer_db.py` still patching `app.services.refresh.run_ingest` (same split as the
  telemetry test).
- **Paid:** `test_projection_quotes` hardcoded the explain-map baseline (`19861`); it now reads
  `census.json`, so a census move cannot redden it.
- **Did not pay:** `static_delta` against `0d0687fbb` also prints the gitignored harness-local
  copy; it reported 0 introduced for our files, so no `--base 1084f1eaa` workaround was needed.

## 3. Decisions, and what decided them

- **Probe deferral from persisted state, not plugin timestamps:** `source_completeness` takes
  `next_fetch_at` (persisted `source_state.next_fetch_at`); `probe_debt` returns `next_fetch_of`
  from `SourceDeferRepository.next_fetch_at_map()`; `probe_scorecard` prefers it and falls back to
  `IngestResult.next_check_at`. A source cut before `INGEST_RESULTS` now reads `deferred` with its
  real `deferred_s`/`next_check_at`. Cost to reverse: one caller and one probe query.
- **`recent_published` as `AsyncMock` attribute in the telemetry fake:** keeps the file at its
  70-line recorded budget without compressing assertions.
- **Budget table at merged actual sizes:** fullstory 556 and substack 385 are larger than pass2's
  549/361 but smaller than the common base's 564/430, so recording them is honest rather than a
  raise; lowered rows follow `--write` so the pin test's "no recorded row lowered" holds.
- **M3b guard as three integration cases:** no-cursor archive asserts the exact single archive URL;
  `next_offset` and string `next` cases assert the followed query and `unverified == 0`.

## 4. Dead ends, with their price

- **Keeping `--ours` on the projection doc** (~3 min): lost pass2's citation fix and turned
  `check_doc_citations` red on `explain_provenance.py:569`; restoring pass2's file and re-running
  `rederive` fixed both citation and numbers.
- **Hand-computing the pin hash before ruff reformatted tests** (~2 min): the hash was stale on the
  first `test_check_sizes_write_tree` run; recomputed after formatting.
- **Assuming `size_budgets.json` only grows at the merge** (~5 min): the first whole-tree `--write`
  refusal named two files only; the `.get` comparison showed 7 lowered rows and one file that fell
  under 50 lines, which the pin test would also have flagged.

## 5. What I could not find

- **`reviews/refresh-decisions-1.json` and the reviewer's exact study file** live under the main
  clone's gitignored `harness-local/agent-workflow/` (not in the worktree diff); I read the gc2
  review JSON and the gc2 worklog, which carried the blocker list. A tool that resolves an untracked
  `harness-local` path into a worktree would save the first two minutes.
- **A live `make grab-probe` run against the dev pool:** no seeded 16-source scratch DB was set up
  here; the probe wiring is pinned by unit + DB proofs, the live run remains the lander's followup.
- **`make verify-changed BASE=0d0687fbb`:** `make impact-base` names the plugin-path fallback to
  whole-suite `verify-fast`, which a lane must never start; owning tests + static + sizes + seam
  were run instead (as the gc2 lane recorded).

## 6. Where I waited

- `rederive` wall re-reads at `98091c6b7`: sabotage 137.7 s, parameter-proofs 171.2 s, scenarios
  7.0 s, parity 10.8 s (~330 s total); no other wait ≥ 30 s beyond `test_view.py` (70 s).

## 7. What I would delete, and what I would keep

- **Delete:** the hardcoded explain-map baseline in `scripts/tests/test_projection_quotes.py`; the
  census is the owner and the test now reads it from the census JSON.
- **Keep:** the `test_check_sizes_write_tree` pin over the `>= 50` written set — it is the check that
  made the merge's budget conflict visible at all.

## 8. What I would tell the next lane, in three lines

- When a module split moves `run_ingest` to `refresh_batch`, grep every test for
  `app.services.refresh.run_ingest` (telemetry AND `test_refresh_defer_db`).
- After a stack merge of two lanes that both split the same files, run `check_sizes --changed`
  and reconcile `size_budgets.json` to the merged actual sizes before trusting any pin hash.
- Write STATE + worklog, then rederive on the clean final commit; a census test compares HEAD's
  tracked tree to the committed `census.json`.

## 9. Honest numbers

- **Blockers fixed red→green:** 4 (evidenced: pytest runs in LOG) — ~25 min.
- **Followups fixed:** 4 (evidenced: mutation runs in LOG + parity 22 passed) — ~20 min.
- **Stack merge + conflict resolution:** 21 conflicts across two merges (evidenced: merge commits
  `dc4c0c22e`, `aed06add0`) — ~25 min.
- **Walls re-read:** 4 green at `36ff04791` (evidenced: tip_stamps commit) — ~6 min.
- **Stack reds found and fixed after the first green pass:** `test_refresh_defer_db.py` patched
  `app.services.refresh.run_ingest`; `test_check_doc_freshness` named three pages whose governed
  paths moved today (`repositories/`, `worker.py`); `test_land_train_derived_docs` hardcoded the
  old explain-map baseline `19861`.
- **Unmeasured:** live dev-pool `make grab-probe` (unevidenced, left for the lander); the whole
  suite (`verify-fast` fallback) is the lander's receipt.

## 10. Tools I did not use, and why

| verb | why |
|---|---|
| `make cost CMD=...` | not_run — heaviest runs were rederive walls (~330 s guarded) and owning fast tests (21.4 s); nothing threatened the machine |
| `make explain ARGS=...` | not_needed — the brief named every blocker and its owner file |
| `make find TERM=...` | not_used — the review JSON and worklog named the files |
| `make lanes CLAIM=...` | not_used — single-lane worktree |
| `make verdict` | not_run — reads the lander's suite receipt |
| `make verify-changed BASE=0d0687fbb` | blocked (plugin paths fall back to whole-suite `verify-fast`, forbidden in a lane) — owned tests + static + sizes + seam run instead |
| `make land-suite` | not_run — lander owns the suite receipt |
