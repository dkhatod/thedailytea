---
id: TASK-DK0326
title: "the pin: this paper, decided by the owner and remembered"
owner: "Dhruv Khatod"
branch: ""
base: "5001e125f7985ce0bd4a9054e167b7423095b16d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

One edition's exception, decided by the owner and remembered: **which story leads, and which stories must print**. Recorded as
`pinned-by-owner {what, value, at}`, honoured by the sequence, and **refused with both names** when it cannot be.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner approved the pin design in `TASK-DK0301`. A **setting** is a rule for every edition; a **pin** is
*this* edition's exception, remembered so an archive re-renders the same paper. It enters as a constraint the plan must obey,
and it is recorded where it decided something.

**Assumptions.** (1) The record is `{kind: "owner", code: "pinned-by-owner", params: {what, value, at}}` — `at` names the
edition so an archive can replay it. (2) **A sequence may not override a pin.** (3) **A pin that cannot be honoured refuses
with both names** — the pin and what the material offered — instead of falling back. (4) The pin is never inferred: an absent
pin records nothing.

**Rewritten ask.** A profile setting carries one edition's pin: **which story leads** and **which stories must print**. It
reaches the contract, the sequence honours it, the plan records `pinned-by-owner` on the field it decided, and a plan that
cannot honour it refuses naming both. The reader sees the result; the archive replays it.

**Ambition.** Goal beyond the goal: the paper stops being only what the material allowed and becomes what the reader meant —
and the reason a stranger reads is a structured record, not prose in a settings box.

**Falsifiers.**

1. **Pinned lead leads**: a pin naming a story that fits opens the front with it, and the plan records
   `pinned-by-owner {what: "lead", value: <item>, at: <edition>}` on the lead decision.
2. **The sequence may not override it — proved both ways**: a run whose material choice differs still leads with the pin, and a
   run with no pin leads with the material's. A pin that always wins is not a pin.
3. **A pin that cannot be honoured refuses with both names**: a pinned story needing more pages than the budget refuses,
   naming the pin and the material's alternative; it does not silently hold the story.
4. **A must-print pin prints or refuses**: the story is present with a page range, or the plan refuses.
5. **No pin, no record**: an edition with no pin carries no `pinned-by-owner`, and its digest is unchanged — the inert case.
6. **The archive replays it**: `at` lets a re-render reproduce the pinned lead from the frozen plan without reading the
   setting again.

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

1. The setting and its shape (read `TASK-DK0301` §The pin first).
2. The constraint into the contract, the sequence honouring it, the record on the decided field.
3. The refusal, both names in the message.
4. The six falsifiers, including the inert case.
5. `voice.py` is another agent's this turn: leave the stance override (`stance.owner-pin`) for a follow-up and say so.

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
