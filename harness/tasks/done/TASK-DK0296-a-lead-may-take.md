---
id: TASK-DK0296
title: "A lead may take half the edition, not the edition"
owner: "Dhruv Khatod"
branch: ""
base: "5ce068b76ae615ddbd2259bde468d46be1686d30"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The lead takes at most **half the edition's pages**. A long lead jumps to a later page rather than consuming the paper, so a
dense day prints three stories instead of one.

## Non-goals

- What happens to the text a capped lead no longer prints — that is `TASK-DK0297` (a brief that opens in the reader).
- The ceiling itself (4–16, owner-decided), and the phone's share.

## Definition

**Reading.** The loop landed (`5ce068b`) and printed `long-read` A4 at **14 pages with 2 of 4 stories**: the lead took
**10**, one story joined it, and two were held with named reasons — `held.lead-fills {pages: 10, budget: 16}` and
`held.not-in-this-edition {pages: 13, budget: 16}`. On phone the lead alone is **18 pages**, so the ceiling admits nothing
else. The owner's decision, 2026-11-11: **a lead may take half the edition, not the edition** — the newspaper rule, the lead
gets the front and a jump.

**Assumptions.** (1) "Half" means half the ceiling in pages, rounded down, computed before placement so the record can state
it. (2) A capped lead is **not** truncated silently: it continues on a later page (a jump), and the plan says where. (3) A
story that cannot fit *at all* after the lead is capped is held with a named reason, and `TASK-DK0297` is what shows it to
the reader.

**Ambition.** Goal beyond the goal: the paper is a *paper*, not a long read with a tail — several stories, one lead, and no
story able to eat the day.

**Rewritten ask.** Compute the lead's share (half the ceiling), place the lead up to it, continue it after the other
stories (a jump with a cue), then place the rest until the ceiling. Report pages per story and the held set with reasons.

**Falsifiers.**

1. `long-read` A4: the lead takes **≤ 8 of 16** pages, and **at least 3** of its 4 stories print or are named as held with a
   reason that is not `held.lead-fills`.
2. The capped lead continues on a later page, with a cue naming both pages, and nothing of its text is dropped.
3. A story that still does not fit is held with a reason naming the page cost it needed.
4. Phone: the lead's share is the same fraction, and the report says what that admits.
5. Page counts before/after per snapshot and shape, with the pass.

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

1. Compute the share before placement; place the lead up to it and continue it later.
2. Place the other stories; hold what does not fit with the page cost named.
3. Assert the five falsifiers; report the table.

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
