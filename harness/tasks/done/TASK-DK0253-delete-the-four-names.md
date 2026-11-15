---
id: TASK-DK0253
title: "Delete the four names the sweep proved dead"
owner: "Dhruv Khatod"
branch: ""
base: "dc26d3ceffbb5132f117995ecd74e88fd232bf3c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Four names the dead-name sweep proved are defined and referenced by nothing are deleted, and the one that hides a
second rule is folded instead: `pointer_headline` (dead, while `look_measure.py` inlines the same pointer row and never
clips its text), `DEFAULT_MEASURE` (the stance loader refuses a missing `[measure]` by design, so the fallback is
unreachable), `SHAPES` (a declared set nothing validates against) and `decided` (a register query with no reader, and the
name a regex sweep gets wrong: 57 of its 58 textual occurrences are a different `decided`).

## Non-goals

No new measurement rule, no stance change, no widening of the sweep to plain constants (Q100 §4: a sweep earns
its scope from a defect it found). It does not touch `pagination.py` (`WIDOW_FILL_SHARE`, `heights_from` are frozen behind
DK0244) or `contract.py`/`plan.py`/`report.py` (another task's files).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** `scripts/check_dead_names.py` is now a gate, and these four are the residue it prints
  with a register row rather than a deletion. The interesting one is `pointer_headline`: it is dead **because** a second
  implementation of the same measurement lives inline in `look_measure.py`, which is a dupe, not a tidy-up.
- **Questions asked:** the agent asked whether to widen the sweep and whether it may delete inside `pagination.py`; the
  answers are in Q100 — not yet, and no (that file is in flight).
- **Beyond the ask:** a professional would ask **which of the two pointer measurements is right** before deleting either:
  the dead constant clips a pointer row, the live code does not. If the live one is the intended rule, the constant goes and
  a test pins "a pointer row is not clipped"; if the constant was right, the live code has a real defect and this task is a
  bug fix wearing a cleanup's clothes. Say which before deleting.
- **Raw material:** `scripts/check_dead_names.py` (the register rows `pointer_headline`, `DEFAULT_MEASURE`, `SHAPES`,
  `decided`), `backend/app/composition/page_measure.py:62`, `page_contract.py`, `look_measure.py:96`,
  `stance/typography.py:288`, `stance/stance_file._measure`, `intent/profile.py:99`, `intent/vocabulary.py:618`, and
  `backend/tests/test_composition_dead_names.py` (the gate that must stay green).
- **Independent proof:** the dead-name gate green after each deletion; one test for the pointer decision (clipped or not,
  named); and a `git grep` printed in the report showing each name's only remaining occurrence is its own history.
- **Rewritten ask:** "Delete the four names nothing calls, decide which of the two pointer measurements is the rule and
  make the other go with a test, and leave the sweep's scope unchanged."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read both pointer implementations and decide which is the rule; write the decision in this task before deleting.
2. Delete `pointer_headline` (or fold it) with a test that pins the surviving rule.
3. Delete `DEFAULT_MEASURE`, `SHAPES`, `decided`, with the register rows satisfied (`REMOVE`).
4. Run the dead-name gate and the composition suite; report both counts.
5. No budget change: deletions shrink files.


## Progress
- 2026-11-11: opened from the dead-name gate (DK0248). Four names defined and called by nobody;
  one of them hides a duplicate of a live measurement.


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
