---
id: TASK-DK0306
title: "The measured pass writes page ranges that disagree with its own charge"
owner: "Dhruv Khatod"
branch: ""
base: "fb2256986c03209799c907a57bde1147e2d7b81e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A measured build writes a plan whose page `ranges` cover exactly the blocks its `used_px` charges. The drawn page and the plan
agree about how many rows a page carries, on every shape.

## Non-goals

- Whether heights are right; this is about the page's **block ranges** versus its charge.
- The whole-story rule, the banker, or the estimate pass, which is correct today.

## Definition

**Reading.** The owner opened the surface and reported *"massive gaps now on every page."* Measured on
`harness-local/slice/out/long-read/plan-a4.json` after a `measure-round.sh`:

| pass | pages | page 1 ranges | page 1 `used_px` | drawn rows |
|---|---|---|---|---|
| **estimate** (`build.py long-read`) | 16 | `(0,5), (7,9)` | 570.0 | 8 |
| **measured** (`build.py --measured`) | 14 | **`(0,2)`** | **565.2** | **2** |

So the measured pass writes a page that **charges 565px and covers two blocks** — the browser draws those two rows (~158px) and
leaves 700px of white. The profile of the measured plan: `p1 (0,2) 565`, `p2 (2,4) 757`, `p3 (4,5),(6,7) 788`, `p4 (7,9) 784`.
The ranges walk two blocks at a time while the charge is computed from something else, and the drawing follows the ranges.

**Assumptions.** (1) `ranges` is the authority for what a page prints — the surface, the ledger and the audits all read it.
(2) The estimate pass is correct, so the defect is in the measured path's handling of heights (`measured_from_dom` →
`build_intent(heights=…)`), which changed shape in `TASK-DK0299` step 1 (`item → block → px`, adapted at the top). (3) A plan
that charges more than it covers is the same class as every other record/reality split this cycle.

**Ambition.** Goal beyond the goal: a measured plan and a drawn page cannot disagree about how much a page holds — the
invariant, not the instance.

**Rewritten ask.** Find why the measured pass produces 2-block ranges with a full charge, fix it, and assert the invariant: for
every page, the union of its `ranges` is the block set its `used_px` charges, on both passes and both shapes.

**Falsifiers.**

1. The measured plan's page 1 covers what it charges: `ranges` blocks sum to `used_px` within a row's tolerance, and the drawn
   rows match — 8 rows, not 2.
2. The invariant holds for **every page of every plan** on both passes, as an assertion.
3. The estimate plans are byte-identical before and after the fix (the six one-item digests included).
4. Page counts per snapshot and shape are reported with the pass, before and after.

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

1. Reproduce: estimate vs measured on long-read A4, page by page.
2. Trace the measured heights into `place_item`'s ranges; find where the charge and the ranges diverge.
3. Assert the invariant across all plans and both passes.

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
