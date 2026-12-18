# STATE — lane floor-reds-2

**Status: complete on branch `lane/floor-reds-2` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b.
Worktree: /tmp/wt-fr2.
Brief: harness-local/agent-workflow/briefs/floor-reds-2.md.

## Red closed
- At 9c079cb3b `scripts/context_budget.py --check` was red 1: T3 47,780 B > accepted floor
  47,397 B. Cause: agent-docs-2-trim-pass3 added a 383 B `**TL;DR:**` to
  docs/testing-and-deployment.md (the only T3 minimal doc that changed since dc03238a2).
- Fix: docs/testing-and-deployment.md trimmed by exactly 383 B (TL;DR 383 -> 280 B; 14 prose
  clauses tightened, all facts/commands/paths kept). T3 = 47,397 B, baseline untouched.
- Evidence refreshed: `scripts/context_budget.py --write` -> evidence/context-budget.json.

## Checks at the final tree
- `context_budget.py --check`: green — at the recorded floor, 5 accepted of 5 pinned; 0 new,
  0 grown; always-read 13,441 B. `--check-evidence`: green. `context_map.py --check`: green.
- Owning tests: `test_context_budget.py`, `test_agent_context_layers.py`,
  `test_context_map.py` 49 passed in 10.01 s.
- Doc gates: `check_doc_citations`, `check_doc_headings`, `check_doc_freshness`, `vocab`,
  `adr_index --check`, `harness_docs` all exit 0. `check_read_cut --check` red 5 findings,
  all pre-existing at 9c079cb3b and not docs/testing-and-deployment.md.
- `make verify-static-changed BASE=9c079cb3b` green; `make check-sizes` 2,235 files / 1,671
  budgets / 0 over budget; `static_delta --base 9c079cb3b` PASS; seam check exit 0 (no seam
  touches); `rederive.py` clean at the final commit (0 of 4 walls to re-read).
- `tip-audit --require-tip` red only on the lander's stale `evidence/suite_green.json` receipt;
  `make log-lint` own worklog green. No verify-fast/verify-full/land-suite run.

## Next command
- Lander: merge `lane/floor-reds-2`; optionally run `context_budget.py --write-baseline` to
  lower L3 24 -> 21 (pre-existing improvement, not T3; baseline left untouched here), then
  refresh `evidence/context-budget.json` and `evidence/context-map.json`.

## Last thing that worked
- `context_budget.py --check` green at 47,397 B; rederive clean at the final commit.
