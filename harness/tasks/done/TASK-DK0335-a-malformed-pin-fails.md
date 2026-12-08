---
id: TASK-DK0335
title: "a malformed pin fails at save, and a refusal names the story"
owner: "Dhruv Khatod"
branch: ""
base: "7483415fbf93ad8bd9cf31716e82c58cb571e97b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A supplied value that looks like a pin and is malformed **fails at save**, loudly. And a refusal names the **story**, not a UUID.

## Non-goals

The pin's lifetime (`TASK-DK0334`, landed) and the stance pin (`voice.py`, the box agent's). Not
`contract.py`'s line count: its 1350/1331 overrun is `0119ec2a`'s, and this task's diff to it is one
line.

## Definition

- **Assumptions and readings:** **absent is not malformed.** `None` and `{}` mean "no pin" and stay
  passing; everything else that names itself a pin must be one this engine can honour, or it is an
  error **at save** naming the key and the value. A typo must never quietly become "no pin", and an
  identifier is never coerced: `None` is not an item and `7` is not one either. The second half is
  what a reader meets: a refusal carries the story's **title, source and id**, not a UUID.
- **Questions asked:** none needed; the review supplied the table and the rule. One judgement taken:
  the drift finding (`pin.version-newer`) is not a refusal, but it names the story the same way, so
  a surface can present both without a second lookup.
- **Beyond the ask:** the error is a **type** with `key` and `value`, not a formatted string, so the
  form marks the field it belongs to (`pin.must_print`) and the message quotes what was typed.
- **Raw material:** the reviewer's table (`"yes"`, `{"leadx": ...}`, `{"must_print": [null, 7]}`);
  `pin.read_pin`; `layouts._pin` and `InvalidLayoutError`'s `{field, code}` shape; `PinRefused.story`
  and the `pin.version-newer` finding.
- **Method and tools:** the reviewer's three cases through the **real** validator, plus the absent
  cases; a mutation that restores the lenient return, which must redden the unknown-key case.
- **Independent proof:** `validate_layout` is the save path the API calls — the test goes through it,
  not through `read_pin` alone.
- **Rewritten ask:** refuse a malformed pin at save, naming the key and the value, keep absent pins
  passing, and make every pin refusal name the story.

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
- 2026-11-11: `read_pin` raises `PinShapeError` (a `ValueError` with `key` and `value`) for: a pin
  that is not an object, an unknown key, a non-string or empty `lead`/`version`/`at`, a `must_print`
  that is not a list, and any entry that is not a non-empty string. `None` and `{}` still mean no pin.
- 2026-11-11: `layouts._pin` maps it to `{field: "pin.<key>", code: "bad_value", detail: <message
  quoting the value>}`, so a form marks the field rather than the whole object.
- 2026-11-11: every refusal and the drift record name the story: `PinRefused.story` always carries
  `{id, title, source}` (title/source `None` when the material does not carry it, and the message
  then says "a story this edition's material does not carry"), and `pin.version-newer` carries
  `title` and `source` beside `item`, `pinned` and `available`.
- 2026-11-11: mutation — restoring `return None` for unknown keys reddened exactly the unknown-key
  case (`test_every_one_of_the_reviewers_three_cases_is_refused_at_save_with_key_and_value`).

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
| The reviewer's three cases are refused at save, naming key and value. | `cd backend && uv run pytest -q tests/test_composition_pin.py -k reviewers` | 1 passed: `pin` / `pin.leadx` / `pin.must_print`, each `bad_value`, detail quoting the value | the API's 422 body is the route's shape, not asserted here |
| Absent is not malformed, and a valid pin still saves and composes. | `-k absent` plus `tests/test_compose_intent.py -k saved_pin` | 19 passed in `test_composition_pin.py`; the end-to-end compose is green | a pin written through the HTTP route is not exercised (no pin control yet) |
| Every refusal names the story by title, source and id. | `-k names_the_story` | `pin.version-newer` carries `{item, title, source, pinned, available}`; `pin-refused`'s `story` has all three keys, `None` where unknown | a *held* must-print refusal's title comes from the hold record; asserted for the lead and drift only |
| Unknown keys are not ignored. | mutation: `return None` after the unknown-key check | 1 failed (the unknown-key case), restored -> 19 passed | recorded manual run |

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
- none for this task. Named: `contract.py` is 1350 against 1331 and `geometry.py` 313/296 in this
  tree — both other writers' files (`0119ec2a`, `a0ed49f5`); this task's contract diff is one line.

## Terminal Status
- **Current state:** the save refuses a malformed pin by key and value; every refusal names the story.
- **Next action:** the three pin gaps the reviewer found are closed; the stance pin stays the follow-up.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
