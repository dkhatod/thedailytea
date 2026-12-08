---
id: TASK-DK0365
title: "Remove the intent composer and the workbench"
owner: "Dhruv Khatod"
branch: ""
base: "2fbc91ee2d2880a9ac6a70b9ceb589c66676c0f4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-14"
updated: "2026-11-14"
---

## Goal

The intent composer, its stance data, its adapters, the workbench and slice tooling, the handoff check, and the tests of only those are gone. The legacy composer still composes an edition end to end. The set of failing checks in `make verify-fast` is a subset of the set before the removal.

## Non-goals

No migration or database column. No change to the legacy composer's behaviour, the reader, or the settings screen. No new code for the curated edition.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner said "do removals" and allowed deleting tests and larger changes on this branch. I chose the removal that the running product cannot notice: a scout found that nothing in the product sets `profiles.composer`, so the intent engine is never selected. The legacy composer, the old page renderer and the old settings screen stay until cut-over because they are what runs today.
- **Questions asked:** Commit a checkpoint first (yes, `2fbc91ee`). Delete the old manager handoff and its check (yes).
- **Beyond the ask:** Remove in ordered groups with the gate after each, so a red can be placed; move expired documents to the archive once no code names them.
- **Raw material:** The code, `build-seams-dk0363.md` §4 and §8, `codebase-map-dk0363.md` §4.
- **Method and tools:** One DeepSeek delegate from `harness-local/agent-workflow/handoffs/DK0365-early-removal-brief.md`: baseline, trace importers, delete in order, gate after each group.
- **Independent proof:** `make verify-fast` and Vitest before and after; the existing legacy end-to-end compose test before and after.
- **Rewritten ask:** Remove the unselected second composer and its tooling without changing what the product does, and prove it with the gate.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The running product (legacy compose path and reader) is unchanged; agents no longer meet the intent engine.
- **Plausible failure:** A shared module removed with the engine; a test of kept behaviour deleted to get green; a path named in config or CI left dangling.
- **Falsifier:** The gate's failing set after must be a subset of before; the legacy end-to-end compose test must pass before and after; the manager reads the list of deleted tests.

## Plan
1. Delegate removes in the brief's order and reports.
2. Manager reviews the diff, the deleted tests and the gate results, then reruns the gate.
3. Manager commits, and records what remains for cut-over.

## Progress
- 2026-11-13: Checkpoint commit `2fbc91ee` made first. Delegate dispatched.
- 2026-11-13: Delegate reported 334 files and about 92,900 lines removed, 6 expired documents moved to `docs/archive/`. Manager checks on the result: every one of the 93 deleted backend test files imports removed code or is a helper or the slice-script test (checked against HEAD by grep); `pytest backend/tests harness/tests -m "not slow"` gives 1 failed, 1562 passed, 6 skipped (the one failure, `test_composition_dead_names`, is in the delegate's baseline; the manager did not rerun the baseline); `test_compose_service.py` 32 passed; `ruff check .` passes; `lint-imports` 5 kept, 0 broken; Vitest 1408 passed. Not rerun by the manager: pyrefly (delegate reports 2 errors, both in its baseline of 28), svelte-check, Playwright (delegate reports 3 failed, identical at clean HEAD). Left for cut-over: `composer_record.py`, `pin_refusals.py`, `scripts/editorial_experiment/`, two unused fields in `layout/types.ts`, and stale comments the delegate listed.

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
