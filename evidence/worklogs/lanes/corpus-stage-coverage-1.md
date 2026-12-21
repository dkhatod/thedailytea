Lane `corpus-stage-coverage-1` · branch `lane/corpus-stage-coverage-1` · base `2b8bd7be0` · worktree `/private/tmp/wt-corpusstage`

Reframe + Ambition. The corpus-quality stage claimed to own real-material acceptance while
naming 20 of the corpus-referencing files and returning `""` when `evidence/corpus_quality.json`
was absent, so a real-material regression could hide in an unlisted file and a missing receipt
could never fail a gate. Altitude: one fail-closed coverage definition over every
corpus-referencing test file and a receipt refusal that fires wherever the corpus exists.
Depth: AST-derived scanner as independent oracle over the explicit selection, red-first tests for
both blind spots, wall measured and flagged above 600 s. Range: release-engineer provenance and
adversarial test-tier audit.

## What landed

- `scripts/land_suite_config.py`: `CORPUS_QUALITY_FILES` widened from 20 audited files to all
  **109** corpus-referencing test files (568 corpus-reference sites; 0 gaps; covers the scout's
  79 guard markers and the named excluded files `covers`, `cover_promise`, `desk_paper_truth`,
  `compose_settle`, `corpus_env_parameter`, `coverage_followups`). Added
  `corpus_reference_sites(root)` (AST oracle: corpus names/APIs, imports, corpus path/env/skip
  strings outside docstrings; `rglob("test_*.py")`) and `corpus_coverage_gaps(root)`.
- `scripts/land_corpus.py`: `_measure` refuses **NOT MEASURED** (exit 2) before running pytest
  when `corpus_coverage_gaps` is non-empty, so an unlisted corpus-guarded file cannot hide;
  `wall_flag(seconds)` flags runs over 600 s and the receipt/detail record `wall_flag` and
  `wall_budget_s`. Never drops or skips a test.
- `scripts/land_rows.py`: `corpus_receipt_refusal` now refuses missing `evidence/corpus_quality.json`
  with **NOT MEASURED** when `harness-local/corpus/real` exists (absent corpus still permits a
  fresh-clone receipt); invalid/unreadable/fieldless/stale receipts carry NOT MEASURED too.
- Regression tests: new `scripts/tests/test_corpus_stage_coverage.py` (coverage equality and
  marker count, unlisted synthetic guard fails closed without running pytest, missing receipt
  refuses with corpus present / allowed absent, invalid receipts, wall flag 600 s boundary and
  receipt field); existing `scripts/tests/test_land_suite_scope.py` corpus-list test updated to
  the full scanner set and its corpus-present acceptance test now proves the missing-receipt RED.
- Docs: `docs/harness/LANDING.md`, `docs/harness/HOWTO-tooling.md`, Makefile comment,
  `scripts/explain_non_gates_lane.py`, `scripts/land_corpus.py` / `test_land_corpus.py`
  docstrings updated to the new guarantee and receipt fields.

## Root cause (visibility-harness)

The scout measured 49 corpus-referencing files / 79 guard markers but the stage pinned a
19 Dec audit slice of 20 files and treated a missing acceptance receipt as success. Root cause:
selection and receipt presence had no independent coverage oracle; fixed with the AST scanner +
NOT MEASURED gap refusal and presence-aware receipt refusal. Exact evidence: scout brief
`corpus-stage-coverage-1.md`; red-first test output below; `corpus_coverage_gaps()` 0 after
widening (109 files, 568 sites).

## Perf / wall

- Attempt 1 (98-file list, before final 11 additions): `land_check.py --corpus` at 23:25 UTC
  ran 8 m 40 s (520 s) with two xdist workers still inside `test_curated_rhythm.py` and
  `test_curated_dev_review_corpus.py`; stopped to bound the check.
- Attempt 2 (final 109-file list): `land_check.py --corpus` ran 14 m 41 s (881 s) and was still
  running on two workers when stopped; the 11 added files are mostly synthetic/fast. No receipt
  written; the known live red `test_curated_desk_paper_truth.py` (owned by
  `corpus-acceptance-fix-1`) is in the widened set. Wall >600 s, so the 600 s flag is required;
  stage cap 1800 s unchanged. Full stage completion not claimed (limit below).

## Coordination / overlap

- `receipt-scope-fix-1` (1706a1ea): replied disjoint — only `SUITE_PATHS`/scope docstrings and
  their tests; I did not edit `SUITE_PATHS`/`scope_covers`. My `test_land_suite_scope.py` edits
  are limited to the corpus-list test and the missing-corpus-receipt test.
- `stack-dx-prep-1`: replied no overlap, not integrating `36f2416cc`, does not touch landing config.
- `corpus-acceptance-fix-1` (419bc35f): messaged receipt schema and files; no reply before finish;
  my receipt changes accept its existing schema and I did not create or commit the receipt.
