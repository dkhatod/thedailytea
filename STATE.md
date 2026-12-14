# STATE — `land/queue4`, the fourth landing pass — 2 of 4 landed, 2 BLOCKED on one line budget

Worktree `/tmp/wt-land4` (`git coworktree add`, branch `land/queue4`) from `origin/land/queue3`
@ `2939cb42c` (verified before anything else). The shared checkout was never written to; no OptMem.
`timeout` is not on this host (`perl -e 'alarm N; exec @ARGV'`); `rg` at `/Users/dkat/.pi/agent/bin/rg`.

## Result

| # | branch | commits | outcome | sha |
|---|---|---|---|---|
| 1 | `lane/no-reexport` | 2 | **landed** | `c151ea314` |
| 2 | `lane/lifecycle` | 4 | **landed** + 1 repair commit | `58fa60c02` → `167c016d9` |
| 3 | `lane/upkeep` | 4 | **BLOCKED** (check_sizes: `explain_targets.py` 538 > 537) | — |
| 4 | `lane/claims` | 3 | **BLOCKED** (census guard: 1 unclassified, 3 tests red) | — |

Census `65 make targets · 23 entry · 1 alias · 41 non-gate · 0 unclassified` →
`66 · 23 · 1 · 42 · 0`.

## The next command

`git rev-list --count HEAD..lane/upkeep` on this tip. **Both blocked branches need one
`scripts/explain_targets.py` split, not two rows**: the file is at 525 of a 537 budget, a
classification row is 13 lines, and every remaining branch in the pile adds one target. Split the
table (`lane/census-split`; it held 0 commits when this pass measured) and both land unedited.

## Open question (owner's, not a lander's)

`harness/core/selftest.py:378` hands each row `TDT_VISIBILITY_HOME`; `home.py:29` reads
`VISIBILITY_HOME` (renamed by `lane/knob-rename`, landed `965ad0f4d`). **The rows' private lakes are
empty and the rows write the shared lake** — measured: 6 `/tmp/selftest-*/lake` dirs empty, and
`<shared>/.cache/tdt-visibility/runs/20261214T204413-5ef373c343` created by this pass's
`make selftest` (exit 0, "all green"). Sweep is 3 files: `harness/core/selftest.py`,
`harness/selftest.toml`, `harness/tests/test_selftest.py`. Falsifier for the fix: after it, those
private `lake/` dirs hold a run and the shared `runs/` count does not move.

## The last thing that worked

`make explain` `66 · 23 · 1 · 42 · 0` · `check_sizes --changed 1084f1eaa` 102 files, 0 over budget,
7 over ceiling · `static_delta --base 1084f1eaa` PASS · `pytest harness/tests/test_life.py` 23
passed · `pytest scripts/tests/test_explain_targets.py` 13 passed · `make life` 51 events, cut
`sha256 f4a5177d…` · `make selftest` exit 0.
