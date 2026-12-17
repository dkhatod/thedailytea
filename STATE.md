# STATE — lane agent-docs-2-trim

Base: `origin/land/final5` @ 0ddc4e9c1; stacked `lane/repo-context-layers-pass3` and
`lane/agent-docs-1`, derived re-derived; worktree `/tmp/wt-ad2`; branch `lane/agent-docs-2-trim`.

## Done so far
- Merged both lanes (conflicts STATE/derived resolved by rederive).
- Task 1: `AGENTS.md` 8,046 -> 4,066 B; `docs/README.md` 10,041 -> 6,135 B; added missing
  task-map rows (change a composition stage, add a source plugin, add a review gate).
  `context_budget --check`: 8 -> 6 violations (L0/L1 gone; L2/L3/always-read/T1-T3 remain).
- Task 4 (followups): `context_map` 2 KB truncation fixture test + `context_budget` L3
  denominator wording ("37 of 91 L3 page(s)").
- Next: concepts ledger -> data file + <= 2 KB index; read-cut offenders; gate fixes; rederive; checks.
