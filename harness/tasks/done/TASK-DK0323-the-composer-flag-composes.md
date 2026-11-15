---
id: TASK-DK0323
title: "the composer flag composes one profile through the new engine"
owner: "Dhruv Khatod"
branch: ""
base: "3603d9dcb9e7b547c079ecb00c486019b51eca3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "dual"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** Rung 2 of the owner's cutover ladder (ADR-0072, option C — dual-run): one profile composes through the intent
engine; every other profile, and every archived edition, still composes and re-renders through the legacy path; a failure in
the new path falls back to the legacy path and **says why**.

**Assumptions.** (1) The reader already draws a plan at DEV (`/workbench/plan`); rung 2 does **not** need a reader change —
the edition keeps a `frozen_layout` the reader understands, and the plan is stored **beside** it as the new engine's record.
(2) `ComposeService.compose` is the only writer of an `editions` row, so the flag is read in exactly one place. (3) The flag is
a **profile setting** (`composer: legacy | intent`, default `legacy`), not an environment variable: the owner's own profile can
switch without a deploy.

**Rewritten ask.** Add a composer strategy: `services/compose_intent.py` (new module — `compose.py` is 732 lines, over the 700
ceiling, so it does not grow) builds the plan, audits it with `check_contract`/`reconciled`, adapts it to the layout the reader
expects, and returns the same `Composed`. `compose()` gains **one** call site. `composer_version` names which engine decided,
in both cases.

**Ambition.** Goal beyond the goal: a real day's material starts flowing through the new engine *this week*, so every page
defect arrives with a real edition attached — and the switch becomes a flag anyone can flip and flip back.

**Falsifiers.**

1. **Flag off is inert**: a composed edition's layout digest equals the same edition composed before the change (the legacy
   path is untouched, not merely still working).
2. **Flag on composes the new way**: `composer_version` names the intent engine, the plan is stored beside the layout, and a
   browser probe on the resulting edition shows the page count and reading order the **plan** states.
3. **The fallback is proven by injection**: monkeypatch the plan build to raise (and, separately, to return a plan that fails
   its audit) → the edition still writes, `composer_version` is legacy, and the edition records `composer.fell-back` with the
   reason. **This test must fail if the fallback is deleted** (test the test).
4. **One authority**: exactly one code path sets `composer_version` per edition; a grep-style test or an assertion on the
   `Composed` construction proves no second writer.
5. **Two profiles, one run**: the dev profile composes `intent`, a second profile composes `legacy`, in the same test, with no
   cross-talk in the settings read.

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

1. `services/compose_intent.py`: plan → audit → layout adapter → `Composed`. One call site in `compose.py`.
2. The profile setting + its migration + the settings surface row.
3. The four falsifiers, including the injected fallback and the digest-identical legacy check.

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
