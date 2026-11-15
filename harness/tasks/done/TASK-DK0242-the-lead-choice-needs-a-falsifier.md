---
id: TASK-DK0242
title: "The lead choice needs a falsifier"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"
status: ABANDONED
subproject: "composition"
depends_on: []
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`contract._choose_lead` (`contract.py:305`) picks the item with the most paragraphs and says so with
`lead.most-paragraphs` (`contract.py:985`). Nothing in `backend/tests` names either: `rg
'lead\.most-paragraphs|_choose_lead' backend/tests` is 0 lines. Done means a test fails when the rule
is ignored — when the first item leads instead of the item with the most substance.

## Non-goals

No change to the rule (it is correct: most paragraphs, ties to edition order). No ranking, no stance,
no banker. Does not decide whether more paragraphs is the right definition of substance — that is a
design question the study does not raise.

## Definition
- **Assumptions and readings:** the audit row 1. The rule is consulted (13 sites read `lead.item`) and
  has no falsifier, which is the class "a check that did not run is not a check that passed".
- **Questions asked:** none — one reasonable approach, a test.
- **Beyond the ask:** the test should assert the *reason* as well as the choice, because the reason is
  what a reader of the record uses to check the choice; a test of `lead.item` alone would pass if the
  reason named a rule the code does not follow.
- **Raw material:** `intent/contract.py:305,579,981–991`; `backend/tests/test_composition_intent.py`
  (the fixture style the other lead tests use), `backend/tests/test_composition_slice.py:145`.
- **Method and tools:** a three-item fixture whose first item is short and whose second is long, then
  assert `contract.lead.item` is the second and `lead.reason.params == {order, paragraphs, of_items}`.
  The nearest realistic failure: an item order where the list starts with a one-paragraph note.
- **Independent proof:** the test must fail with `_choose_lead` replaced by `return 0` — run it once
  with that edit in a scratch copy and record the red, then remove. [not proved] until that is done.
- **Rewritten ask:** "Give the lead choice the falsifier it does not have, and put the reason's numbers
  under the same test."

## Budget
- max_attempts: 2
- max_duration: 1h
- max_tool_calls: 25

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add the failing test to `backend/tests/test_composition_intent.py` next to the lead tests.
2. Run it, watch it fail against `_choose_lead = lambda items: 0` (scratch), restore, watch it pass.
3. Assert the reason's params, not only the item id.

## Progress
- 2026-11-11: filed from `docs/studies/composition-decisions.md` row 1.

## Recall

## Artifacts

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| the lead choice has a falsifier | the new test's name -> `uv run pytest backend/tests/test_composition_intent.py -q` | <pass count> | that "most paragraphs" is the right rule; the test pins the rule, not its wisdom |

## Blockers
- none

## Terminal Status
- **Current state:** not started.
- **Next action:** step 1.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_intent.py -q
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
