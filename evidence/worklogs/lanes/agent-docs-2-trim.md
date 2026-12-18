# agent-docs-2-trim — work log

**Tip at start:** origin/land/final5 @ 0ddc4e9c1 (stacked lane/repo-context-layers-pass3 + lane/agent-docs-1)
**Worktree:** /tmp/wt-ad2 · branch `lane/agent-docs-2-trim` · OptMem skipped.

## What changed and the measurements

| Trim | Before | After | Measure |
|---|---:|---:|---|
| `AGENTS.md` (L0) | 8,046 B | **4,066 B** | `wc -c`; <= 4,096 budget |
| `docs/README.md` (L1) | 10,041 B | **6,132 B** | `wc -c`; <= 6,144 budget; +3 task rows (composition stage, source plugin, review gate) |
| `backend/app/core/CONTEXT.md` (L2 worst) | 3,746 B | **1,532 B** | all 8 CONTEXT.md now <= 1,536 B |
| `context_budget --check` violations | 8 after stack (7 recorded floor) | **5** | L3 31 of 91, always-read 13,431, T1/T2/T3; L0/L1/L2 gone |
| `docs/concepts.md` | 180,195 B markdown | **1,501 B index** + `scripts/concepts.json` 332,180 B data | `make concepts --write/--check` |
| Top read-cut: `curated-edition-design.md` | 103,435 B | **71,923 B** (+ TL;DR; §13 32 KB archived) | `check_read_cut` |
| Top read-cut: `composition-engine-gaps.md` | 87,478 B | **72,269 B** (+ TL;DR; GAP-09 16 KB archived) | `check_read_cut` |
| Top read-cut: `testing-visibility.md` | 87,258 B | **87,609 B** (+ TL;DR signpost; live reference, not deleted) | `check_read_cut` |
| Executed plan: `curated-edition-implementation-plan.md` | 62,409 B | **5,786 B** (§§1–10 58 KB archived, headings kept) | `check_read_cut` |
| Read-cut pinned offenders | 101 of 114 | **92 of 114** | baseline lowered via `--write-baseline`; no add/grow |
| docs_dupes restatements | 77 | **76** | baseline lowered |
| Tracked markdown | 506 files / 4,864,716 B | **521 files / 4,765,450 B** | `context_budget` scoreboard |

## Decisions
- **Concepts ledger is data**: `scripts/concepts.json` is the one owner (schema 1, counts + shared
  rows); `docs/concepts.md` is the generated 1.5 KB index. `concepts.py --write/--check` covers
  both; `rederive_docs.PATHS` now owns both; census reads `scripts/concepts.json` and excludes
  mutable `STATE.md` as a consumer (the train's written STATE used to flip the count after
  rederive — caught by `test_land_train_derived_docs.py`).
- **check_doc_citations floor**: moving ~785 `path::symbol` ledger rows out of a swept markdown
  page to JSON lowered the docs/ population 1741 -> 956; floor lowered 1740 -> 955 in the same
  commit, named in the comment (reader_floor.POLICY).
- **Archives keep headings** in the surviving doc (a pointer per heading) so
  `check_doc_headings` stays green without allow rows; the archived files open with `**TL;DR:**`
  so they do not become new read-cut offenders.
- **Context files fit L2** by keeping only pointers/gate-pinned facts per ADR-0196; pass3's
  context-layer gate stays green.
- **Deferred / queued against**: `docs/testing-visibility.md` is touched by 3 queued lanes
  (`selection-record-default`, `selection-shadow-dedupe`, `test-window-receipts`); only the
  TL;DR signpost was added to it (no section moves), and the queue collision is noted. Makefile
  and `docs/harness/HOWTO-tooling.md` are also hot: only the 4 ledger mentions in HOWTO-tooling
  were shortened (a shrink), Makefile was not edited.

## Checks
- Owning tests: 139 passed (test_concepts, test_rederive_docs, test_context_budget,
  test_context_map, test_check_read_cut, test_docs_dupes, test_check_doc_citations,
  test_reader_floor, test_agent_context_layers, test_projection_quotes); 22 passed
  (test_land_train_derived_docs, test_projection_census); test_explain_targets/provenance green
  in batch. Followup tests were written red first: the context_budget L3 denominator test failed
  before the wording change; the context_map truncation fixture pins the 2 KB branch and its
  constant.
- Gates: context_budget --check-evidence green, docs_dupes --check green, check_read_cut --check
  green, context_map --check green, concepts --check green, check_doc_citations green,
  check_doc_headings green, check_doc_freshness unchanged, vocab green, adr_index --check green,
  harness_docs green.
