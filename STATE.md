# STATE — lane agent-docs-2-trim-pass2

**Status: complete on branch `lane/agent-docs-2-trim-pass2` (no merge, no push).**
Base: `origin/land/final5` @ `682f0295c` (moved from the lane's original `0ddc4e9c1`); stack:
`lane/agent-docs-2-trim` @ `ad8b10936` merged as `938c37d3d`; derived re-derived on the merged
tree; worktree `/tmp/wt-ad2p2`.
Brief: `harness-local/agent-workflow/briefs/agent-docs-2-trim-pass2.md`.
Review: `harness-local/agent-workflow/reviews/agent-docs-2-trim.json` (0 blockers, 6 followups).

## What pass 2 closed

### The 13 conflicts on `origin/land/final5` @ `682f0295c`
- **4 semantic, resolved as union:**
  - `scripts/concepts.py` — the JSON ledger/index (`scripts/concepts.json`, short
    `docs/concepts.md`) plus final5's `--families-py` usage, docstring and generated-index row;
  - `scripts/rederive_docs.py` — `PATHS` keeps `CONCEPTS_JSON` and adds final5's
    `SIZE_BUDGETS` + `SIZE_PINS_TEST`;
  - `docs/README.md` — lane trim plus final5's review-rubric task wording; **6,142 B / 6,144 B**;
  - `docs/harness/HOWTO-tooling.md` — "Ten pins" and `scripts/concepts.json` path in both blocks.
- **9 derived/train-owned** kept `--ours` then re-derived: `STATE.md`,
  `docs/concepts.md`, `docs/projection-layer-design.md`,
  `evidence/projection/census.json`, `harness/report/report.{md,html}`,
  `scripts/reachable_pins.json`, `scripts/tests/test_script_cli_imports.py`,
  `scripts/tip_stamps.json`. Re-derive could not invent two hand decisions: the stale
  `orphan` rows for `scripts/check_page_contract.py` and `scripts/gen_font_metrics.py`
  (scripts gone at final5) were deleted, and the hand citation in
  `docs/projection-layer-design.md` restored to `scripts/explain_provenance_rows.py:592`.
- **Floor drift fixed around the merge:** 11 over-cut pages final5 added or grew lacked a TL;DR;
  signposted each and shrank `evidence/read-cut-baseline.json` 92 -> 83 via `--write-baseline`
  (it refuses adds/raises); final5's three new curated `CONTEXT.md` files were over L2
  (1,564 / 1,663 / 1,714 B) and were trimmed to 1,528 / 1,508 / 1,535 B, restoring
  `context_budget` violations 6 -> 5 (L3 23 of 92, always-read 13,441 B, T1/T2/T3).

### The review's findings
1. **§10 missing** — added `## 10. Tools I did not use, and why` with one row per kit verb to
   `evidence/worklogs/lanes/agent-docs-2-trim.md`; `worklog_lint` own log has no reds.
2. **Stale numbers corrected** — at `ad8b10936`: `docs/concepts.md` **1,501 B** (was 1,514;
   **1,583 B** at the merged tip with 1,180 shared / 1,500 inline / 2,680 total),
   `docs/testing-visibility.md` **87,609 B** (was 87,611; **88,928 B** at the merged tip),
   tracked markdown **521 / 4,765,450 B** (was 520 / 4,756,618; base **506 / 4,864,716 B**;
   merged-tip scoreboard lives in `evidence/context-budget.json`), owning tests **139** (was 140;
   **167 passed** at the merged tip across the 12 owning/census files including the new guard).
3. **Census STATE guard** — added
   `scripts/tests/test_land_train_derived_docs.py::test_census_consumer_counts_never_count_mutable_state`;
   removing `"STATE.md"` from `evidence/projection/census.py::consumers` fails it
   (`assert 2 == 1`), restoring it passes.
4. **`check_doc_headings` against the pre-trim base** — recorded 31 allow rows in
   `scripts/doc_heading_allows.toml`: 28 moved `docs/concepts.md` headings (27 area rows + the
   retitled limitations section now data in JSON), `STATE.md`'s train-owned heading, the ADR count
   heading 199 -> 200, and TOOLBELT's retitled snapshot section (final5's edit); green against
   both `--base 0ddc4e9c1` (31 decisions honoured) and default `origin/main`.
5. **`concepts.py --check` vs `--worktree`** — left as designed: `tree_source` keeps `HEAD` the
   default so a neighbour's uncommitted edit cannot enter a committed ledger; `--worktree` is the
   uncommitted-tree check and `rederive_docs` passes it post-write. Noted, not aligned.

## Measured at the merged tip
| Item | Value |
|---|---:|
| `AGENTS.md` (L0) | 4,066 / 4,096 B |
| `docs/README.md` (L1) | 6,142 / 6,144 B |
| `docs/concepts.md` (index) | 1,583 B |
| `scripts/concepts.json` (ledger) | 336,405 B |
| `docs/testing-visibility.md` | 88,928 B |
| `context_budget --check` | red by design, 5 violations: L3 23 of 92, always-read 13,441 B, T1/T2/T3 |
| read-cut offenders | 83 pinned (baseline shrunk 92 -> 83) |
| docs_dupes restatements | 76 |
| census universe | 96 |

## Gates and receipts
- Gates green: `context_budget --check-evidence`, `docs_dupes --check`, `check_read_cut --check`,
  `context_map --check`, `concepts --check` (and `--worktree`), `check_doc_citations`,
  `check_doc_headings` (default and `--base 0ddc4e9c1`), `vocab`, `adr_index --check`,
  `harness_docs`, `check_doc_freshness`, `lint-imports` (14 contracts kept, 0 broken).
- Owning tests: **167 passed** in 101.86 s (12 files: the 10 owning files plus
  `test_land_train_derived_docs.py` and `test_projection_census.py`, including the new guard).
- Sizes: `check_sizes.py --changed 682f0295c` — 11 changed files, 0 over budget, 1 over ceiling
  named debt (`evidence/projection/census.py` 778 at recorded budget).
- Static delta: PASS — 0 introduced, 0 pre-existing, 0 fixed; sizes delta 0 (base `682f0295c`).
- Seam: `harness.py check --fail-on-seam --base 682f0295c` passed — executed 4 seam checks
  for touched seam domains composition, curated and schema.
- `verify-changed BASE=682f0295c`: **green** at `0d6351997` — 24 selected test files,
  **309 passed, 1 skipped, 0 failed**; static 15.0 s + tests 328.0 s = 348.9 s (run
  `20261217T233427-7f3a7befec`). The final commit after it changes only `STATE.md` and the two
  context evidence JSONs (no Python, no test, no wall input).
- `rederive.py`: every pin matches, 0 of 4 walls to re-read at the final tip; all four walls
  re-read green at `8b07c7e7b` (sabotage 55/55 BITE, parameter proofs 17/17, scenarios 49
  cases, parity 76 passed).
- `tip-audit --require-tip`: 77/78 checks pass at the final tip, 1 red = the lander's suite
  receipt stale at `219ba1e75cca`, 0 of 4 walls STALE.
- `log-lint`: own log green (repo-wide lint reports 21 pre-existing red logs in other lanes).
- Worklog: `evidence/worklogs/lanes/agent-docs-2-trim.md` (§10 added, numbers corrected,
  pass-2 section appended).