- `scripts/land_suite_config.py`/`scripts/land_rows.py` diffs kept to corpus selection/coverage,
  wall flag and receipt refusal.

## Proof (commands run in /private/tmp/wt-corpusstage)

- RED: `PYTHONDONTWRITEBYTECODE=1 /private/tmp/wt-land79/.venv/bin/python -B -m pytest
  scripts/tests/test_corpus_stage_coverage.py -q -p no:randomly --timeout=0` → exit 1
  (8 failed, 1 error, 1 passed: missing receipt returned `""`, coverage helpers absent).
- GREEN: same command → exit 0, 10 passed (2.12 s).
- Focused: `pytest scripts/tests/test_corpus_stage_coverage.py scripts/tests/test_land_corpus.py
  scripts/tests/test_land_suite_scope.py scripts/tests/test_land_check.py
  scripts/tests/test_skip_guard.py scripts/tests/test_landing_obligations.py -q -p no:randomly
  --timeout=0` → exit 0, 82 passed (26.94 s); plus `test_land_suite_selection.py`
  `test_land_check_{red,review,sizes,workers}.py` `test_land_floor.py` → exit 0, 40 passed
  (15.68 s).
- `scripts/check_sizes.py --changed 2b8bd7be0 --base 2b8bd7be0` → exit 0 (7 changed files, 0
  over budget/ceiling); `scripts/check_comments.py --changed 2b8bd7be0` → exit 0 (0 unmarked);
  `check_doc_headings/citations/freshness` exit 0; ruff check/format exit 0.
- `make verify-static-changed BASE=2b8bd7be0` → exit 2 only at `context-map: STALE` (expected
  pre-write); tool inventory/explain 20 passed, pyrefly 0 errors, repo tests, ruff, sizes and
  comments green; context-map written last through lane-finish.
- `scripts/context_map.py --check` before write → exit 1 STALE; written last after tracked edits.

## Cleanup

Removed partial `.cache/land_corpus_junit.xml`; no `evidence/corpus_quality.json` written or
committed; no push/merge; scratch worktree kept for review.

## Limits / friction

- Full 109-file `land-corpus` did not complete within the bounded measurement (881 s, 2 xdist
  workers under shared load); wall is a lower bound, not a green receipt. `corpus-acceptance-fix-1`
  owns the live `desk_paper_truth` red and the receipt commit.
- No full suite, no browser/keyboard; static_delta/seam not run beyond lane-finish's
  verify-static-changed.
- Friction: widening the corpus stage to every corpus-referencing file makes it exceed 600 s on
  two shared workers, so `make land-corpus` now flags but still needs a solo/4-worker run or a
  heavy/light split to finish inside the 1800 s cap reliably.

## 10. Tools I did not use, and why

- `make verify-fast` — not_used: brief excludes the full suite; focused scripts tests and lane-finish static used.
- `make verify-full` — not_used: brief forbids heavy/full suite beyond bounded stage check.
- `make land-corpus` — not_used: ran `scripts/land_check.py --corpus` directly (same stage) and stopped at >600 s; no receipt.
- `make verdict` — not_used: lane is not integrated and has no suite receipt at tip; lander owns integration.
- `make find` / `make explain` / `make cost` — not_used: read owning scripts and tests directly; no DX build.

## LOG

```jsonl
{"t": "23:10Z", "stamp": "observed", "why": "lane start"}
{"t": "23:12Z", "stamp": "observed", "cmd": "pytest scripts/tests/test_corpus_stage_coverage.py -q -p no:randomly --timeout=0", "exit": 1, "why": "red: 8 failed, 1 error, 1 passed before implementation"}
{"t": "23:14Z", "stamp": "observed", "cmd": "pytest scripts/tests/test_corpus_stage_coverage.py -q -p no:randomly --timeout=0", "exit": 0, "why": "green: 10 passed after widening and fail-closed receipt refusal"}
{"t": "23:18Z", "stamp": "observed", "cmd": "pytest focused land/corpus scripts tests", "exit": 0, "why": "82 passed + 40 passed focused suites"}
{"t": "23:25Z", "stamp": "observed", "cmd": "land_check.py --corpus (98-file attempt)", "exit": null, "why": "stopped at 8m40s with 2 workers still in heavy files; wall >520s"}
{"t": "23:36Z", "stamp": "observed", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 2, "why": "only context-map STALE before last write; pyrefly/ruff/sizes/comments green"}
{"t": "23:41Z", "stamp": "observed", "cmd": "land_check.py --corpus (109-file final list)", "exit": null, "why": "stopped at 14m41s (881s) still running; wall >600s flag required, no receipt"}
{"t": "23:42Z", "stamp": "observed", "cmd": "check_sizes --changed + check_comments --changed", "exit": 0, "why": "0 over budget/ceiling, 0 unmarked comments"}
```
