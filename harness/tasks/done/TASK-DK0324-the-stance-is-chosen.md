---
id: TASK-DK0324
title: "the stance is chosen from the material, with its reason"
owner: "Dhruv Khatod"
branch: ""
base: "3603d9dcb9e7b547c079ecb00c486019b51eca3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner's ruling today: the day's stance is **chosen from the material, with a reason**, and the reader may
override it with a reason of their own. Broadside is the default when the material is ambiguous.

**Assumptions.** (1) A stance declares what it can carry (capability, like a look's `needs`), so "the material supports it" is
a derivation, never a table (ADR-0078's rule applied one level up). (2) An override is the pin's shape: a stance plus a
`{kind, code, params}` reason, and `reason: null` is the current defect to remove. (3) The choice is **one per edition**, not
per section — the owner's "a daily character without losing identity".

**Rewritten ask.** `stance/material_fit.py`: score each stance by what the day's items can supply (a plate, a table, a list,
verse, a long read), pick the best, record `stance.material-fit {stance, because}`; when two stances fit, the tie is settled by
the edition's own history (never the same stance three days running) and the reason says so. A reader override supplies the
stance and its reason; the composer honours it and records `stance.override`.

**Ambition.** Goal beyond the goal: two editions look like the same paper on different days, and the plan can say *why this
stance today* in one structured sentence.

**Falsifiers.**

1. A day of text-only items chooses Broadside with `stance.material-fit` naming the absent plate; a day with a plate and a
   table chooses the stance that can carry them; both reasons are on the plan.
2. A stance that cannot carry an item's plate is never chosen for a day containing one (the capability derivation refuses it).
3. An override is honoured **and its reason is on the plan**; an override with no reason is refused by name, not recorded as
   `null`.
4. Two consecutive days of identical material do not produce the same stance three times running, and the reason says which
   history settled it.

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

1. `stance/capability.py` + `stance/material_fit.py` (new, small modules).
2. Wire the choice into `profile`/`plan`; the override beside the pin's shape.
3. The four falsifiers; re-pin the six goldens **once** with the stance recorded in the reason.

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
