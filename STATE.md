# STATE — `land/queue5`, the fifth landing pass (in progress)

Worktree `/tmp/wt-land5` (`git coworktree add`, branch `land/queue5`) from `origin/land/queue4`
@ `d86d33e31` (verified). `/tmp/wt-proof` is another lane's — never touched. Shared checkout
untouched. `timeout` absent (`perl -e 'alarm N; exec @ARGV' N …`); `rg` at `/Users/dkat/.pi/agent/bin/rg`.
Skip OptMem (subagent).

## Census at base (measured, `uv run make explain`)

`66 make targets · 23 with an entry · 1 alias · 42 declared non-gate · 0 unclassified`
(no `DELETION QUEUE` / `NOT YET AUDITED` lines yet — those arrive with the audit restore).

## Result so far

| # | branch | commits | outcome | sha |
|---|---|---|---|---|
| 1 | `lane/census-split` | 1 | **landed** (1 conflict, additive: `life` row follows the table) | see `git log -1` |
| 2 | audit restore (`revert 8818a802f` + handover) | — | pending | — |
| 3 | `lane/upkeep` | 4 | pending | — |
| 4 | `lane/claims` | 3 | pending | — |

## The next command

`git -c rerere.enabled=false revert 8818a802f` in this tree, then
`git apply harness-local/agent-workflow/evidence/census-split/handover.patch`; expected
`make explain` → `64 targets · 24 entries · 1 alias · 39 non-gate · 0 unclassified`,
`DELETION QUEUE (23)`, `NOT YET AUDITED (0)`; `pytest scripts/tests/test_explain_provenance.py` 6 passed.

## Open question

`evidence/audit/TARGETS.md` (restored by the same revert) claims `58 targets` / `queue 18`;
the tree says 64 / 23. Owner's call: update the two tables in the revert commit, or cut its
"census, before and after" section and let `make explain` own the count.

## Last thing that worked

`make explain` 0 unclassified and `pytest scripts/tests/test_explain_targets.py scripts/tests/test_explain.py`
→ 40 passed, on merge 1's resolved tree.
