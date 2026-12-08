---
id: TASK-DK0272
title: "A device occurrence carries its own placement decision"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A second occurrence of a display device is impossible without a decision that names it. When a page is split, a fold
merges, or a repeat is re-placed, the occurrence either carries its own structured reason for *that* page, or the plan
is refused.

## Non-goals

- Choosing which page should own a device. That is the split's rule (the page holding the source block), and the fix is
  in flight with another agent.
- Restyling devices.

## Definition

**Reading.** The reviewer's closing sentence is the finding: "the duplicated quote was visible in the plan and DOM,
but the split made a second device occurrence without an intentional placement decision." The witness can see a count
mismatch between ledger and drawing; it cannot yet see a *copy* that was never decided, because a copied occurrence
carries whatever reason its original carried.

**Assumptions.** (1) `Fitted.repeats` will carry its source block once the in-flight split fix lands, so an occurrence
can be attributed. (2) The register already has adjacent codes (`ledger.drawn.repeat-extra`, `repeat-not-in-source`);
this task adds the missing one rather than widening those.

**Ambition.** Goal beyond the goal: the chain rejects a *decision that was never made*, not only a decision that was
made wrongly. What a top practitioner would do: require every printed occurrence to name its cause, the way every page
break already does.

**Rewritten ask.** Give each device occurrence on a page a structured reason (which block it prints, why it is on
*this* page), and refuse a plan in which two pages carry an occurrence of the same device without distinct reasons.

**Falsifier.** A test takes a page with one device and two owners, splits it, and the contract either refuses the plan
or records a distinct reason per occurrence; a second test asserts the code is declared in the module's code tuple.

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
1.
2.
3.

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
