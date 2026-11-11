---
id: TASK-DK0328
title: "page.unbalanced compares two fields that are always equal"
owner: "Dhruv Khatod"
branch: ""
base: "1e392ecd4ca07f390052bff670e9a8e4b73ae6ec"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`page.unbalanced` can never fire. Its guard compares two fields that are always equal, so the register carries a code
claiming a check the paper does not have — and the imbalance it names is the defect a reader sees.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `contract.py` decides `page.unbalanced` on `page_box.content_w - page_box.text_w > 1`. Measured on both shapes the
engine builds: A4 `text_w` 657.6 / `content_w` 657.6, phone 358 / 358. **The condition is never true for any material.** A
counterexample is impossible without changing the guard.

The field that actually narrows on a multi-column page is `measure_w`, set by `derive_body_grid` — a reading page's body is
two columns inside a wider content box, and `text_w` is not the number that shrinks.

**Assumptions.** (1) The code's *meaning* is right and its *comparison* is wrong: an unbalanced page is one whose text does not
use the width its box allows. (2) The fix is a comparison, not a new policy: `content_w` against the width the text is
actually set in (`measure_w`, or the drawn body width the grid states). (3) **A guard that can never fire is a false statement
about the code** — the same class as the four emitterless register rows.

**Rewritten ask.** Point the guard at the field that narrows. Then prove it both ways: a fixture with a body grid narrower
than its content box (the multi-column reading page) **fires** `page.unbalanced` with the actual numbers; a page whose text uses
its width, and a `close` page (excluded today), **do not**.

**Ambition.** Goal beyond the goal: the paper gains a working detector for the air the owner keeps seeing — a page that leaves
width unused becomes a stated reason instead of an absence.

**Falsifiers.**

1. A reading page whose body grid is narrower than its content box carries `page.unbalanced` with both widths in params.
2. A page whose body fills its content box does **not** fire.
3. A `close` page still does not fire (the existing exclusion is deliberate).
4. **Mutation**: delete the branch and falsifier 1 goes red; restore and it goes green.
5. The register row moves from `missing` to `exercised` with the test named.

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

1. Read `contract.py`'s `page.unbalanced` and `derive_body_grid` before changing either; the file is the pin agent's until it
   lands, so this waits for a quiet `contract.py`.
2. Change the comparison, not the policy.
3. The four falsifiers plus the register flip.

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
