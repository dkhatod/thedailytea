---
id: TASK-DK0295
title: "Field Notes has broadside's type scale"
owner: "Dhruv Khatod"
branch: ""
base: "f00e82ff60f35372d13d47b9fba17cec4abbfcd5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Each stance's `[type]` scale is derived from **its own** direction sheet. Two stances of the same material differ in
voice — type included — and not only in ink.

## Non-goals

- The surface's rendering path (it reads the tokens correctly; `scripts/slice/stance_tokens.py`).
- The page model's phone reserve (`synthetic` 880/844 and `image-heavy` 846/844 overflow because one scale runs on a
  358px column) — a separate measurement.
- A third stance.

## Definition

**Reading.** `scripts/slice/stance_tokens.py` emits one CSS block per stance, and the tests pin both halves: what must
differ (ink, paper, measure, columns, page kinds, devices) and what must not (a token is a function of its file, not a
constant). **Falsifier 5 — two stances, one plan, visibly different in type — could not be met, and it is the data, not
the code**: `broadside.toml` and `field-notes.toml` carry **byte-identical `[type]` blocks** (10.5 / 13.5 / 15 / 18 / 24 /
30 / 46 / 68 / 104 / 112). So the two voices differ in ink, measure, columns, allowed pages and devices — and share a
type scale.

That matters because Broadside's own thesis is *"type is the picture"*. Two stances that share the picture are one stance
with two colourways.

**Assumptions.** (1) The five directions are the evidence: their type extremes were measured (`104`, `98`, `46`, `40`, `66`,
`13.5`) and they differ per sheet. (2) A type scale is a design decision, so this task proposes from the sheets and asks
before it lands. (3) `typography.py` keeps the step names and the grid; the stance keeps the numbers.

**Ambition.** Goal beyond the goal: a reader could tell which paper they are holding with the colour ignored — the same
test a magazine passes at arm's length.

**Rewritten ask.** Read each direction sheet's own type, write `field-notes`' `[type]` from it, and prove the difference
survives the surface: the same plan drawn under both stances differs in at least three type roles, asserted as computed
values. Keep `broadside` as it is unless a sheet says otherwise.

**Falsifiers.**

1. The two stances' `[type]` blocks differ in at least three roles, each traced to a sheet number in a comment.
2. The surface emits different computed values for those roles under the two stances, asserted.
3. The stance is still a function of its file (a synthetic stance with a changed step produces that step).
4. No page overflow is introduced on A4; the phone reserve question stays named, not fixed.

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

1. Read the five sheets' type extremes and pick Field Notes' own scale.
2. Write it, with the sheet number beside each value.
3. Assert the three-role difference through the token emitter; report the phone reserve separately.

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