- `context_budget --check` exits 1 by design with 5 remaining violations (L3 31 of 91 L3 pages,
  always-read 13,431 B, T1/T2/T3) — below the 7-violation recorded floor; owner acceptance of the
  floor is still the open question.
- Sizes/static/seam/verify-changed/rederive/tip-audit/log-lint receipts: see final commit and
  STATE.md.

- Final receipts at 016cc30c8: verify-changed BASE=0ddc4e9c1 green (321 passed, 1 skipped, 273.6 s);
  static_delta PASS 0 introduced; sizes 0 over budget (census.py 778 at debt); seam passed;
  tip-audit 69/70 (suite receipt is the lander's); rederive every pin matches, 0/4 walls stale.
- Pre-existing flake reproduced on base 0ddc4e9c1: `test_claim_kit.py::test_a_five_path_claim_
  reads_each_index_once` fails with a cold `.cache/concepts.json` (cached_index rebuild surveys
  twice); warm cache passes.

## LOG

```jsonl
{"t": "~15:45", "stamp": "derived", "why": "lane start", "cmd": "git coworktree add -b lane/agent-docs-2-trim /tmp/wt-ad2 origin/land/final5 + stack both lanes"}
{"t": "~15:52", "stamp": "derived", "cmd": "uv run python scripts/concepts.py --write; context_budget --write; context_map --write; docs_dupes --write-baseline; check_read_cut --write-baseline", "exit": 0, "why": "re-measured base and refreshed derived evidence"}
{"t": "~16:02", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_context_budget.py::test_one_owner_page_over_cut_without_tldr_is_red scripts/tests/test_context_map.py::test_output_over_the_cap_is_truncated_with_a_marker_and_the_cap_holds -q", "exit": 1, "why": "red-first: L3 denominator wording and the 2 KB truncation fixture"}
{"t": "~16:20", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_concepts.py scripts/tests/test_rederive_docs.py scripts/tests/test_context_budget.py scripts/tests/test_context_map.py scripts/tests/test_check_read_cut.py scripts/tests/test_docs_dupes.py scripts/tests/test_check_doc_citations.py scripts/tests/test_reader_floor.py scripts/tests/test_agent_context_layers.py scripts/tests/test_projection_quotes.py -q", "exit": 0, "why": "139 passed"}
{"t": "~16:31", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_train_derived_docs.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "22 passed after excluding mutable STATE.md from census consumers"}
{"t": "~16:44", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 0ddc4e9c1; uv run python scripts/static_delta.py --base 0ddc4e9c1; uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "sizes 0 over budget; static PASS; seam passed (3 checks)"}
{"t": "~16:48", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (background) + gates", "exit": 0, "why": "final derived pins and wall refresh; receipts in STATE"}
```

## Pass 2 — re-merged onto the moved floor `682f0295c`

- Merge of `origin/land/final5` @ `682f0295c` into this lane had 13 conflicts: 4 semantic
  resolved as union (`scripts/concepts.py` keeps the JSON ledger/index and final5's
  `--families-py`; `scripts/rederive_docs.py` `PATHS` keeps `scripts/concepts.json` plus
  `SIZE_BUDGETS`/`SIZE_PINS_TEST`; `docs/README.md` keeps final5's review-rubric task wording
  at 6,142/6,144 B; `docs/harness/HOWTO-tooling.md` keeps "Ten pins" and the
  `scripts/concepts.json` path); 9 derived/train-owned conflicts resolved `--ours` and
  re-derived (the two orphan rows for scripts gone at final5 were deleted by hand, not invented).
- Review followups: §10 block added; stale numbers corrected (`docs/concepts.md` 1,501 B,
  `docs/testing-visibility.md` 87,609 B, tracked markdown 521 / 4,765,450 B, base 506 /
  4,864,716 B, owning tests 139); census STATE-exclusion guard added
  (`test_census_consumer_counts_never_count_mutable_state`); `check_doc_headings` allow rows
  recorded for the 28 moved `docs/concepts.md` headings, `STATE.md`, the ADR count 199 -> 200
  and TOOLBELT's retitled snapshot section (green against pre-trim base `0ddc4e9c1` and default
  `origin/main`); plain `--check` stays `HEAD` by the `tree_source` design (a neighbour's
  uncommitted edit must not enter a committed ledger), so `--worktree` remains the
  uncommitted-tree check and `rederive_docs` passes it post-write.
