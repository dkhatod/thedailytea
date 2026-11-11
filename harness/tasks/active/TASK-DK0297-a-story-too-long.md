---
id: TASK-DK0297
title: "A story too long to print gets a brief that opens in the reader"
owner: "Dhruv Khatod"
branch: ""
base: "5ce068b76ae615ddbd2259bde468d46be1686d30"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A story the paper cannot print in full still reaches the reader as one **brief** — title, its stated deck or summary, and a
link that opens the article in the reader. Nothing the day carried is invisible.

## Non-goals

- Printing part of it as a teaser with invented copy. The brief carries the source's own words or nothing.
- The reader's article view (it exists); this task links to it.
- The lead cap itself (`TASK-DK0296`).

## Definition

**Reading.** Owner, 2026-11-11, after the loop's first table: *"if a story is that long and will never be shown otherwise, it
can be shown in a brief to showcase it — and can be clicked and opened online in the reader."* Today a story that does not fit
is held with a reason (`held.not-in-this-edition {pages: 13, budget: 16}`) and the reader never learns it existed. The paper
knows the title and the summary; it prints neither.

The existing shape to reuse: `ADR-0053` — *a pointer is one index line*; the briefs page role and `LOOKS`' brief block
already exist, and the reader already opens an article by id.

**Assumptions.** (1) A brief is **material**, not furniture: the title, the deck/summary the source states, and a link.
(2) It is never invented copy — the same rule as `DK0288`'s label and the video-description ruling. (3) A held story with a
brief is still **held** for accounting; the brief is how the reader meets it, not a claim that it printed.

**Ambition.** Goal beyond the goal: no story the day carried is invisible, and the paper can be honest about what it could
not fit — the "not in this edition" page becomes a set of doors.

**Rewritten ask.** For every item held for reason of length, print one brief on the briefs page (or the close page when there
is no briefs page): its own title, its own stated summary/deck, and a link the reader opens. Record the brief as a material
row with the link, and keep the item's held reason intact.

**Falsifiers.**

1. A held-for-length item appears as exactly one brief with its own title and its own words; the brief's text is a verbatim
   substring of the source's title/summary, asserted.
2. The link is the item's own URL, and the plan states it; nothing is invented when the source states no summary (the brief
   carries the title and the link and says the summary is absent).
3. The item's held record is unchanged — printing a brief is not printing the item.
4. The close page still says what it says, and a page's head still names the piece it opens.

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

1. Confirm the briefs page role and the brief look can carry a title, a stated summary and a link.
2. Emit one brief per held-for-length item, with the verbatim assertion.
3 . Assert the four falsifiers; report what the briefs page costs in pages.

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
