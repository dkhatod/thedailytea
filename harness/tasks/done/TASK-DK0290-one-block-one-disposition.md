---
id: TASK-DK0290
title: "One block, one disposition"
owner: "Dhruv Khatod"
branch: ""
base: "d0924e7a8b1bbcdb37fe11fedaeb03ac7f51ac33"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every block carries exactly one disposition. A block that is held is not also recorded as an unresolved seam, and no plan
states two different things about what happens to one block.

## Non-goals

- Whether the block should be held or printed (that is the trailer rule, `TASK-DK0286`).
- Any test assertion relaxed. The disposition accounting is right; the record is wrong.

## Definition

**Reading.** Found by running the **corrected** disposition test — which itself had a bug: it compared
`surface_plan(contract)`, whose default shape is **a4**, against the **phone** contract's exclusions, so a block joined on
A4 and held on phone read as a contradiction and the phone path was never exercised. With `surface_plan(contract,
shape=shape)` the phone check fires and exposes:

```
phone: block 49 carries BOTH segment.held AND exclusion.unresolved
assert set(run.blocks) & printed == set(run.blocks) & seams  ->  {46,47,48} != {46,47,48,49}
```

`holds()` correctly kept the hold (49 prints nowhere on phone), and the segmentation still records `exclusion.unresolved`
at 49. One block, two dispositions — the class `TASK-DK0287` closed for `held ∩ printed`, one layer up.

**Assumptions.** (1) A held block is excluded; an unresolved block is kept and prints; the two cannot both be true. (2) The
fix is a filter over `found.segmentation.gaps` at contract level, and every consumer of that list must be named before it
moves. (3) `contract.py` is at 1233/1239 — if it does not fit, extract; do not raise.

**Ambition.** Goal beyond the goal: **one block, one disposition** is an invariant a machine can check, and it makes the
whole trailer/held/unresolved machinery auditable in one sentence.

**Rewritten ask.** Make the disposition a function: for every block, exactly one of printed / excluded (with code) /
unresolved / held, asserted across every snapshot and both shapes, with the corrected disposition test green and no
assertion relaxed.

**Falsifiers.**

1. For every plan and shape: `held ∩ printed == {}`, `held ∩ unresolved == {}`, `unresolved ∩ excluded == {}`, and every
   block of every closing run appears in exactly one of the four sets.
2. `long-read` phone: block 49 is held **only**; blocks 46–48 are unresolved; nothing is both.
3. The corrected test (`surface_plan(contract, shape=shape)`) passes with no assertion relaxed, and the shape bug is named
   in the commit message as fixed.
4. A synthetic block that is genuinely kept-and-printing is `unresolved` only.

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

1. Reproduce the phone case from the contract directly.
2. Filter the unresolved seam at a held block; name every consumer of `gaps`.
3. Assert the four falsifiers on all snapshots and shapes.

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
