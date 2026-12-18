# perf-loop-a-stages — work log

**Wall clock:** 2026-12-16T22:20:00-05:00 → 2026-12-16T23:45:00-05:00 (~85 min, derived from commit times)   **Commands:** 40+   **Guarded seconds:** 181.9 s walls refresh (sabotage 147.9 s, scenarios 5.4 s), 629 s `verify-changed` (timed out by the runner's 600 s cap)
**Tip at start:** `8abaa7ce6` (`origin/land/final5`; `lane/telemetry-chain-pass2` merged `--no-ff` at `aac8ffffc`)   **Tip at end:** this worklog's commit (see `git log -1`)   **Files touched:** 24 + 10 new

## LOG

```jsonl
{"t": "2026-12-16T23:37:11-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge --no-ff lane/telemetry-chain-pass2 (onto origin/land/final5)", "exit": 1, "why": "brief: telemetry chain not in final5; 10 derived conflicts resolved, _catalogue.py kept as one owner"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_stages.py harness/tests/test_visibility_report_compose_families.py -q", "exit": 0, "why": "owning tests: 9 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_performance_telemetry.py backend/tests/test_telemetry_ingest.py backend/tests/test_telemetry_source.py backend/tests/test_curated_desk_forms.py backend/tests/test_curated_j5_judge.py backend/tests/test_curated_compose_settle.py -q", "exit": 0, "why": "46 passed (205.98 s)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_reports.py harness/tests/test_visibility_report_stability.py -q", "exit": 0, "why": "118 passed after stability-lake rows + description <=200 chars"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 1, "why": "pre-existing flow->styles red only; new Product-never-imports-telemetry contract green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/concepts.py --write", "exit": 0, "why": "1176 shared from 2636"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write", "exit": 0, "why": "1770 budgets recorded; 0 over budget after splits"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean tree: report page green, walls re-read (sabotage 43/43 green at 2be7687ea)"}
{"t": null, "stamp": "none", "cmd": "make verify-static", "exit": 0, "why": "ruff/pyrefly/sizes/vulture/citations/vocab green"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=aac8ffffc", "exit": 2, "why": "selected 385/826 files; runner 600 s cap killed it at 235/3986 tests (not a test failure)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base aac8ffffc", "exit": 0, "why": "PASS: 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_stages.py backend/tests/test_performance_telemetry.py backend/tests/test_telemetry_ingest.py backend/tests/test_telemetry_source.py harness/tests/test_visibility_report_compose_families.py harness/tests/test_visibility_reports.py harness/tests/test_visibility_report_stability.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "owning set at final code tip: 151 passed in 16.98 s"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "65/66: only red is the stale land-suite receipt (the lander's)"}
```

## 1. Where I started, and why there

The brief named `origin/land/final5` and `lane/telemetry-chain-pass2`; `git merge-base --is-ancestor` said NO,
so I merged it `--no-ff` (`aac8ffffc`) and resolved 10 conflicts: 9 derived (census, §6 doc rows, concepts,
tip stamps, reachable pins, size budgets, suite receipt, check-sizes write pins) taken from HEAD and re-derived
later, plus one real code conflict — both branches had split the reports catalogue (`_catalogue.py` on
`final5`, `empty_notes.py` on telemetry): kept `_catalogue.py` as the one owner and folded the telemetry
notes (`compose-stages`, `TDT_TELEMETRY_DIR` wording) into it. Then read perf-loop-design §1(a)/(c),
the telemetry review and worklog, and the composer call chain (`worker.py::_run_compose` →
`compose.py::_curated` → `curated_compose.compose_plans` → `flow.book.compose` → `arrange.walked`/`settle_winner`).

## 2. The recon that paid, and the recon that did not

- **The size-budget trap paid big**: every file the brief named as an edit target sat at 100 % of its recorded
  budget (`telemetry.py` 365/365, `compose.py` 693/693, `curated_compose.py` 690/690, `worker.py` 559/559,
  `worker_telemetry.py` 53/53, `arrange.py` 338/338, `book.py` 674/674, `product.py` 119/119). `--write` refuses
  a raise (`scripts/check_sizes_guard.py`), so the change needed real splits, not a budget bump. Recon of
  `check_sizes.py`/`check_sizes_write.py`/`check_sizes_guard.py` before editing saved a rejected write.
- `records/studies/data/curated-prune-2026-12-16/summary.txt` — paid: the study's family rows are phase wall
  time including nested compose/axis/judge (`rank_ms = comp_ms + axis_ms + judge_ms`), confirming families are
  nested phases (templates 22.9 s = 48.2 % of compose), not a partition; the report description says so.
- `rg` over `backend/tests/*` for monkeypatch paths (`app.worker._refresh`, `arrange._search_crowned`,
  `flow_book._compose_at`) — paid: re-exported every split symbol in its original module so those patches still
  resolve; `worker.py` could not lose `_run_compose` without breaking `app.worker._refresh` patches, so
  `worker_boot.py` (worker_id/plugins/heartbeat/run_once) was split instead.
- `harness/tests/report_stability_lake.py` — paid: the stability fixture pins that every report sees rows;
  a new report reds `test_the_fixture_gives_every_report_rows_and_real_ties` until the fixture seeds a compose
  job and family spans. Also `test_every_description_is_a_catalogue_row` bounds descriptions at 200 chars.
- `scripts/check_doc_citations.py` — did not pay until ok; after moving `_with_colophon` to `book_furniture.py`
  it named 3 stale citations in `docs/composition-engine.md`, which made `make sabotage` BASELINE RED
  (`doc-citation-symbol`); fixing them made sabotage 43/43 green.
- `make verify-changed` as prescribed — **did not pay**: touching the core composer puts 385 of 826 test files
  in the import closure and the runner's 600 s cap kills the run at 235/3986 tests (single-worker corpus suite).
  Reported, not worked around.

## 3. Decisions, and what decided them

- **Stage vocabulary**: `backend/app/compose_families.py` owns the 8 names + `OnStage`; `telemetry_stages.py` owns
  the closed allow-list the recorder imports. Product code imports neither telemetry nor `telemetry_stages`;
  a pyproject forbidden-import contract (direct imports, `allow_indirect_imports = true` because `app.config`
  reaches `telemetry_kinds`) keeps it out.
- **Seam**: `ComposeService(..., on_stage=...)` → `CuratedComposeService.run(on_stage=...)` → `compose_plans`
  → `book.compose` → `arrange.walked`. `flow/stage_timer.py` has `timed` (context manager, `None` = no clock read)
  and `StageTotals` (sums per family across frames/candidates, emits `on_stage` once per family per job).
  `worker.py` collects into `families` and calls `JobTelemetry.stages(families, outcome)`; on a compose exception
  it emits what completed with `failed`. Time points: facts, editorial_set, arrangements, templates, crowns,
  axes_trials block, settle_winner, and `_with_axis_findings` (critic). Costs ~0 when `on_stage is None`.
- **Report home**: brief said `product.py`; it is 119/119 frozen, so `families.py` owns `compose-families`
  (reads `spans`, not `product_spans`), `n-plus-one` moved to `n_plus_one.py`, and `product.py` stays the
  registry (79 lines). No `usage.py`, no `__init__.py` edit (also frozen at 35/27).
- **Splits**: `worker_boot.py`, `services/compose_result.py` (Composed + evaluation_key), `curated_facts.py`
  (`_left_out`/`_stored`), `arrange_compat.py` (legacy wrappers/aliases, `__all__` re-export), `book_furniture.py`
  (`_cover_claim`/`_edition`/`_with_colophon`), `worker_source_telemetry.py` (SourceSpans base).

## 4. Dead ends, with their price

- Wrote the first `arrange.py` split with an index slice ordered wrongly (`_comparison` precedes
  `_search_crowned`), producing a 357-line corrupted file; rebuilt from `git show HEAD:` in ~2 min.
- Tried `ruff check --select F401,I --fix` on re-export imports: isort split every `as` alias into its own
  statement (14 lines) and F401 fixed away plain re-exports; settled on module `__all__` + plain imports.
- `telemetry.py` one-line import with two aliases was split by isort back to 2 lines, pushing it to 365/364;
  imported the module (`from app import telemetry_stages`) and used qualified names → 364/364.
- Assumed `report_stability_lake` / `compose-families` would pass untouched; the fixture pins forced 3 test-file
  edits (description bound, empty-notes bound, lake rows) — cheap once the red named them.
- `timeout` is not on this machine; used `perl -e 'alarm N; exec @ARGV' uv run …` for every long command.

## 5. What I could not find

- No command tells which sabotage guard is BASELINE RED without running all 43 guards (~100-150 s) and reading
  the row; `scripts/sabotage.py --only NAME` needs the name first. A one-command "run only baseline checks"
  (or naming the failing guard in the last line) would have saved 2 full sabotage runs.
- No cheap way to see a verify-changed selection's slowest files before running it: the selection chose 385
  files incl. 60 s corpus tests with no `--exclude-slow`/estimate; the timeout gave no partial counts.
- The real warm 16-source issue proof was not run: no TEST_DATABASE_URL / 47 s compose budget in this lane;
  proof is the unit seam (`CuratedComposeService.run` over the fast wall fixture collects the 8 names, each once)
  plus the worker seam test. Limit stated in the report.

## 6. Where I waited

- `make sabotage` ~148 s and ~97 s (two runs), `make verify-changed` 629 s until the 600 s cap killed it,
  the 7-test backend set 205.98 s (curated compose settle tests), `make verify-static` ~35 s ×3.
- No waits on another lane or a lock.

## 7. What I would delete, and what I would keep

- **Delete**: the record of "record a grown budget row in size_budgets.json before the next change" in the
  telemetry review followup — `--write` refuses raises by design; the useful instruction is "split".
- **Keep**: `scripts/rederive.py` — on a clean tree it re-reads stale walls itself and caught stale doc
  citations via sabotage; running it after every commit paid three times.
- One deletion I made in code: `worker_telemetry.py`'s per-source callbacks moved out so the job's family rows
  and source rows each have a small owner; `worker.py` re-exports worker_boot names instead of duplicating them.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/check_sizes.py --changed BASE` **before** editing: every target file here was
   frozen at 100 %; plan the split first and keep split symbols re-exported in their old module (tests patch them).
2. After adding a report, seed it in `harness/tests/report_stability_lake.py` and keep its description ≤200 chars;
   after moving a function, run `scripts/check_doc_citations.py` (sabotage's `doc-citation-symbol` goes BASELINE RED).
3. `make verify-changed BASE=aac8ffffc` on a core-composer diff selects 385 files and dies at the 600 s runner
   cap; run the owning set (here 151 passed in 17 s) and report the cap, not a green.

## 9. Honest numbers

- 9 new/owning tests in 0.58 s; the 9-file final owning set 151 passed in 16.98 s (`evidenced`: command exit 0).
- `static_delta --base aac8ffffc`: 0 introduced, 0 pre-existing (`evidenced`).
- `check_sizes --changed aac8ffffc`: 24 changed, 0 over budget, 0 over ceiling (`evidenced`); tree gate 2084 files,
  1770 budgets, 0 over budget, 32 over ceiling (all named debt at base, `evidenced`).
- walls at `2be7687ea`: sabotage 43/43 BITE exit 0, parameter-proofs 17/17, scenarios 49 cases, parity 76 passed
  (`evidenced` in `scripts/tip_stamps.json`); `make tip-audit --require-tip` 65/66, 1 red = stale suite receipt
  at `197a98ec507a` (the lander's `make land-suite`), 0 of 4 walls STALE (`evidenced`).
- `verify-changed` selected 385/826 files and was killed at 600 s after 235/3986 tests (`evidenced` in its run
  receipt `20261217T042453-8de06438ac`); not a test failure, not re-run — `unevidenced` whether it would finish
  green in ~15-20 min.
- Estimated speed cost of the new timing when telemetry is off: 0 clock reads (`timed` returns early); when on,
  ~150 monotonic pairs per compose (~0.05 ms total, `unevidenced` estimate, dominated by compose's 39-47 s).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and studies named the files and symbols; read them directly.
- `make explain` — `not_used`: no gate red needed explaining; size guard rules read from source.
- `make cost` — `not_needed`: every long command was capped with `perl alarm`; no unbounded command.
- `make verdict` — `not_run` as a pass: ran it once, exit 2 UNKNOWN (no suite run recorded at this sha).
- `make lanes` — `not_used`: own worktree, no shared-checkout edits.
- `make land-suite` — `not_run` by the brief (lander's; reported the stale receipt red instead).
- `make verify-fast` — `not_run`: a lane never starts it; used `verify-static` and owned tests instead.
- `make verify-docs` — `not_run`: citations, headings, freshness and concepts were run directly
  (`check_doc_citations.py`, `verify-static`, `concepts.py`).
