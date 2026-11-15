---
id: TASK-DK0300
title: "A story prints whole, or it is held"
owner: "Dhruv Khatod"
branch: ""
base: "29eea1fcbad589acd516c554637a9884456bf243"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The edition never prints an unfinished article. A story goes in whole or it does not go in; what does not fit is held with
the pages it needed, and `TASK-DK0297`'s brief gives the reader a door to it.

## Non-goals

- Truncating a story (owner: "you're not supposed to show an unfinished article").
- The brief itself (`TASK-DK0297`).
- Columns (`TASK-DK0298`), which will halve the page cost and change every number here.

## Definition

**Reading.** `TASK-DK0296` landed the lead's share at half the ceiling and the tail always prints, so the numbers went the
wrong way: `long-read` A4 lead took **10 pages (8 + 2 tail)**, and on phone it took **17 (8 + 9)** — an 18-page edition against
a 16-page ceiling — and `image-heavy` phone **25**. The owner's ruling, 2026-11-11: *"ideally you're not supposed to show an
unfinished article, so you slot something else in… if it comes down to it I guess you can cap tail, but sucks for users
printing out."*

So the rule is not "cap the tail". It is **the tail is the story**. A continuation that would land in the next edition is a
story shown unfinished, and the paper does not do that.

**Assumptions.** (1) The ceiling is hard: **no edition exceeds it**, and the tail counts inside it. (2) A story is placed
only if **its whole page cost** fits the remaining budget; otherwise it is held with `held.needs-block {pages, budget,
remaining}`. (3) The **lead is the highest-ranked story that fits the edition whole** — rank proposes, fit disposes — because a
lead that cannot fit whole is not a lead, it is a story for the brief. (4) Continuations *within* one edition are unaffected:
turning a page mid-article inside the paper is normal.

**Ambition.** Goal beyond the goal: every article a reader starts, they can finish — the paper's oldest promise, and the one
that page budgets quietly break.

**Rewritten ask.** Place stories whole: try the highest-ranked story; if its whole cost fits the ceiling, it is the lead and
takes what it needs (the half-share is a preference, dropped when it would split a story); then place the next stories whole
into the remainder; hold the rest with the pages they needed. No edition exceeds the ceiling.

**Falsifiers.**

1. **No edition exceeds the ceiling**, on any snapshot and shape, asserted on the page count.
2. **No story continues into another edition**: a cue that would say "continued next edition" is refused by name, and the
   story is held whole instead.
3. `long-read` A4: the lead takes whatever it needs whole, the second story fits or is held, and the total is ≤ 16. Report
   which story is held and the pages it needed.
4. A story whose cost alone exceeds the ceiling is never chosen as the lead; the next-ranked story that fits is.
5. `check_contract` and `reconciled` stay zero; the one-item goldens are unchanged (none of them is near the ceiling).

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Compute each story's whole page cost before placement; rank, then choose the lead by fit.
2. Place whole stories into the budget; hold the rest with `held.needs-block`.
3. Assert the five falsifiers; report the table with the whole-cost column.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
