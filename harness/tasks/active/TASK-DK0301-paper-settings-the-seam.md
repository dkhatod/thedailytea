---
id: TASK-DK0301
title: "Paper settings: the seam between what the owner sets and what the engine composes"
owner: "Dhruv Khatod"
branch: ""
base: "eb6b19d446cac04dbca401c787a1470532b937d7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A design note that names the seam between **what the owner sets** and **what the engine composes**: which settings the
paper takes, how each reaches the contract, and what the plan records so a reader can see whose choice it was.

## Non-goals

- Writing code. This is a design note with a decision table.
- Reader appearance (font, theme, thumbnails) — client-side, already works, and it must keep working on top of a plan.
- Media settings (video, audio). `TASK-DK0302` covers the block model they need.

## Definition

**Reading.** There are three settings layers today and **they do not meet**:

| layer | where it lives | what it reaches |
|---|---|---|
| reader appearance (font, theme, thumbnails) | `frontend/src/lib/reader/ReaderAppearance.svelte` + `settings.ts` | the reader, client-side, per user |
| profile/paper settings (sections, window — now 30d, muted sources) | `profiles.layout` (jsonb) | the **legacy** composer (`services/compose.py`, v8) and selection |
| block/look settings (ADR-0076 intent: look, width, max) | block settings on editions | the **legacy** composer |

`build_intent(material, shape=…, sequence=…, stance=…)` reads **none of them**. So today the owner's settings and the new
engine are disjoint: the engine composes what the material and the stance say, and the profile's knobs never touch it.

**Assumptions.** (1) ADR-0071's three authorities hold — the material decides, the stance decides, the owner **pins** — and a
setting is either an *input* to a decision or a *pin* on an outcome; nothing else. (2) A setting earns its place only if it
changes a perceivable outcome, has a good default, and is explainable in one sentence (the project's rule). (3) The plan must
record who decided what, in the same `{kind, code, params}` shape as every other decision.

**Ambition.** Goal beyond the goal: the owner can sit down, set the paper and see the change — and the plan says *that was
your pin* rather than pretending the material chose it.

**Rewritten ask.** Propose the minimal setting set that matters, each with: what it changes, its default, where it enters
the contract, and what the plan records. Name the ones to **refuse** (too fine, already implied, or a stance's job) with the
reason. Say what must exist in the composer before a setting can work — the page range interacts with placement, the columns
setting with `DK0298`, the stance pick with `voice.py`.

**Falsifiers.**

1. Every proposed setting changes a plan field a reader can see, and the note says which field.
2. Every setting names its default and a one-sentence explanation.
3. The note lists refused settings with reasons, and at least one is refused because it is the stance's job.
4. It says what the owner's **pin** does that a setting cannot — and whether a pin can be overridden by the sequence.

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

1. Read the three layers and the intent entry point; list every knob and where it stops.
2. Write the decision table (setting → changes → default → enters at → recorded as).
3. List refusals, then the composer prerequisites in dependency order.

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
