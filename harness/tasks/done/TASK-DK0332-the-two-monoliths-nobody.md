---
id: TASK-DK0332
title: "the two monoliths nobody queued: measure.py and sources.py"
owner: "Dhruv Khatod"
branch: ""
base: "5eb838a100969b87656b342103c8f0a7c069ac64"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The size audit names **thirteen** files over the hard ceiling. Five of them already have split tasks (`DK0255`–`DK0259`).
Two production files have **none**, and they are the two that grew while nobody was looking: `measure.py` (741) and
`api/v1/sources.py` (749).

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `scripts/check_sizes.py` is green because every over-ceiling file carries a *budget*, and a budget means "may not
grow". That is the correct gate for a file nobody is touching. It is the wrong state for a file that is **over the architecture's
own ceiling with no plan to leave it** — the ceiling is the signal to design a module, not a number to grandfather.

**Assumptions.** (1) `measure.py` has more than one job: it measures block heights **and** it knows the text kinds that measure
differently — the second half belongs beside the type it describes. (2) `sources.py` is an API module doing request parsing,
validation and persistence in one file; the split is by **layer**, not by feature. (3) Neither split may change behaviour: the
oracle is byte-identical output for the first, and identical HTTP responses for the second.

**Rewritten ask.** Two commits, one per file, each extracting **one responsibility** with a narrow typed interface, both ending
**under the ceiling** with the budget retired (not lowered). Behaviour proved unchanged: `measure.py`'s split is verified by
identical plan bytes on a rebuilt snapshot; `sources.py`'s by identical responses for its existing tests.

**Ambition.** Goal beyond the goal: the two files stop being exceptions to a rule the repo enforces, so the next ceiling failure
is a signal rather than a review argument.

**Falsifiers.**

1. Both files are **under 700 lines** and their entries are **removed** from the budget table (a retired budget, not a raised
   one).
2. `measure.py`: the rebuilt plan for one snapshot is **byte-identical** before and after — the hash oracle, not an inspection.
3. `sources.py`: every existing test for the endpoint set passes untouched, and the split names one responsibility per module in
   a line of prose each.
4. No new public name appears in more than one module (the repo has **zero** such names today; keep it zero).
5. `lint-imports` keeps 5/5 and `check_dead_names` adds no advisory.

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

1. Read both files and their callers before cutting; name the responsibilities in one line each.
2. Split measure.py first (smaller, and the hash oracle is exact).
3. Split sources.py by layer; prove with its existing tests.
4. Retire both budgets; run the four gates.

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
