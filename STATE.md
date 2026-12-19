# STATE — lane/corpus-quality-gate-1-pass2 (base 28862f651)

## Done
- Inherited `lane/corpus-quality-gate-1` @ `28862f651`: corpus-quality stage (20 files),
  `skip_guard` predicate, `make land-corpus` / `land_check.py --corpus`, corpus-quality step,
  suite receipt `corpus_skipped`, docs + derived files.
- Pass2 closed all 7 review followups red-first:
  1. `evidence/suite_green.json` reverted to the floor receipt (no `corpus_skipped`; diff to
     `746ebe584` empty); lander must re-mint with `make land-suite` at the landed tree (expected
     red until then).
  2. `suite_green` no longer reds solely for corpus presence; fresh-clone receipt accepted in a
     corpus-present worktree; truth-run `run_suite` still refuses corpus-present skips; absent
     corpus NOT MEASURED stays loud.
  3. Dedupe/alignment: `land_rows.skipped_rows` is the one lake skip reader;
     `skipped_reasons` (ledger API) and `corpus_skipped` derive from it; `_summary`/
     `OBSERVER_NOISE` moved to `land_rows.py`; `CORPUS_RECEIPT` in `land_suite_config.py`;
     `tree_digest` excludes both receipts; scripts.toml raise `why` carries the merged ceiling
     reconciliation note (sum 212; review measured 213 with land-79, 214 with ledger too).
  4. Owning-test truth: at `28862f651` the 9 changed test files = 75 passed / 42.0 s (review);
     at pass2 tip same 9 files = **80 passed / 36.50 s** (5 new tests); exact command in worklog.
  5. `evidence/corpus_quality.json` carries `sha`, tree `digest`, `hermeticity`; reader
     `land_rows.corpus_receipt_refusal` is consumed by `suite_green`; provenance readers 0->1
     and SURFACE_PINS `deletion_queue` 33->32 (no growth).
  6. Added truth-run corpus-present refusal test (real observed run fixture) and corpus stage
     junit env-skip refusal test; mutation-proved.
- Worklog: `evidence/worklogs/lanes/corpus-quality-gate-1-pass2.md`; docs updated
  (`LANDING.md`, `HOWTO-tooling.md`, `testing-and-deployment.md`).

## Proof
- 9 owning test files: `uv run python -m pytest scripts/tests/test_land_corpus.py
  scripts/tests/test_land_check.py scripts/tests/test_land_check_sizes.py
  scripts/tests/test_land_check_review.py scripts/tests/test_land_suite_scope.py
  scripts/tests/test_skip_guard.py scripts/tests/test_check_sizes_write_tree.py
  scripts/tests/test_explain_targets.py scripts/tests/test_script_cli_imports.py -q` →
  80 passed in 36.50 s.
- `static_delta.py --base 746ebe584` PASS (0 new/0 pre-existing); `check_sizes.py --changed
  746ebe584 --base 746ebe584` 18 changed 0 over budget/ceiling; seam no touches;
  `check_comments.py --changed 746ebe584` 0 unmarked; `make log-lint` 0 red.
- `make verify-changed BASE=746ebe584`: green — 52 selected files, 648 passed, 0 failed,
  1 skipped, static 19.8 s + tests 538.9 s = 564.4 s (run `20261219T102550-747dfa4b02`).
- `uv run python scripts/rederive.py`: all pins green; walls refreshed at `edd219e83`:
  sabotage 74/74 (330.7 s), parameter-proofs 17/17 (90.4 s), scenarios 49 (11.1 s),
  `context_map.py --check` green. `make tip-audit`: 96/97, 0/4 walls stale, only the lander's
  suite receipt stale (expected: floor receipt must be re-minted with `make land-suite`).

## Next command
- Lander dedupe: keep one corpus-skip owner (`skip_guard.is_corpus_guard` +
  `land_rows.skipped_rows/skipped_reasons`), keep both receipt fields `corpus_skipped` +
  `obligations`/`hermeticity`, reconcile the 9-step floor and every "eight"/"8 of 8"
  assertion/doc, recompute merged scripts ceiling (not 211), re-derive, then run
  `make land-corpus` + `make land-suite` at the landed clean tree.
