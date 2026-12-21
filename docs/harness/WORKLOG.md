# The work log — how the lane actually worked, in its own words

**TL;DR:** run `make lane-start LANE=<lane>` first; record one `## LOG` JSONL row per command and a `## 10` tool row; finish at a clean tip with `make lane-finish LANE=<lane> BASE=<sha>`.

**What this is.** Every lane writes one file at the end: `evidence/worklogs/lanes/<lane>.md`. It records the *path*, not
the result — the recon you did before your first edit, the decisions and what decided them, the dead ends and their exact
cost, what you could not find, what you would delete, and where you waited. The quantitative half of this system already
exists (receipts, lake runs, gate numbers, the scorecard). **This is the qualitative half: the reasons behind the rows**,
written by the only witness who saw the whole lane.

**What this is not.** Not a transcript, not a tool log, not a defence. Nobody grades the shape. No content from the
material you worked on, no personal data, no secrets — the fields are about the *work*, not the subject. A log that
records "I tried three commands and all three were the wrong shape" is worth more than one that records success.

## The `## LOG` block — run `make lane-start` first, not last

**A work log without `## LOG` is red**, not thin (`make log-lint`, LAW-QUEUE 68). The trial's
strict rung reads this block and nothing else, and on 14 Dec it read **0 of 10** logs because lanes
wrote the block last, if at all — by which time the start time had to be remembered. The check is
`make log-lint` (`harness/devx/worklog_lint.py`, tracked since §71) and **it enforces the tracked
logs**: `evidence/worklogs/lanes/*.md` is the set a red can be fixed in, while the gitignored
`harness-local/` corpus is counted report-only, which is also why the same commit answers the same in
a worktree that never received a copy. Red means one command (`make lane-start LANE=<lane>`) or one
section (`## 10`), both named by the red.

**One command, run before your first probe:** `make lane-start LANE=<lane>`. It writes this file
with the header and an opening row whose `t` is a clock reading, opens your sidecar under the
clone's evidence dir through the same resolver `make evidence` uses, prints both absolute paths, and
prints the three rungs the trial scores:

- **routed** — the first move was the harness's: you quoted a `next  make …` line and ran it;
- **re-derived** — you reconstructed the first move from the repo with a command you chose;
- **absent** — the LOG records no first move, so the lane cannot be scored.

It is idempotent: running it twice in one lane appends nothing, so a reload after a compaction does
not forge a second start. A log written by hand is **repaired**, never rewritten — your words stay.

**Rows are one JSON object per line**, in the fence: `t` (a clock reading, `~HH:MM` if derived, or
`null`), `stamp` (`observed` | `derived` | `none`, the enum in [HOWTO-report](HOWTO-report.md)),
`cmd`, `exit`, `why`. **A row labelled `observed` carrying `"t": null` is red** — that is a
remembered stamp wearing an observation's name, and it is the exact failure this block exists to
prevent. `stamp: none` is the honest answer for a row nobody stamped.

**A header with one row is not a log.** `make lane-start` writes the opening row, so a block that
stops there records **no first move** — the strict rung reads rows, and one row with
`why: lane start` says only that a lane began. `make log-lint` therefore reds it for a tracked log
(the same enforced/report-only split as the §10 rule) and prints the count that matters:
`N of M blocks carry only the opening row`. The opening row is the **first** row, not the log:
append one per command you run, and the first one carrying a `cmd` is what `make lanes` scores
against the verb you were routed to.

**A prose mention is not the block.** The lint wants the heading alone on its line; the cheap
`grep -c '## LOG'` counts lines of prose too, so a sentence about the block can inflate a count. The
rule is the lint's, not the grep's.

**A `LOG` row naming a file is a census consumer input.** Rows live under `evidence/`, which
`evidence/projection/census.json` counts in its `records` bucket by `git grep -l`, so a row naming a
file that a tool grep matches moves that tool's consumer count: write the log and every other prose
edit first, run `uv run python scripts/rederive.py`, commit the derived files last —
`scripts/tests/test_projection_census.py` reds whenever the census predates the log.

## Finishing a lane — one ordered command

At the final tracked tip (clean tree, worklog committed, `## LOG` and `## 10` filled), run:

