# STATE — `land/queue3`, the third landing pass — COMPLETE

Worktree `/tmp/wt-land3` (`git coworktree add`, branch `land/queue3`) from
`origin/land/queue2` @ `39f532723` (verified). Pushed as `origin/land/queue3`,
head `965ad0f4d259`. The shared checkout was never written to; no OptMem.

## Result: three of four landed, one reverted and reported BLOCKED

| # | branch | commits | outcome | sha |
|---|---|---|---|---|
| 1 | `lane/no-compat` | 6 | **landed** | `8eae9a4f1` |
| 2 | `lane/harness-audit` | 9 | **reverted** — gate failed, not fixed forward | `514c5eba6` → `8818a802f` |
| 3 | `lane/selftest` | 4 | **landed** (12 static failures repaired) | `4d09dd025` |
| 4 | `lane/knob-rename` | 1 | **landed**, clean | `965ad0f4d` |

Census `64 targets · 23 entry · 1 alias · 40 non-gate · 0 unclassified` →
`65 · 23 · 1 · 41 · 0`.

## The next command

Nothing is blocking the branch. The owner's next three moves are in the report:
split `scripts/explain_targets.py` (unblocks harness-audit), then land
`lane/explain-split` (unblocks selftest's Gate row), then the deferred set.

## The open question

`STATE.md` is tracked and conflicts **add/add on all ten candidates** because it
is a per-lane scratch file every lane writes. Resolved `--ours` every time, as a
standing policy. The durable fix is `.gitignore` + delete — an owner's call, not
a lander's.

## What last worked

Every gate on the final tree `965ad0f4d`: `make explain` 0 unclassified ·
`check_sizes --changed 1084f1eaa` 0 over budget, 7 over ceiling (recorded debt,
and exactly the 7 the knob-rename lane predicted) · `static_delta --base
1084f1eaa` PASS · `make selftest` exit 0 · `observe run test-visible` green
(`20261214T203145-40c74141fe`).

Tooling: no `timeout` on this host — `perl -e 'alarm N; exec @ARGV' N …`.
