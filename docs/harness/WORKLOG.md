# The work log — how the lane actually worked, in its own words

**What this is.** Every lane writes one file at the end: `evidence/worklogs/lanes/<lane>.md`. It records the *path*, not
the result — the recon you did before your first edit, the decisions and what decided them, the dead ends and their exact
cost, what you could not find, what you would delete, and where you waited. The quantitative half of this system already
exists (receipts, lake runs, gate numbers, the scorecard). **This is the qualitative half: the reasons behind the rows**,
written by the only witness who saw the whole lane.

**What this is not.** Not a transcript, not a tool log, not a defence. Nobody grades the shape. No content from the
material you worked on, no personal data, no secrets — the fields are about the *work*, not the subject. A log that
records "I tried three commands and all three were the wrong shape" is worth more than one that records success.

## The shape (fixed headings, so 20 of them can be counted instead of read)

```md
# <lane> — work log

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
```

## Why the system keeps it

1. **The scorecard shows a number moved; only the log says why.** `make find` was used twice in 84 runs — the log is where
   a lane writes *"I grepped because I did not know `make find` existed"*, which is a briefing defect, not a discipline
   defect.
2. **It feeds the brief.** Once a month, one lane reads every work log and amends `HEAD.md` and the briefs: every
   "could not find" becomes a keystroke in the five-command kit, every repeated dead end becomes a trap line. **The harness
   improves itself through the logs, not through anyone's memory.**
3. **It is auditable.** Its claims are cross-checked against receipts and the lake; a log that contradicts the numbers is a
   finding (DEVX-PLAN §5).

## 10. Tools I did not use, and why (an enum, not a feeling)
For each of the five kit commands and any verb you skipped, one line:
`make cost — not_known | not_needed | blocked (error: …) | wrong_shape (ran, then I used …) | not_used | not_run | not_present | not_found`.
**The three extra values are not sloppiness — three lanes invented them in one night.** `not_used` (the verb existed, I chose another),
`not_run` (it was not applicable to this work), `not_present` (the target does not exist on my base). Use them rather than forcing a
wrong label; a lane inventing a value is telling us the enum is wrong.
**This is the field that distinguishes a bad tool from an invisible one**; the two have opposite fixes and a usage count
cannot tell them apart. `not_known` here is a briefing defect with a location, and it is the single most useful thing you can
write for the next lane.
