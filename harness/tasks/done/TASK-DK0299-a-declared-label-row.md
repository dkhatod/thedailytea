---
id: TASK-DK0299
title: "A declared label row stops the measured round binding"
owner: "Dhruv Khatod"
branch: ""
base: "f50d97406a56dabf6f5db33f09ca01ad6cb17f07"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A measured round binds on today's plan and today's surface. The DOM rows a page draws are matched to the plan's blocks,
fragments and devices — including a plan-declared label row — so `--measured` measures instead of refusing.

## Non-goals

- Weakening the digest binding (`TASK-DK0292`): the digests match here, and that guard stays.
- A rendering change. The surface draws what the plan declares.

## Definition

**Reading.** After the multi-item loop landed, a full measure round refuses on **five of eight shapes** with a message
that is *not* about digests:

```
long-read a4: --measured cannot bind dom-1440.json — head: no plan page draws these blocks,
fragments and devices together. The DOM drew plan 1ffd8bdea270 …; plan-a4.json stands at
1ffd8bdea270.
```

**The digests are equal.** So `TASK-DK0292`'s guard is satisfied and the refusal comes from a deeper matcher: the DOM's
per-page rows cannot be matched to any plan page's block set. Every shape that refuses says `head:` or `blocks:` — the two
fields the matcher compares — and the same round worked before the loop and the publisher label landed.

**Assumptions.** (1) The plan is the author of what a page draws, so a row that appears in both must match on identity, not
on count. (2) The newest row-producing changes are the suspects: `DK0288`'s `material_label` on the first row of a labelled
run, and the loop's per-item identities. (3) The refusal is correct to exist — a measured round that silently fell back is
what `DK0292` removed.

**Ambition.** Goal beyond the goal: the drawing and the plan can always be paired, and when they cannot, the message names
the row that did not match — not only the page.

**Rewritten ask.** Find the row that stops the match, fix the matcher (or the plan's declaration of that row), and make
`--measured` succeed on all eight shapes with the digests still bound. The refusal message should name the offending row.

**Falsifiers.**

1. Before: the refusal is reproduced on all five shapes with its `head:`/`blocks:` reason, pasted.
2. After: `--measured` succeeds on **all eight** shapes and reports the heights it bound (a count).
3. The offending row is named in the report (which page, which row, which field), and a test pins it so a future label
   row cannot silently stop a round.
4. `TASK-DK0292`'s refusal still fires on a genuinely stale DOM (change the plan by one byte and watch it refuse).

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

1. Reproduce; dump the DOM page's rows beside the plan page's blocks for the first refusing shape.
2. Fix the matcher or the declaration; name the row in the message.
3. Run the round on all eight shapes; report bound counts and page counts per shape with the pass.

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
