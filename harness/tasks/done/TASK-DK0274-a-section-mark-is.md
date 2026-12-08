---
id: TASK-DK0274
title: "A section mark is a derived treatment, not a widened heading kind"
owner: "Dhruv Khatod"
branch: ""
base: "aee1b1e672d94ad1007c938af3acd5333bcbd623"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A numbered mark that is genuinely a section title prints as a heading, and one that is a numbered sentence or list item
does not. The original source kind is preserved; the treatment is **derived evidence**, held in one place, and the
paginator's break decision and the rendered type read that same derived treatment.

## Non-goals

- Promoting every `SECTION_MARK` match into a heading kind.
- Editing the source block's `kind`.
- Restyling the paper's hierarchy. This is one derived treatment, not a type system.

## Definition

**Reading.** Review agrees "1 — Sacred margins" should read as a section mark rather than body copy — and reproduces the
flaw in the obvious fix: `SECTION_MARK` also matches `1. The council approved the budget after a long debate.`, so
widening the heading kind would turn numbered prose into headings. The manager's proposed `(a)` was right in intent and
wrong in implementation.

**Assumptions.** (1) The block's source kind is evidence and stays as it is. (2) A derived treatment needs a stated
evidence reason, like every other decision in the engine. (3) A mark must not print twice (once as a mark, once as the
sentence it repeats).

**Ambition.** Goal beyond the goal: the page's hierarchy comes from what the source *is*, not from what its characters
look like. What a top practitioner would do: keep observation and treatment separate, and prove the false positive.

**Rewritten ask.** Derive a `section-mark` treatment from the source block (kind, shape, length, its relation to the
next block) with a structured reason, render it as a heading only when that reason holds, and have the paginator read the
same derived treatment so a break and a heading never disagree.

**Falsifiers.** (1) A genuine numbered title (`1 — Sacred margins`) renders as a heading, with its derived reason
recorded. (2) A numbered sentence and a numbered list item (`1. The council approved…`) do **not**. (3) The false-positive
boundary case — a numbered title with no following block — is one of the two, stated explicitly. (4) A mark never prints
twice.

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

1. Add the derived treatment with its reason, leaving the source `kind` untouched.
2. Point the type rendering and the paginator's break decision at that one derived value.
3. Rebuild and check the three cases in the plan output and the rendered DOM.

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
