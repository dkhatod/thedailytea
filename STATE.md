# STATE — land/queue6 (the sixth landing pass)

**Where this pass ends:** `land/queue6`, cut from `origin/land/queue5` @ `6de507b4a`. **Two landings,
one revert.** The census did not move, because neither landing adds a `make` target:
`67 make targets · 24 with an entry · 1 alias · 42 declared non-gate · 0 unclassified`,
`DELETION QUEUE (26)`, `NOT YET AUDITED (0)`.

| # | what | sha | commits |
|---|---|---|---|
| 1 | `lane/tables-verify` — the tables family, one decision | `f8951810b` | 29 |
| 2 | `lane/claims-gate` — a brief that cannot say what it predicts fails lint | `88a9ef985` | 4 |
| — | `docs(concepts)` — regenerated after the claims merge | `1d3d8af9d` | 1 |
| 3 | `lane/cap-derive` — **landed, failed two gates, reverted** | `696eee6dc` → `1b3fc8fbb` | 2 |

## The family decision (made first)

`lane/tables-split` (21) ⊂ `lane/tables-shape-b` (27) ⊂ `lane/tables-verify` (29).
`git diff --name-status lane/tables-shape-b lane/tables-verify` → **`M STATE.md`** alone.
`git cherry -v lane/tables-verify lane/tables-split` → **empty**. Landed the superset; the other two
are `DROP (subsumed)`.

## Why cap-derive was reverted

`make explain` was green; `check_sizes --changed 1084f1eaa` said **2 over budget** and
`static_delta --base 1084f1eaa` said **FAIL — 2 introduced**, both naming the same two files:

```
backend/tests/test_curated_opener.py   445 lines, budget 421   (+24, 421 at 1084f1eaa and at 6de507b4a)
backend/tests/test_curated_spine.py    424 lines, budget 411   (+13, 411 at 1084f1eaa and at 6de507b4a)
```

The branch touched no `size_budgets.json`, so the growth is unrecorded. Reverted `-m 1` rather than
fixed forward (a budget is a design ceiling, and a lander that writes one is guessing). **One-line
brief for the creator:** add the two `chore(sizes): accept …` rows `421 -> 445` and `411 -> 424` with
the reason, in the same range as the code, and re-cut — the feature itself was not the problem.

## What is still unlanded

`lane/impact-gate` (12, 8 weeks of drift — rebase first), `lane/facts-preempt` (9),
`lane/gate-refusal` (5) and `lane/deadends` (5, same base — they will contend), `lane/flake-guard` (5),
`lane/cap-derive` (2, blocked on the two budget rows above).
**`lane/no-reexport` must NOT be re-landed**: its content shipped as `c151ea314`, its tip is not an
ancestor, and a merge duplicates history.

## Next command

`git merge --no-ff lane/impact-gate` — but rebase it first (merge-base `27c2b20dc`, twelve commits
behind a base that has moved three queues since).
