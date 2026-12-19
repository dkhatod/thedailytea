Lane `corpus-quality-gate-1-pass2` · branch `lane/corpus-quality-gate-1-pass2` · base `28862f651` · worktree `/tmp/wt-cqg1p2`
Lane start read `harness-local/agent-workflow/briefs/corpus-quality-gate-1-pass2.md`,
`docs/harness/HEAD.md`, the review `reviews/corpus-quality-gate-1.json` and the pass1 worklog;
no OptMem. Closed all 7 followups red-first.

## What landed

1. **Hand-edited receipt reverted (followup 0).** `evidence/suite_green.json` is byte-identical
   to `746ebe584` again (no `corpus_skipped`; `git diff 746ebe584 -- evidence/suite_green.json`
   empty). `suite_green` refuses the floor receipt until the lander re-mints it with
   `make land-suite` on the landed clean tree; no fixture receipt is tracked.
2. **Tree-context red removed (followup 1).** `land_check.suite_green` no longer reds solely
   because `harness-local/corpus/real` exists; a fresh-clone receipt reporting
   `corpus_skipped=197` is accepted in a corpus-present worktree (red-first test changed in
   `test_land_suite_scope.py`). The truth run (`run_suite`) still refuses exit 2 NOT MEASURED
   when it reports corpus skips while the corpus dir exists. Absent-corpus `NOT MEASURED` stays
   loud in `corpus_step` / `run_corpus`.
3. **Merge shape/dedupe (followups 2/3).** `land_rows.py` now owns one lake reader
   `skipped_rows`; `skipped_reasons` (ledger-compatible API) and `corpus_skipped` both derive
   from it. `_summary`/`OBSERVER_NOISE` moved from `land_check.py` to `land_rows.py` (ledger
   shape); `CORPUS_RECEIPT` moved to `land_suite_config.py`; both receipts are excluded by
   `tree_digest`. `harness/scripts.toml` raise `why` carries the merged ceiling note:
   ledger also raises 210->211 and land-79 adds a script; lander reconciles from merged count
   (review measured 213 with land-79, 214 with ledger too), never takes either branch's 211.
   Lander conflict/dedupe instructions: keep one corpus-skip count owner
   (`skip_guard.is_corpus_guard`/regex and `land_rows.skipped_rows`+`skipped_reasons`), drop
   ledger's separate `skip_markers` path spelling, keep both suite receipt fields
   `corpus_skipped` + `obligations`/`hermeticity`, reconcile 9-step floor and every count
   assertion/doc (ours: `eight` in LANDING/testing, `8 of 8` in review/sizes tests; land-79
   adds comments), and re-run sizes/static/derive after resolution. No other branch edited.
4. **Owning test count truth (followup 4).** Brief's 152 was wrong; at `28862f651` the 9
   changed test files were 75 passed in 42.0 s (review), at pass2 tip the same 9 files are
   **80 passed in 36.5 s** (5 new tests added); command is recorded under Proof. STATE and this
   worklog record the exact command/file set.
5. **Corpus receipt tied + reader (followup 5).** `evidence/corpus_quality.json` now records
   `sha`, tree `digest` and `hermeticity` (declared/present/missing/values for
   `harness-local/corpus/real`); `tree_digest` excludes both receipts. `land_rows.corpus_receipt_refusal`
   reads the receipt and `suite_green` consumes it (stale/fieldless reds naming
   `make land-corpus`). `explain_provenance_perf` readers 0->1, so SURFACE_PINS
   `deletion_queue` goes 33->32 (not grown); red-first tests pin receipt sha/digest/hermeticity
   and reader behavior.
6. **Untested truth-run refusal (followup 6).** Added
   `test_land_suite_refuses_corpus_skips_when_the_private_corpus_is_present` (real observed
   run fixture via `_observed_skip_repo` + created `harness-local/corpus/real`) and a corpus
   stage junit env-skip case in `test_land_corpus.py`; both mutation-proved (mutating the
   condition/refusal branch reds them).

## Recon that paid

- Reading the review + local `land/land-79` and `lane/landing-obligation-ledger-1` branches
  showed the exact shared helpers (`_summary`, `skipped_reasons`, receipt fields) to align.