- Read-cut ratchet after the floor moved: 11 over-cut final5 pages lacked a TL;DR (2 new >8 KB
  pages and 9 pages grown past their recorded bytes); added `**TL;DR:**` signposts to each and
  shrank `evidence/read-cut-baseline.json` 92 -> 83 via `--write-baseline` (it refuses adds
  and raises); the `scripts/explain_provenance_rows.py:592` citation was restored in
  `docs/projection-layer-design.md` (final5's hand fix was lost to the derived `--ours`
  resolution).
- L2 after the floor moved: final5's three new `backend/app/curated/{contracts,facts,flow}/CONTEXT.md`
  were 1564 / 1663 / 1714 B, over the 1,536 B budget; trimmed to 1528 / 1508 / 1535 B (pointers
  kept), restoring context_budget violations 6 -> 5.

## Pass 3 — merged onto the moved floor `d07086b32`

- **7 merge conflicts:** 1 semantic — the floor split the view rows out of
  `evidence/projection/census_classes.py` into `census_classes_views.py` (+ `_different.py`,
  `_perf.py`), so the lane's one-line ledger string moved to `census_classes_views.py:13`
  (`docs/concepts.md ledger` -> `scripts/concepts.json ledger`); 6 derived/train-owned
  (`docs/concepts.md`, `docs/projection-layer-design.md`, `evidence/projection/census.json`,
  `harness/report/report.{md,html}`, `scripts/tip_stamps.json`) resolved `--ours` and
  re-derived. After rederive: census universe **100**, `EXPECTED` **190**, reachable live
  **338** / manual 9 / one-shot 1 / orphan **0**, concepts and quotes green.
- **Inherited floor read-cut reds (confirmed red at `d07086b32` itself):** baseline pinned
  **101** with `docs/development-setup.md` 24,960 -> 25,220 B and
  `docs/testing-and-deployment.md` 16,926 -> 17,417 B, and new `docs/harness/PERF.md`
  12,310 B with no TL;DR. Added `**TL;DR:**` signposts to all three (content kept), then
  `check_read_cut --write-baseline` shrank the baseline **83 -> 81** (lower only); `--check`
  green (81 pinned offenders of 117 over 8,192 B in 353 in scope).
- **Two more inherited floor reds:** `lint-imports` was red at `d07086b32` (stale
  `app.curated.fanout -> app.config` ignore rows for a module absent since the split ->
  `No matches for ignored import`); removed the three rows + comment, now **15 contracts
  kept, 0 broken**. The vulture @60 ratchet was red at `d07086b32` (10 new findings, 6 removed
  stale rows); whitelisted 9 proven false positives (route handler, two pydantic validators, a
  schema field, five test/probe-facing functions) and deleted unused `source_state.STATES`;
  green, **453 current findings, 0 new, 6 removed** vs 459 baseline rows.
- **Merged-tip quote + headings:** `docs/projection-layer-design.md`'s hand wall-input line
  quote restored `654 -> 662` (merged `harness/selftest.toml` line 662). Allow rows updated
  (ADR why 200 -> 203 at the tip; 2 projection counts 88 -> 92 and 38 -> 42; 5 `STATE.md`
  headings + `backend/app/core/CONTEXT.md`'s trimmed heading); `check_doc_headings` green
  against default, `--base 0ddc4e9c1` (33 decisions) and `--base d07086b32` (34 decisions).
- **Context evidence + walls:** `context_budget --write` + `context_map --write` refreshed
  (always-read 13,441 B, 5 violations by design; map 571 docs). Four walls re-read green at the
  tip (sabotage 59/59, parameter proofs 17/17, scenarios 49, parity 76); `rederive.py` clean,
  **0/4 walls STALE**.
- **Receipts:** owning 12-file tests **167 passed in 83.43 s**; `verify-changed BASE=d07086b32`
  static green (12.2 s) with whole-suite fallback (no static importer for
  `backend/vulture_whitelist.py`) killed by memguard exit 2 (run
  `20261218T012852-bf68579a29`), so owning + static delta PASS; sizes 13 changed / 0 over
  budget / 1 named debt; seam 4 checks passed; `tip-audit --require-tip` **83/84** (sole red =
  lander suite receipt, 0/4 walls STALE); log-lint own green.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named every path and the concepts ledger was regenerated
  by `scripts/concepts.py --write` rather than searched.
- `make explain` — `not_used`: the owning scripts and the census named the consumers directly.
- `make cost` — `not_run`: no heavy command was chosen; `verify-changed` reports its own
  duration.
- `make verdict` — `not_needed`: this lane merges and pushes nothing; a merge decision is the
  lander's.
- `make lanes` — `not_used`: one lane in its own worktree; hot-file notes came from the log and
  the trial merge.

