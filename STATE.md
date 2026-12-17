# STATE — lane agent-docs-2-trim

Base: `origin/land/final5` @ 0ddc4e9c1; stacked `lane/repo-context-layers-pass3` + `lane/agent-docs-1`;
derived re-derived; worktree `/tmp/wt-ad2`; branch `lane/agent-docs-2-trim`.

**Done.**
- `AGENTS.md` 8,046 -> **4,066 B**; `docs/README.md` 10,041 -> **6,132 B** (+ composition stage,
  source plugin, review gate rows); all 8 `CONTEXT.md` <= 1,536 B; `context_budget --check`
  violations 8 -> **5** (L3 31/91, always-read, T1-T3).
- `docs/concepts.md` 180,195 B -> **1,514 B index** + `scripts/concepts.json` (332,180 B);
  concepts.py --write/--check, rederive_docs, census, citations floor 1740 -> 955, tests updated.
- Read-cut: top 3 offenders + implementation plan archived/TL;DR; pinned offenders **101 -> 92**
  (baseline lowered); docs_dupes **77 -> 76** (baseline lowered).
- Followups: context_map 2 KB truncation fixture test; L3 denominator wording.
- Gates green: context_budget --check-evidence, docs_dupes --check, check_read_cut --check,
  context_map --check, concepts --check, check_doc_citations, check_doc_headings, vocab,
  adr_index --check, harness_docs. `context_budget --check` red by design: 5 violations (owner
  acceptance of the floor open). Worklog: `evidence/worklogs/lanes/agent-docs-2-trim.md`.
- Deferred/hot: `docs/testing-visibility.md` queued against by 3 lanes (TL;DR only).