- Moving `_corpus_receipt_refusal` to `land_rows.py` and splitting the two oversized test
  blocks into `test_land_suite_scope.py` kept every file under 700 lines without raising ceilings.

## Recon / paths that did not pay

- Re-running the full 20-file corpus stage was skipped: red-capable by design at this tree and
  the brief keeps its stage shape; acceptance is the named tests + mutation proofs.
- Trying to keep the reader in `land_check.py` blew its 700-line ceiling (703); moving it to
  `land_rows.py` also aligned the ledger merge shape.

## Dead ends, prices, next lane

- Walls refresh during the first rederive recorded sabotage 71/74 (3 BASELINE RED) because
  `evidence/context-map.json` was stale (docs/scripts moved); run `context_map.py --write`
  before the final walls refresh. Earlier stale-stamp reds in `test_wall_signal`/precheck were
  the same cause once context map is current.
- Lander next: re-mint `evidence/suite_green.json` (expected red until then), run
  `make land-corpus` on the repo-context tree, then dedupe the ledger/land-79 merge per above.
- Estimates (evidenced): 9 owning files 36.5 s; static delta PASS; sizes 0 over; red-first
  failures recorded on the same input before each fix; mutation proofs failed before restore.

## Proof (commands run in /tmp/wt-cqg1p2)

- Red-first: suite_green corpus-present test red before branch removal; corpus receipt test
  KeyError 'sha'; digest-exclusion/reader tests AttributeError; shared-reader test missing
  `skipped_reasons` before adding it; fix-6 mutation proofs red before restore.
- Owning 9 test files: `uv run python -m pytest scripts/tests/test_land_corpus.py
  scripts/tests/test_land_check.py scripts/tests/test_land_check_sizes.py
  scripts/tests/test_land_check_review.py scripts/tests/test_land_suite_scope.py
  scripts/tests/test_skip_guard.py scripts/tests/test_check_sizes_write_tree.py
  scripts/tests/test_explain_targets.py scripts/tests/test_script_cli_imports.py -q` →
  80 passed in 36.50 s.
- `uv run python scripts/static_delta.py --base 746ebe584` → PASS new 0 pre-existing 0;
  `uv run python scripts/check_sizes.py --changed 746ebe584 --base 746ebe584` → 18 changed,
  0 over budget, 0 over ceiling; `uv run harness/bin/harness.py check --fail-on-seam --base
  746ebe584` → no seam touches; `uv run python scripts/check_comments.py --changed 746ebe584`
  → 0 unmarked comments added.
- `make log-lint` → 0 red, 0 unknown values. `scripts_inventory --check`/`rederive.py`
  green after context map; walls refreshed at `edd219e83`: sabotage 74/74 (330.7 s),
  parameter-proofs 17/17 (90.4 s), scenarios 49 (11.1 s), context_map --check green.
- `make verify-changed BASE=746ebe584` → green, 52 selected files, 648 passed, 0 failed,
  1 skipped, static 19.8 s + tests 538.9 s = 564.4 s (run `20261219T102550-747dfa4b02`);
  `make tip-audit` → 96/97, 0/4 walls stale, only the lander's suite receipt stale (expected).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every file and the review named every conflict.
- `make explain` — not_used: gate contracts were in HEAD, brief and land_check docstring.
- `make cost` — not_used: owning 9 files 36.5 s, no slow corpus stage run.
- `make verdict` — not_used: static_delta --base 746ebe584 shows 0 introduced reds.
- `make lanes` — not_used: one worktree; no overlapping claim file edited.

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest scripts/tests/test_land_corpus.py scripts/tests/test_land_check.py scripts/tests/test_land_check_sizes.py scripts/tests/test_land_check_review.py scripts/tests/test_land_suite_scope.py scripts/tests/test_skip_guard.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_explain_targets.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "80 passed in 36.50 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 746ebe584", "exit": 0, "why": "PASS new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 746ebe584 --base 746ebe584", "exit": 0, "why": "18 changed 0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 746ebe584", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red 0 unknown values"}
```
