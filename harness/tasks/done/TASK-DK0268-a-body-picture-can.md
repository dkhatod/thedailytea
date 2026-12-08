---
id: TASK-DK0268
title: "A body picture can reach the plate, or art says it cannot"
owner: "Dhruv Khatod"
branch: ""
base: "404780959fb97cf6fdebf6c6e91f8ff20acf5c8f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Decide by evidence how a picture a story **carries in its body** reaches a look: either it becomes drawable `art`
(so a `tile` may use it, with the plate's aspect and caption), or it does not, and `art` means the item's art facet — which
is what ADR-0078 §2 now says. Done means one of the two is true in code; the false one is documented rather than assumed;
and a fixture with a title and an image block but no art facet resolves to the same look in the engine and in the drawing.

## Non-goals

No new picture extraction from HTML, no cropper work, no choice of crop ratio. It does not change the
picture *policy* (ADR-0075: a name decides, a shape must repeat) and it does not promise that the renderer can draw a body
picture the drawing path does not support.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The reviewer reproduced an item with a title and an image block but no art facet:
  `fields_of → {title}`, so a requested `tile` resolves to `row` naming `art`. That is truthful *if* `art` means the facet,
  and wrong *if* a body picture should be drawable. Two readings, one decision, and it must be taken with the renderer in
  view: the reviewer's instruction is explicit — do not add the field without proving the renderer can use it.
- **Questions asked:** this task exists because the ADR and the code disagreed; Q109 §2 narrowed the ADR to the facet so
  the code is not wrong while the decision is open. If the answer here is "a body picture becomes art", the ADR's §2 is
  revisited in the same commit.
- **Beyond the ask:** a professional would make the *evidence* the decision: draw both shapes through the real renderer
  (M4's path) and record which one produces a plate with the right aspect and caption. A capability rule that says "art"
  about something the renderer cannot draw is the declared-versus-actual defect in its purest form.
- **Raw material:** `composition/capability.fields_of` (the facet), `composition/pictures.py` (what the profile counts),
  `intent/plan.py` (the plate region), the reader's plate drawing (`PlacedSheet.svelte`), an item whose payload carries
  `body: [{kind: "image", url}]` and an `image` facet, and ADR-0066/0075 for what a picture may print at.
- **Independent proof:** a fixture with a body picture and **no** facet resolves to the same look in the engine and in the
  drawing; if the decision is "art", the drawn page shows a plate with a caption and the test asserts both; if the decision
  is "not art", a test asserts the refusal names `art` and the page carries no plate (no empty frame).
- **Rewritten ask:** "Settle whether a body picture can be drawn: make the engine and the renderer agree, prove it on a
  fixture with no art facet, and revisit ADR-0078 §2 in the same commit if the answer changes it."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read `fields_of`, `pictures.py` and the plate path; write down what each considers a picture.
2. Build the fixture (title + image block, no facet) and record what the engine and the renderer each do today.
3. Decide: facet-only (documented) or body picture becomes art (implemented, with the renderer path proved).
4. Tests as the proof section says; if the decision is "art", revisit ADR-0078 §2 in the same commit.
5. Report which files changed and whether a page that used to print a plate now prints one differently.
## Progress
- 2026-11-11: opened from the ADR-0078 review (Q109 §2): the ADR said a picture block is art and
  the capability check says it is not.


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
