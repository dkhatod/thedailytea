---
id: TASK-DK0335
title: "a malformed pin fails at save, and a refusal names the story"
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

A supplied value that looks like a pin and is malformed **fails at save**, loudly. And a refusal names the **story**, not a UUID.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The reviewer tried malformed values through the real validator and `read_pin()`:

| supplied | today's result |
|---|---|
| `"yes"` | **accepted, then read as no pin** |
| `{"leadx": "item-a"}` | **accepted, then read as no pin** |
| `{"must_print": [null, 7], "at": "today"}` | **accepted; coerced to the strings `"None"` and `"7"`** |

That is the principle broken in three ways: a request that *looks* like a pin disappears, an unknown key is ignored, and list
entries are string-coerced. For the reader, a UUID and a raw reason code are also not a refusal — they need recognizable names,
with the structured details preserved.

**Assumptions.** (1) **Absent** (`None`, or a deliberately empty object) is not **malformed**; the first means "no pin", the second
is an error. (2) Unknown keys are rejected, never ignored — a typo must not silently become "no pin". (3) Identifiers are
non-empty `str` (or the item-id type), never coerced from `None`/`int`. (4) A refusal carries both the structured identifiers
**and** human names (item title, source), because the reader acts on names.

**Rewritten ask.** `read_pin` distinguishes absent from malformed, rejects unknown keys and coerced types with a message naming
the key and the value, and every refusal path renders the story's title beside its id.

**Ambition.** Goal beyond the goal: a control this important cannot fail silently in either direction — not when it is honoured,
not when it is written wrong.

**Falsifiers.**

1. **The three reviewer cases are refused at save**, each naming the key and the supplied value — and the absent case still
   passes as "no pin".
2. **A valid pin still saves and composes** (the existing end-to-end test stays green).
3. **A refusal names the story**: the refusal payload contains the item's title and source alongside its id, for both
   `pin-refused` and `pin.version-newer`.
4. **Mutation**: restore the early "no pin" return and falsifier 1 goes red for the unknown-key case.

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

1. Read `read_pin` and `validate_layout`; one authority for the shape, as the pin agent already established.
2. Absent vs malformed, unknown keys, typed identifiers.
3. Names in refusals: find where a refusal is rendered and add the title.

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
