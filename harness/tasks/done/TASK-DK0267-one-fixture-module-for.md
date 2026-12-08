---
id: TASK-DK0267
title: "One fixture module for the composer's items"
owner: "Dhruv Khatod"
branch: ""
base: "491f40de6359d32558db0725e848e954daa558ee"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The composer's tests build their items in at least two places: `test_composition_look_capability.py` (**640 lines**)
carries a copy of `_solve` and the item constructors that `test_layout_split.py` already defines. Done means one fixture
module (`backend/tests/composition_items.py` or similar) owns the item builder, the solve helper and the placement reader;
both files import it; and the duplication test — change a default in one place and the other moves — passes by
construction, because there is one place.

## Non-goals

No change to what any test asserts. No new fixture that a test does not use. It does not merge the two test files:
they prove different things, and a shared fixture is the fix, not a shared file.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Class 7 (duplication) in the tests: two builders of one item shape, so the next change to a
  default fixes one copy. The agent that noticed it named the boundary too — a shared fixture module is the next cleanup,
  not a line in its commit.
- **Questions asked:** none; the agent flagged it and Q107 §3 filed it.
- **Beyond the ask:** a professional would make the fixture **state its defaults out loud** (one `item(...)` with keyword
  defaults and a docstring saying what a default body/title/art is), so a test that needs a bodyless item says
  `body=""` rather than relying on a builder's accident. That is the same rule the capability work just established for
  the product.
- **Raw material:** `backend/tests/test_composition_look_capability.py` (`_solve`, `_item`, the placement reader),
  `backend/tests/test_layout_split.py` (the same helpers, first), `backend/tests/test_composition_page_roles.py`, and
  `tests/compose_fixtures.py` (where a shared module for the service layer already lives).
- **Independent proof:** the two files import the shared module and define no constructor of their own (a grep proves it);
  every assertion unchanged; the suite count identical before and after (a move, not a rewrite).
- **Rewritten ask:** "Move the composer's item and solve helpers into one fixture module, make its defaults explicit, and
  leave every assertion where it is."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Diff the two files' helpers; write which names differ and how.
2. Create the shared module with the union, defaults stated in a docstring and keyword arguments.
3. Point both files at it; delete their copies.
4. Suite: identical counts before and after; grep proves no constructor remains in either file.
5. Report the two files' line counts before and after.
## Progress
- 2026-11-11: opened because a test file grew to 640 lines by copying its neighbour's helpers.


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