```
make lane-finish LANE=<lane> BASE=<sha>
```

It validates both worklog blocks with the log-lint rules, runs the tree-derived pin writers
(`scripts/land_precheck.py::tree_pins`), writes `evidence/context-map.json` last, then runs
`log-lint`, `make verify-static-changed BASE=<sha>` (static, changed comments/sizes and map) and a
final context-map check, printing one receipt line per step. If it refreshed derived files it exits
1 naming them: commit them LAST and rerun; exit 0 only on a clean tracked tip where derived pins,
the map and the checks match. `ARGS=--check-only` writes nothing (it catches a stale committed map
but does not re-read tree-derived pins); `ARGS=--dry-run` prints the plan and writes or checks
nothing. It never commits or pushes.

## The shape (fixed headings, so 20 of them can be counted instead of read)

````md
# <lane> — work log

## LOG

```jsonl
{"t": "2026-12-14T22:40:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-14T22:41:10-05:00", "stamp": "observed", "cmd": "make explain", "exit": 0, "why": "read"}
```

**Wall clock:** <start> → <end> (<N> min)   **Commands:** <N>   **Guarded seconds:** <N or unknown>
**Tip at start:** <sha>   **Tip at end:** <sha>   **Files touched:** <N>

## 1. Where I started, and why there
The first three commands, what I expected, what actually happened. If the brief's premise was wrong, say so here.

## 2. The recon that paid, and the recon that did not
The commands that changed my mind (with what they printed, one line each); the ones that bought nothing (with the seconds
they cost, or `untimed`).

## 3. Decisions, and what decided them
One line per decision: the fork, the evidence, the choice, what it cost to reverse.

## 4. Dead ends, with their price
Each: what I believed, why it was wrong, how many commands/minutes before I knew, the signal that told me.

## 5. What I could not find
The question I asked three ways and never answered. **This section is the most valuable one** — it is where the next
instrument comes from. Say what a tool would have had to print for you to stop looking.

## 6. Where I waited
Wall-clock waits ≥ 30 s and what for (another lane's run, a compose, a lock, the machine). `unknown` is fine.

## 7. What I would delete, and what I would keep
One deletion you believe in (a file, a check, a habit) and one thing you would keep even if it looked redundant.

## 8. What I would tell the next lane, in three lines
Not a summary of the result — the trap to avoid and the command to run first.

## 9. Honest numbers
Estimated seconds saved / lost, each tagged `evidenced` (a receipt row, a run id, a commit) or `unevidenced`.
**An unevidenced estimate never enters a total.**
````

## Why the system keeps it

1. **The scorecard shows a number moved; only the log says why.** A verb used twice in 84 runs is a line in the
   scorecard; the log is where a lane writes *"I grepped because I did not know `make lanes` existed"*, which is a
   briefing defect, not a discipline defect.
2. **It feeds the brief.** Once a month, one lane reads every work log and amends `HEAD.md` and the briefs: every
   "could not find" becomes a keystroke in the five-command kit, every repeated dead end becomes a trap line. **The harness
   improves itself through the logs, not through anyone's memory.**
3. **It is auditable.** Its claims are cross-checked against receipts and the lake; a log that contradicts the numbers is a
   finding (DEVX-PLAN §5).

## 10. Tools I did not use, and why (an enum, not a feeling)
One line per tool you considered and did not use, or one line `none needed: <why>` when the brief answered
everything — no fixed list of verbs. The lint's `KIT` (`explain`, `cost`, `verdict`, `lanes` — the old
five-verb kit minus the retired `make find`) only feeds its kit-coverage line; no block owes a row per verb:
`make cost — not_known | not_needed | blocked (error: …) | wrong_shape (ran, then I used …) | not_used | not_run | not_present | not_found`.
**The three extra values are not sloppiness — three lanes invented them in one night.** `not_used` (the verb existed, I chose another),
`not_run` (it was not applicable to this work), `not_present` (the target does not exist on my base). Use them rather than forcing a
wrong label; a lane inventing a value is telling us the enum is wrong.
**This is the field that distinguishes a bad tool from an invisible one**; the two have opposite fixes and a usage count
cannot tell them apart. `not_known` here is a briefing defect with a location, and it is the single most useful thing you can
write for the next lane.
