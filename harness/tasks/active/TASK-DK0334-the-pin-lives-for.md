---
id: TASK-DK0334
title: "the pin lives for one edition, and that is enforced"
owner: "Dhruv Khatod"
branch: ""
base: "7483415fbf93ad8bd9cf31716e82c58cb571e97b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A pin is **this edition's exception**, and the code enforces that: it targets one edition, it survives a failed attempt, it is
consumed by a successful write, and it names what it pins — an item identity or a version, deliberately.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** ADR-0086's own sentence — *"a setting is a rule for every edition; a pin is this edition's exception"* — is **not
implemented**. The pin is read from the persistent `profile.layout`; `at` is an owner-supplied string carried into the reason;
nothing compares it with the edition being composed and nothing consumes it. So a pin set today is still read tomorrow, when its
story is no longer eligible: the pin refuses, or (per `DK0333`, today) triggers the fallback.

**Assumptions.** (1) `at` becomes a real binding — the **pending compose attempt** (a compose id, a local date, or both), not a
free string. (2) A pin **survives a failed attempt** (the reader wanted it; a failure is not a change of mind) and is **consumed
by a successful write**. (3) A pin names either an **item identity** (follows updates) or an **exact version** (does not) — the
owner's choice, recorded on the pin and stated in the refusal when a newer version exists. (4) Two concurrent attempts on one pin
must not both print it; the loser refuses by name.

**Owner rulings (2026-11-11), which settle assumption 3 and the failure case:**

1. **A pin names the item, not the version.** A story that updates is still the story the reader wanted; when a newer version
   exists the plan records `pin.version-newer {pinned, available}` and prints the current one. An exact-version pin is not built —
   if the wording ever matters it is a separate decision, not a second mode.
2. **A pin is consumed by the successful write.** *"This matters today"* means today, once. It **survives a failed attempt**,
   because a failure is not a change of mind, and it is gone after the edition is written — in the same transaction.

**Rewritten ask.** The pin carries a target shape (`item` | `version`, the id, the edition it belongs to). Compose compares the
target with the attempt, consumes the pin **in the same transaction that writes the edition**, and leaves it intact when the
write does not happen. The plan records what was pinned, which edition consumed it, and whether a newer version existed.

**Ambition.** Goal beyond the goal: *"this matters today"* means today, once — and the paper can prove which day.

**Falsifiers.**

1. **Today → success → tomorrow**: pin, compose, write; the next compose for the following edition **does not** carry the pin and
   leads with the material, with no refusal.
2. **Today → failure → retry**: a compose that fails leaves the pin intact, and the retry honours it.
3. **Version drift**: a pin naming a version whose item has a newer version **prints that version** and records
   `pin.version-newer {pinned, available}`; a pin naming the item prints the current one.
4. **Two attempts, one pin**: the second concurrent compose refuses by name; exactly one edition prints it.
5. **Mutation**: remove the consume-on-write and falsifier 1 goes red.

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

1. Read ADR-0086 and `pin.py`; decide the target shape with the owner (item vs version) — a one-line question if it is not
   already answered.
2. The binding: the attempt's identity, the consume-on-write transaction, the survive-on-failure path.
3. The five falsifiers, including the race.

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
