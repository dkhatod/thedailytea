---
id: TASK-DK0275
title: "A photo credit is not a link line"
owner: "Dhruv Khatod"
branch: ""
base: "0ada00b05c617bffc8c770563865da504e30d700"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A photograph's credit line prints with its picture. `LINK_LINE` does not decide that a caption is a link line, and no
`boundary.closing` extent changes.

## Non-goals

- Changing `_closing_run` or any boundary extent. DK0270's rule is that the boundary was not what was wrong.
- Widening `LINK_LINE` to two separators: that also stops `YouTube | Apple` being a boundary, which is an extent change.
- Deciding whether a real link line is promotional. That is `TASK-DK0273`'s evidence and a separate suitability decision.

## Definition

**Reading.** Two blocks, both confirmed by the reviewer when item-26 is composed as the lead: block 8
`In her natural habitat | Getty` and block 11 `Regrettable circumstances | Getty`. One pipe satisfies `LINK_LINE`, so the
closing run at 8–13 opens there — pre-existing — and under DK0270's per-block rule the caption is now **excluded** as
furniture, where it used to print. It is invisible in the artifacts because item-26 is not a lead; the same shape in a
lead's body drops a caption.

**Assumptions.** (1) A credit is the publisher's attribution of a picture, not the platform's furniture. (2) The anchored
vocabularies stay single-copy. (3) A veto is cheaper than a new boundary.

**Ambition.** Goal beyond the goal: attribution survives the composer, so the paper is honest about whose picture it is.

**Rewritten ask.** Keep `LINK_LINE`'s extent decisions as they are and give the per-block disposition one veto: a block
that carries a credit signal is not furniture. Decide the signal on the corpus, not on one caption, and list every
`|`-block in the four snapshots with its disposition before and after.

**Falsifier.** `long-read` item-26 blocks 8 **and 11** print and appear in no exclusion; `image-heavy` item-03 block 30 still leaves
as a link line; no `boundary.closing` extent changes in any snapshot; and the corpus table (every `|`-block, before and
after) is in the task's Artifacts.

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

1. List every `|`-block in the four snapshots, with its current disposition.
2. Add the credit veto where the per-block disposition is decided (`intent/trailer.py`), not in `LINK_LINE`.
3. Re-run the corpus table and assert the falsifier.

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
