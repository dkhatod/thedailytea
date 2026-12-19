# STATE — lane/corpus-quality-gate-1

## Done
- `985a14d2f`: red-first tests (`scripts/tests/test_land_corpus.py` plus suite receipt / skip_guard /
  scope / step-count assertions).
- `ca6b35ab7` + derived commits: `corpus_skipped` in `evidence/suite_green.json` (predicate
  `skip_guard.is_corpus_guard`, lake count `land_rows.corpus_skipped`, printed line, `suite_green`
  refusal for missing integer / corpus-present corpus skips), `land_suite_config.CORPUS_DIR` +
  `CORPUS_QUALITY_FILES` (20 files) + `corpus_argv`, new `scripts/land_corpus.py` stage
  (`--corpus` / `make land-corpus`: absent exit 2 NOT MEASURED; present runs 20, reds on red,
  writes `evidence/corpus_quality.json` only green), `run_checks` eight-step delegation with loud
  NOT MEASURED exit 0 when absent, docs (`LANDING.md`, `HOWTO-tooling.md`,
  `testing-and-deployment.md`), scripts register + ceiling 210 -> 211.
- `396d630aa` + later: `land-corpus` classified non-gate (`SURFACE_PINS` 118), sabotage
  `context-map-check` anchor moved to `verified: 2026-12-19`, comment/size/lint fixes.
- Receipt backfill: `evidence/suite_green.json` `corpus_skipped: 197` measured from absent-corpus
  runs (78 guard files 157 + 16 backend + 2 edition 3 + 11 hardcoded files in corpus-free archive
  38 − 1 overlap).
- Honest red state: at `746ebe584` with corpus the audit measured 35 assertion reds (6 A / 20 B /
  9 C) and two slow files (`test_curated_video_credit` 220.7 s, `test_curated_rhythm_corpus_order`
  334.1 s; stage timeout 1800 s). Corpus stage lands red-capable; no test weakened.

## Proof
- Owning tests: `uv run python -m pytest scripts/tests/test_land_corpus.py
  scripts/tests/test_land_check.py scripts/tests/test_land_check_sizes.py
  scripts/tests/test_land_check_review.py scripts/tests/test_land_suite_scope.py
  scripts/tests/test_skip_guard.py -q` → 57 passed.
- `scripts/scripts_inventory.py --check` green; `check_comments.py --changed 746ebe584` 0 unmarked;
  `check_sizes.py --changed 746ebe584 --base 746ebe584` 0 over budget/ceiling;
  `static_delta.py --base 746ebe584` PASS new 0 pre-existing 0; seam exit 0.
- `make verify-changed BASE=746ebe584`: green — 52 selected files, 643 passed, 0 failed,
  1 skipped, 613.4 s (run 20261219T085548-fd2f785924); `make log-lint`: 0 red; `make tip-audit`:
  96/97, only the lander's suite receipt stale, 0/4 walls stale at 6042ca58f.
- `uv run python scripts/static_delta.py --base 746ebe584`: ruff/format/pyrefly/sizes 0
  introduced, 0 pre-existing; `uv run harness/bin/harness.py check --fail-on-seam --base
  746ebe584`: no seam touches; walls refreshed at dc218d493 (sabotage 74/74 green,
  parameter-proofs 17/17, scenarios 49, parity 77 passed).

## Next command
- Land the lane (no push/merge here). Lander runs `make land-corpus` on the repo-context tree,
  `make walls-refresh` after final docs, `uv run python scripts/context_map.py --write`, then
  `make land-check BASE=<tip>` and refreshes the suite receipt on a clean corpus-free tree.

## Open finding
- Full 20-file corpus run not re-timed here (audit numbers cited; two slow files above); the
  corpus-present stage is demonstrated red on a real deliberately-red test in
  `scripts/tests/test_land_corpus.py`.
