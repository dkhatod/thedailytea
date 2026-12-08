---
id: TASK-DK0293
title: "A deferred picture holds its place in the reading order"
owner: "Dhruv Khatod"
branch: ""
base: "1bd07a91e9b1cef6facda046cb2370fd5d513fba"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A picture that cannot print where it belongs prints at the next opportunity **before** any later block, or is recorded as
deferred past those blocks. It never overtakes text that follows it in the source.

## Non-goals

- The deferral rule itself (shrink / defer / plate stays).
- Re-recording the fact: `TASK-DK0284` already names it (`pagination.picture-passed`, `{block, page, passed, why}`).

## Definition

**Reading.** `TASK-DK0284` made the inversion **visible** — `long-read` block 6 (the wetlands picture) is passed by blocks
7 and 8 — and the falsifier it was given allowed a code to name why. The code now names it. But the reader still meets the
photograph **after** two paragraphs that come later in the source, which is a correctness defect, not a record-keeping one.
Confirmed on today's code by the stage trace: sheet 2 is `[8, 6]`, and 7/8 precede it on sheet 1.

**Assumptions.** (1) Source order is the reading-order contract; `ledger.drawn.order` exists for the drawn side. (2) A
deferred picture has two honest outcomes: hold its place (nothing after it prints until it does), or be recorded as
deferred past the blocks it passed **and** say so where a reader can see it. (3) Holding the place may cost a page; that is
acceptable, and cheaper than printing a story out of order.

**Ambition.** Goal beyond the goal: a reader can never meet material before something that preceded it — the strong form
of the rule, not a code that documents the violation.

**Rewritten ask.** Make the picture hold its place: when it does not fit, the following blocks wait with it rather than
jumping ahead. Where that costs a page, say so in the plan; where it is impossible (a picture taller than a page), the
deferral is named in the reader's furniture, not only in the record.

**Falsifiers.**

1. `long-read` A4: block 6 prints before block 7 — asserted on the plan's block order, not on a code.
2. Every printed plan: the sequence of block indices in page order is non-decreasing, with no exception.
3. A synthetic case (a picture that does not fit, followed by a paragraph) prints the picture first on the next page.
4. Page counts before/after are reported per snapshot and shape, with the pass, so the cost of ordering is visible.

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

1. Reproduce from the plan: block 6 after 7 and 8.
2. Hold the place: the following blocks wait for the picture rather than overtaking it.
3. Assert the order on every snapshot; report the page-count cost.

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
