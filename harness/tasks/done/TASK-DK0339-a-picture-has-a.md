---
id: TASK-DK0339
title: "a picture has a perceivable floor, or it does not print"
owner: "Dhruv Khatod"
branch: ""
base: "82591761fb72e42a8fef589b364e9a6d8ff6fded"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A picture that cannot be printed big enough to be a picture is **deferred, not shrunk**. There is a floor; the owner says it is
too low, and the floor must be a *perceivable* size rather than a technical minimum.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner: *"we should be careful about image scaling — when it's getting smaller there should be a max on scaling
down."*

A floor exists — `geometry.picture_floor_px = max(140px, content_w × 0.28)` — and `picture_box` already refuses to print below it
(*"it never prints shorter than the floor, and it is never cropped"*). So the rule is right and **the number is too small**: on an
A4 column, 28% of 657.6 is **184px**, which is a thumbnail on a broadsheet page. And the *drawn* size can still differ from the
declared box (`picture_box_findings` exists for exactly that).

**Assumptions.** (1) A picture's floor is a **reading** number, not a technical one: it must be big enough that a reader sees what
it is — a share of the column *and* of the page, not just a pixel count. (2) If the room cannot hold the floor, the picture is
**deferred** with a reason, which the paper already knows how to do (`picture-deferred`). (3) The same floor applies to the
**drawn** box: the renderer may not shrink a picture below what the plan declared. (4) A picture naturally smaller than the floor
prints whole at its natural size — the floor is a minimum for *reduction*, not a demand to enlarge.

**Rewritten ask.** Raise the floor to a perceivable size, state it once, and prove both directions: a picture whose room cannot
hold the floor is deferred and recorded; a picture that fits is drawn at the plan's box, no smaller.

**Ambition.** Goal beyond the goal: no photograph on the paper is too small to read, and a small picture is a *deferred* picture
with a reason rather than a smudge in a cell.

**Falsifiers.**

1. **The floor is perceivable**: it is at least half a column's width, or a stated minimum a reader can see at 100% — state the
   number and the reasoning in the code, as the current constants do.
2. **A picture below the floor is deferred, not shrunk**: the plan records `picture-deferred` with the room and the floor.
3. **A picture at or above the floor draws at its declared box** ±2px, which `picture_box_findings` already checks — and it must
   be green on every page of all eight shapes.
4. **A naturally small picture prints whole** and is not enlarged (the floor is a floor for reduction).
5. **Mutation**: lower the floor to the old 140px and falsifier 1 goes red.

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

1. Read `picture_box`, `picture_floor_px`, `picture_max_px` and `picture_box_findings`; one home for the rule.
2. Choose the perceivable number with the reasoning in the comment (the current comments set the standard).
3. The five falsifiers on a real plan, both shapes.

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
