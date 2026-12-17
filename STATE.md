# STATE — lane agent-docs-1 (additive context/docs instruments)

Base = `origin/land/final5` @ `34d5c55b4557df52eb4b817b006cf636f2eb0067`; worktree `/tmp/wt-ad1`;
branch `lane/agent-docs-1`; worklog `evidence/worklogs/lanes/agent-docs-1.md`.

## Measured at base (re-measured, the scout's tree was stale)

- Tracked markdown: **504 files / 4,837,214 B** (scout: 385 / 3,668,326 at `2ef5242db`).
- `AGENTS.md` **8,046 B** (scout 7,383), `docs/README.md` **10,041 B** (scout 8,955); no `CONTEXT.md`
  on this tip (0, the 8 live on unlanded `lane/repo-context-layers-pass3`).
- Always-read stack = 8,046 + 10,041 + 1,533 (`backend/AGENTS.md`) + 1,700 (`frontend/AGENTS.md`) =
  **21,320 B** (~5,330 tok at bytes/4) vs the 8,192 B line = **2.6×** (scout 19,571 B).
- Read cut: scope 345 pages (`docs/**/*.md` + every `AGENTS.md` + root README/CONTRIBUTING/SECURITY);
  **114 > 8 KB, 13 have a TL;DR in the first 20 lines, 101 offenders** (scout 132/124 of 385).
- Orphans (0 inbound tracked-doc markdown links): **361 / 504** (2,871,006 B); `docs/adr/README.md`
  0 markdown links; **167 ADR orphans** of 234 ADR docs.
- Freshness: **14 verified, 490 unverified** (scout 12/373).
- Duplicate rules (scope: tracked `*.md` minus `docs/adr/`, `docs/archive/`, `evidence/`, owner):
  152 docs, avg **9.9** restatements/rule (scout 10.9); verify-fast 18, 404 16, append-only 14.
- Shingle 5-gram overlap (tracked md minus `docs/archive/`, `evidence/`): **2.2 %** shared (match).
- The two red gates the scout named are **green** at this base: `harness_docs.py` exit 0 (26 old
  paths, 14 under 8 KB, 12 over with TL;DR), `concepts.py --check` exit 0 (ledger matches).

## Next command

Write the four red test files (`scripts/tests/test_context_budget.py`, `test_docs_dupes.py`,
`test_check_read_cut.py`, `test_context_map.py`), run them red, commit; then implement the four
scripts and generate `evidence/context-budget.json`, `evidence/read-cut-baseline.json`,
`evidence/context-map.json`.
