---
id: TASK-DK0333
title: "a pin the paper cannot honour is a decision, not a fallback"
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

A pin the paper cannot honour is **visible and actionable at the compose boundary**. It is never swallowed by a silent legacy
fallback.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The reviewer traced the compose path: `compose_intent._compose()` turns `PinRefused` into
`IntentRefused("pin-refused", …)` — and then `decide()` **catches `IntentRefused` and falls back to the legacy composer**,
recording a `fell-back` reason on the edition it writes. So the intent plan refuses; **the compose path still produces a paper**,
and the reader who said *this must print* receives a paper without it, with the explanation stored behind the scenes.

**Assumptions.** (1) A pin is a **mandatory request**, so an unsatisfied pin is not a degraded success — it is a decision that
belongs to the reader. (2) The legacy fallback stays available and legitimate for a *failure of the engine* (a plan that raises,
a contract that fails its audit) — that is what rung 2 was for. (3) What may **never** happen is a fallback that silently
overrides a pin. (4) The record must say which of the two happened, in words a reader can act on.

**Rewritten ask.** \`pin-refused\` is **not** a fallback trigger. The compose path returns a refusal that names the story (title,
not UUID), the pin, and what the material offered; no edition is written unless the reader explicitly accepts a disclosed
alternative — and if the owner chooses "accept the fallback", the edition records the choice, not the accident.

**Ambition.** Goal beyond the goal: the one control the reader has over *this* paper either works or is refused out loud.

**Falsifiers.**

1. **The acceptance test is at the real entry point**: compose with an impossible must-print pin → **no edition is written**, and
   the refusal carries the story's title and the pin's request. Checking only that `build_intent` raises does not count.
2. **A disclosed fallback is a choice, not a default**: if the path allows the reader to accept a fallback, the edition records
   that acceptance distinctly from an engine failure, and the two records are different codes.
3. **An engine failure still falls back** exactly as today (rung 2's behaviour unchanged) — both directions or the change breaks
   the flag.
4. **Mutation**: restore "catch `IntentRefused` → legacy" for `pin-refused` and falsifier 1 goes red.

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

1. Read `compose_intent.decide()` and the refusal union; separate *engine failure* from *pin unsatisfied* by type, not by string.
2. The refusal payload: title, pin, offered — structured plus human.
3. The acceptance test at the compose entry point, plus the engine-failure control.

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
