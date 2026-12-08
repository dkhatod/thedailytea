---
id: TASK-DK0330
title: "the banker serves the reading, not the empty rectangle"
owner: "Dhruv Khatod"
branch: ""
base: "e6b74c55de89944071aa484f7cd26b462be7ba27"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A page that ends early is **decided**, not merely unfilled. The composer considers four things **in order**, and a device is
the second-to-last resort rather than the reflex.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** ADR-0071 amendment 01 §3. A banker that reaches for a pull quote, statistic or margin note whenever a page has a
hole makes the layout look full and the paper worse: it rewards finding something that **consumes** space instead of the best
way to present the material. So the order is fixed, and it is an **order, not a menu**:

1. **Can the current material be laid out better** without harming reading?
2. **Can a valid opening of the next story fit** — if the section and ordering rules permit it? *(The page-10 case: a story ends
   at 30% and the next starts a page later, 905px of sheet unused. The answer is text, not a quote.)*
3. **Is there a material-grounded treatment that genuinely improves this page?**
4. **Or is the short page a legitimate consequence** — and can the paper state why?

A pull quote is there because it is a good editorial second glance, not because its height balances a column.

**Assumptions.** (1) Step 2 is a **two-pass cut** and it comes before any device: the edition places its stories, then a page
that finished its story may take the next story's head plus N lines. (2) Every step records its reason, so a short page names
its cause (`break.source-exhausted`, `short-for-material`, `page.paced-short`) rather than leaving air unexplained. (3) A
deliberate quiet page is legal (ADR-0060) and must be distinguishable from an unexplained hole. (4) **No gesture budget**: a
gesture needs a job and a reason, and repetition across an edition deserves review — never a quota.

**Rewritten ask.** Implement the four-step order at the point where a page's remainder is decided, with step 2 as a real pass
(not a heuristic), and record which step decided each page. Then the paper can say, for every short page, which of the four
answers it gave — and a reader can tell a resting page from a hole.

**Ambition.** Goal beyond the goal: no page is short because the engine ran out of ideas; every short page is either filled with
what belongs there or explained in one sentence.

**Falsifiers.**

1. **Page 10 is filled by step 2**: `long-read` A4's 905px gap after a story ends carries the next story's head and at least N
   lines, or records `break.segment-start` with the pages the story needed and why it could not start there.
2. **No short page is unexplained**: every page whose text ends below ~85% of its room carries one of the four step codes with
   its parameters, and a page that carries none is a failure of the task (not of the paper).
3. **A device never fills a hole by itself**: a pull quote or note is placed only with a reason that names what it adds
   editorially, and a page whose only reason would be "it balances the column" gets step 4 instead.
4. **A deliberate quiet page stays quiet**: a fixture whose material is spent prints a short page with `page.paced-short`, and no
   device is invented for it.
5. **Test the test**: delete step 2 and falsifier 1 goes red; delete the step-4 record and falsifier 2 goes red.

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

1. Read `TASK-DK0271`'s diagnosis first — it measures the cause per page, and it is this task's evidence.
2. Step 2 as a pass: the two-pass cut, before any device.
3. The record: four codes, one per step, with parameters.
4. The five falsifiers, with the page-10 case as the headline.
5. No gesture quota anywhere; a gesture's reason is editorial, never geometric.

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
