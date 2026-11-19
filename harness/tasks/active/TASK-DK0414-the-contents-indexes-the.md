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

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** <what you assumed, and the interpretations you
  saw; say why you chose this one>
- **Questions asked:** <the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific>
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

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
