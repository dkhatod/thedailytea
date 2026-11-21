---
id: TASK-DK0414
title: "The contents indexes the active day and ends with air"
owner: "Dhruv Khatod"
branch: ""
base: "e196e6d36f3fb31e49ecdd07835d0c990ce720e0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

The contents page lists only the desks that print today, puts the quiet desks in one discreet note, and ends with intentional foot air on every captured desks day in both frames (design §14.7 as amended).

## Non-goals

No ledger work (DK0449 owns printed numbers) and no change to desk selection.

## Definition

- **Assumptions and readings:** Filled retroactively on 21 Nov 2026 by the r11 manager, at the owner's instruction ("continue"), from this file's own Progress record. The work was done in rounds r8-r9 against design §14.7 as amended.
- **Questions asked:** The owner set the amended §14.7 (active desks only, one quiet note) during r8; no further question was needed.
- **Beyond the ask:** State the day's shape in the contents' running head from the plan's own numbers, and make a thin day read as quiet rather than short.
- **Raw material:** Design §14.7, the captured desks days in both frames, `flow/furniture/desk_contents.py`.
- **Method and tools:** Page-plan box checks, measured fit fields, and contact-sheet review of every captured desks day.
- **Independent proof:** The reviewer's pass recorded in Progress, and box check 0 on every captured day and frame.
- **Rewritten ask:** Make the contents index the active day, note the quiet desks once, and end the page with intentional air in both frames.

Open follow-ups now belong to r11: the contents numbering gap (1, 3, 5) and printed-number truth go to TASK-DK0454 and TASK-DK0449.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

- 2026-11-18: Lane complete (no commit). Amended 14.7 implemented: active desks only, the
  quiet desks share one discreet note, and the page ends with 49-53 px of intentional foot
  air on every captured desks day, both frames (box check 0). Beyond the ask: the contents'
  running head states the day's shape ("In this edition · 3 desks · 43 min to read") from
  the plan's own numbers; thin days read as quiet days, not shortfalls. Two measured
  rejections on record (capped inter-entry air; pinned order note). Gap flagged, not
  invented: the watching day's plan states extent.read 0 while its row shows 7 min — an
  editor extent gap for the next facts round.

- 2026-11-18: Reviewer's new follow-ups for the next contents round: desk_contents.shape()
  counts desk.item_ids while the rows key off desk.empty — two "alive" predicates that can
  diverge, untested; the contents.shape and cover.desks labels are code defaults, not style
  data.

- 2026-11-19 (r9): LANE COMPLETE (no commit). The quiet contents is two zones — index
  rows and the quiet note at the head, minutes and order note at the foot, one measured
  field between them recorded as fit.contents_quiet_field (gaps the fixed 24 px step;
  live/heavy unchanged, max gap 81/50). The end page is the owner's ritual (capture
  64aa45a8): goodbye_words(schedule, now) composes the next slot's weekday and the
  schedule's opening time from the paper's own data (06:30 prints as 06:30, no or malformed
  schedule prints nothing), 36 px sentence, the mark, 48 px foot air, the field above
  recorded as fit.end_field (a4 256, phone 36 min). 10/10 red->green in
  test_curated_quiet_and_end.py; 138 targeted green. One parity red closed by the lane's
  continuation: the DK0411 precedent widened — _close_height subtracts the whole closing
  band (measured field + 36 px gap + mark) from the panel's own primitives, the
  browser-measured baseline untouched, the 3 px bound unchanged, heavy still exact.
  test_curated_furniture.py 70 green; contents/end/book/boxes 79 green; ruff+pyrefly
  clean. Optional follow-up named: a static goodbye line in the mockup + browser
  re-measure.

## Recall
### 2026-11-18T07:39:33+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
