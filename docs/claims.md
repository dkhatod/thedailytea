> **TL;DR** A prediction written after the fact is a story, and a story cannot be wrong. `claims.jsonl`
> holds each prediction **before** the work lands, `make claims` lists and scores them, and `--check` refuses a
> claim with no falsifier, no expiry or a `written` stamp later than the commit that implemented it.
> Read the section for the command; read §4 before you add a row.

# Claims — register the prediction, then get scored

This page answers three questions: **where does a prediction go**, **how do I check it**, and **what can this
not see**. The design page is [the pioneer standard](../../harness-local/agent-workflow/PIONEER-STANDARD.md)
§1: a harness that cannot be wrong about itself is a harness nobody should trust.

## 1. The row

One JSON object per line in `claims.jsonl` at the repository root:

```json
{"id":"2026-12-14-capacity-kill9-flock","lane":"capacity",
 "claim":"a holder killed with SIGKILL releases its flock in under 1 s with no manual cleanup",
 "predicted":{"effect":"a second acquirer takes the lock in <1.0 s after kill -9","confidence":0.95},
 "falsifier":"a second acquirer that blocks >1.0 s, or that needs the lock file removed",
 "owner":"capacity lane","implements":["harness/core/capacity.py"],
 "written":"2026-12-14T19:15Z","expires":"2026-12-21","outcome":null}
```

`confidence` is **required**, 0–1. A prediction without a number cannot be scored, and an unscored prediction
is a sentence. Five fields do the work:

| field | why it is there |
|---|---|
| `predicted.confidence` | the number that gets scored; without it the row is a defect, not a default |
| `falsifier` | the observation that would refute it. "Nothing could refute it" is not a claim |
| `expires` | the day it becomes an unmeasured prediction, which is red |
| `implements` | the paths whose commit the retro-fit guard compares against. May be `[]` |
| `written` | an ISO **instant**. This repository commits in `-05:00`, so `10:00Z` is five hours earlier than it looks |

## 2. The command

```bash
make claims                                                    # open claims, soonest expiry first
make claims ARGS=--expired                                     # overdue ones; exits 1 when any exists
make claims ARGS='--judge <id>=held --evidence <pointer>'       # append the outcome as a NEW row
make claims ARGS=--score                                        # hit rate + Brier per lane and overall
make claims ARGS=--check                                        # fail on a claim that cannot be falsified
make claims ARGS='--check --lane <name>'                        # one lane's rows, and a tally to paste
```

`--file <path>` reads another register (that is how the red proofs in the evidence dir are planted).

`--lane <name>` narrows `--check` or `--score` to one lane and prints its first line as
`lane/<name>: N rows, H held, O open` (`…, F failed, …` once a claim has failed). That line is the
lane-close answer to "did this lane's rows resolve?" — pasted from the register instead of written
by the lane, so a closed lane cannot describe its own record. Matching is **exact**: `claims` never
picks up `claims-gate`'s row. It is read-only; outcomes still arrive through `--judge`. A name with
no rows is exit 2 naming the lanes that exist, and `--lane` with neither `--check` nor `--score` is
exit 2 as well — a filter that prints nothing is a green for the wrong reason.

```text
$ make claims ARGS='--score --lane capacity'
lane/capacity: 1 row, 1 held, 0 open
```

An outcome is **appended**, never edited: `{"outcome_of": …, "verdict": "held|failed", "evidence": …,
"judged": …}`. The prediction line stays byte-identical, so a later reader can see what was predicted *before*
the result was known — the one thing an edited row can never show. A later verdict for the same id wins, so a
correction is a new row rather than a rewrite. `--judge` refuses an outcome with no evidence pointer, because an
outcome with no pointer is the story this file exists to prevent.

`--score` prints the hit rate and the Brier score (`mean((confidence - outcome)^2)`, 0 = perfect, 0.25 = a
coin) per lane and overall, then one sentence naming whether the register's confidences are calibrated. An
**expired claim with no outcome scores as failed** — silence is not a pass.

## 3. What `--check` fails on

| code | meaning |
|---|---|
| `no-confidence` | missing, non-numeric or outside 0–1 |
| `no-falsifier` | nothing could refute it |
| `no-expiry` | an open claim that never has to be measured |
| `written-in-future` | a stamp later than now, which cannot have been written before the work |
| `retro-fit` | `written` later than the last commit touching any `implements` path — printed with the sha and date it compared |
| `duplicate-id` | two predictions, one score |

## 3a. The gate that makes a lane write the row

A register is a habit until something refuses the work without a row. `harness-local/agent-workflow/briefs/lint.py`
is that refusal: a brief carries **either** a `## CLAIMS` block of 1–3 rows —
`claim · confidence 0–1 · falsifier · expiry` — **or** the single line
`Predicts nothing (reason: …)`. Neither is red and the message names the file; both together is red
too. There is no grace period: every brief written before the gate existed is red until it says one
of the two things. The versioned half of the rule is `scripts/tests/test_briefs_lint.py`, which
skips where `harness-local/` is absent and otherwise proves each form green and each malformed row
red.

## 4. The escape hatch, and why it is quarantined

A register that starts today will describe work that already merged. A row may say so:

```json
"backfilled": true, "backfilled_because": "the guard landed before this register existed"
```

That does not hide the number — it **quarantines** it. `--check` lists the row as backfilled, and `--score`
reports its hit rate and Brier on a separate line marked `QUARANTINED` and **excludes it from the calibration
sentence**. You cannot retro-fit silently, and you cannot quote what you gained by retro-fitting as evidence
that your confidences mean anything.

## 5. What this cannot see

- **The guard compares against the *last* commit touching the path**, so a later unrelated commit to the same
  file makes an older honest claim look retro-fitted. The sha and date are printed so the reader can audit it
  rather than trust it.
- **An absent target is guard-inactive, not a pass.** A row whose `implements` path was never committed prints
  as `forward` and the guard is named inactive.
- **A register outside a git checkout measures nothing**, and says `NOT MEASURED` rather than calling every row
  forward. (It once read `/tmp` as the repository and passed every row; that is why this line exists.)
- **Confidence is self-reported.** Nothing here can tell whether you actually believed 0.4 when you wrote it —
  only the record of being wrong afterwards can.
- **It does not run the measurement.** `--judge` records a verdict; the evidence pointer is trusted and never
  opened.

## 6. The paired-run claim nobody has run

`2026-12-14-harness-mttc` (confidence 0.5) predicts this harness cuts a lane's time-to-first-correct-command by
≥25 %. It is the one that decides whether any of the rest matters, and it needs two arms and the owner's
authority, so it sits open with an expiry. When someone finally runs it, the row is already there to be scored
— which is the whole point of writing it down first.
