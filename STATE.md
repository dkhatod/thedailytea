# STATE — lane agent-docs-2-trim

Base: `origin/land/final5` @ 0ddc4e9c1; stacked `lane/repo-context-layers-pass3` + `lane/agent-docs-1`;
derived re-derived on every step; worktree `/tmp/wt-ad2`; branch `lane/agent-docs-2-trim`.

**Done.**
- `AGENTS.md` 8,046 -> **4,066 B**; `docs/README.md` 10,041 -> **6,132 B** (+ composition stage,
  source plugin, review gate rows); all 8 `CONTEXT.md` <= 1,532 B; `context_budget --check`
  violations **8 -> 5** (L3 31 of 91 L3 pages, always-read 13,431 B, T1/T2/T3). The 5 are the
  remaining recorded floor below agent-docs-1's 7; owner acceptance is still open.
- `docs/concepts.md` 180,195 B -> **1,514 B index** + `scripts/concepts.json` (332,180 B);
  `concepts.py --write/--check` covers both; `rederive_docs.PATHS` owns both; census reads
  `scripts/concepts.json` and ignores mutable `STATE.md`; citations floor 1740 -> 955 (785 rows
  left the swept markdown, named in `check_doc_citations.py`).
- Read-cut: design §13, GAP-09, plan §§1-10 archived; TL;DR signposts on the top three and
  `decisions.md`/`projection-layer-design.md`; pinned offenders **101 -> 92** (baseline
  lowered via `--write-baseline`); `docs_dupes` **77 -> 76** (baseline lowered).
- Followups: context_map 2 KB truncation fixture test (constant mutation red); L3 denominator
  wording ("31 of 91 L3 page(s)").
- Gates green: context_budget --check-evidence, docs_dupes --check, check_read_cut --check,
  context_map --check, concepts --check, check_doc_citations, check_doc_headings,
  check_doc_freshness, vocab, adr_index --check, harness_docs, rederive (every pin matches at the
  final commit, 0 of 4 walls stale). `context_budget --check` red by design: 5 violations.
- Checks: verify-changed BASE=0ddc4e9c1 green (24 selected test files, 321 passed, 1 skipped,
  static 8.1 s + tests 262.1 s = 273.6 s); sizes 18 changed files, 0 over budget (1 over ceiling
  named debt: `evidence/projection/census.py` 778 at its recorded budget); `static_delta --base
  0ddc4e9c1` PASS 0 introduced; seam gate passed (3 checks, composition + schema);
  `tip-audit --require-tip` 69/70 (the one red is the lander's suite receipt, as briefed);
  `log-lint` own worklog green.
- Pre-existing note: `test_claim_kit.py::test_a_five_path_claim_reads_each_index_once` fails on
  a cold `.cache/concepts.json` at 0ddc4e9c1 too (reproduced on the base); warm cache passes.
- Deferred/hot: `docs/testing-visibility.md` is queued against by 3 lanes
  (`selection-record-default`, `selection-shadow-dedupe`, `test-window-receipts`) — only the
  TL;DR signpost was added, no section moves; Makefile not edited.
- Worklog: `evidence/worklogs/lanes/agent-docs-2-trim.md`; study §12 + data under
  `records/studies/data/agent-docs-2/` (shared workspace).
