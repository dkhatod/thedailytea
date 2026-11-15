---
id: TASK-DK0276
title: "A forward look prints on the close page, or not at all"
owner: "Dhruv Khatod"
branch: ""
base: "3f9c5b0e060769e05ac9a5c996a752101e089885"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

An edition that has something dated ahead of it says so in one line on its close page, and an edition that does not
have room, or has nothing dated ahead, says nothing at all.

## Non-goals

- Filling a page to a percentage. A forward look is never a reason to make a page, and never a quota.
- A countdown ("in 3 days"), a platform name ("on Crunchyroll"), a picture, a quote, or a number lifted — a forward look
  must never compete with the lead.
- Printing a thing already printed in this edition, or one whose date has passed (that is "out today" and belongs to the
  listing rules).
- The slack-page placement. That waits for `TASK-DK0271` to separate material exhausted from material that did not fit.
- Any change to the front page, which is where promotional copy stops.

## Definition

**Reading.** The owner's idea: when an anime episode (or any dated item we hold) lands in a few days and the paper has
space it is not using, print a "coming up" line — and it makes a thin day less bare. The evidence is real, not invented:
`starts_at` is in `STABLE_FIELDS`, so a dated item is a captured fact. The owner then ruled where and when: **the close
page first; the date or the weekday, never a countdown; and nothing when the day is full.**

**Assumptions.** (1) The close page is the "what you did not get" page, so a forward look there is never displacement.
(2) Slack is measurable from the plan's balance rows, but the decision to print is *not* a fill target. (3) A forward
look is a **cue**, not a device: one line, no picture, no lifted number.

**Ambition.** Goal beyond the goal: a thin day reads as a day with a future, without pretending to be fuller than it is —
and the paper can say what it is waiting for. What a top practitioner would do: make the line carry a reason, and print
nothing when the honest answer is nothing.

**Rewritten ask.** On the close page only, print one line per edition naming dated-ahead material we hold, within a
horizon of one week, excluding anything already printed in this edition; write the date or weekday; record the reason
(`forward-look`, `horizon`, `date`) in the plan; and print no line when the edition is full, when nothing is dated ahead,
or when the horizon is empty.

**Falsifiers.**

1. An edition with a dated-ahead item in the horizon prints exactly one line on the close page, and its plan row carries
   the reason with the date.
2. An edition whose date has passed the item, or which already printed it, prints no forward look (a passed date is a
   listing, not a forward look).
3. An empty horizon prints nothing — no placeholder, no "nothing coming up".
4. A full edition prints no forward look even when the horizon is non-empty, and no page's row count changes because of
   this feature.
5. The line carries no countdown, no platform name, no picture and no lifted number — asserted on the plan's text and on
   the drawn DOM.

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

1. Add the forward-look selection: dated-ahead items we hold, within one week, not already printed, not excluded.
2. Render it as one cue-shaped line on the close page, with its reason in the plan.
3. Assert the five falsifiers; rebuild once, after the contention in `backend/app/composition/intent/` clears.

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
