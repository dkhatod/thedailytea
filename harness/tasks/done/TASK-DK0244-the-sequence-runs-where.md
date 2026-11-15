---
id: TASK-DK0244
title: "The sequence runs where the witness is"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`plan_sequence` runs on the **slice path**, so the sequence is measured rather than merely tested. Done means
`slice_report` plans a sequence per shape from the day's profiles and the chosen stance, `build_intent(sequence=…)` takes
it, the plan **records** it (`plan["sequence"] = [{role, item, reason}]`, plus each page's `role`/`refused`), the
`geometry` record states the **reserve table by role** it used, and the register's `page.earned` moves from `PROPOSED` to
`OBSERVED` on the first bound artifact.

## Non-goals

No new archetype, no banker, no reader change, no second stance. It does not change the fallback for callers
that pass no sequence (all 176 of them stay byte-identical), and it does not plan one sequence for both shapes — that is the
index-handoff defect wearing a different coat.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The question was whether the sequence is meant to run on the slice path or only in
  a product path that does not exist. Read against the code, there is no product path: `plan_sequence` has no caller outside
  tests and `slice_report` never plans one, so every real build takes `build_intent(sequence=None)` and the fallback roles.
  The slice is the only path with a witness (plan → surface → measured DOM → manifest → gate), so it is the only place a
  sequence decision can be *measured* rather than asserted. Reading chosen: run it there, and record it.
- **Questions asked:** the agent asked three (this, the schema gate, the reserve). Answers are in Q94–Q96: run it per
  shape; `schema` becomes a gate (DK0233); the reserve is stated once under `geometry`. A failing sequence fails the build
  by name — the fallback is for callers with no sequence, not for a sequence that could not be planned.
- **Beyond the ask:** a professional would make the plan **reconstruct the decision**: a reader should be able to compare
  the proposed role for each item with the role each page actually carries, and see the refusal when they differ. That is
  three lines in the plan and it turns "the sequence ran" into "the sequence and the pages agreed, or said why not".
- **Raw material:** `intent/pages.py` (`plan_sequence`), `intent/report.py` (`slice_report`), `intent/contract.py`
  (`build_intent(sequence=…)` and its fallback), `intent/furniture.py` (the reserve), `intent/plan.py` (the plan record),
  `scripts/slice/build.py`, the two stance TOMLs, `harness-local/slice/out/*` (what a bound artifact looks like), and
  `vocabulary.py` (the `page.earned` row to move).
- **Method and tools:** plan per shape inside `slice_report`; pass the sequence; record it and the reserve table; then run
  the build and check the register's `observed` direction binds — evidence, not a row edit.
- **Independent proof:** four checks: (1) a real build's plan carries a sequence whose roles match `page.role` where the
  boundary accepted them, and `page.refused` where it did not; (2) a day whose material cannot earn a front **fails the
  build by name** rather than falling back; (3) `plan["geometry"]["reserve"]` is present, keyed by role, with
  `reserve_from`; (4) the register's `observed` direction binds `page.earned` on the new artifact, and the row moves
  `PROPOSED → OBSERVED` because of that binding, not because someone edited it.
- **Rewritten ask:** "Make the sequence measurable: plan it per shape on the slice path, pass it to the contract, record
  the sequence and the reserve table in the plan, fail the build when a sequence cannot be planned, and let the register's
  observed direction promote `page.earned` on the artifact it now appears in."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read `slice_report`, `build.py` and the two stance TOMLs; write down what a per-shape sequence needs.
2. Plan the sequence per shape inside `slice_report` (broadside, recorded by name) and pass it to `build_intent`.
3. Record `plan["sequence"]` and `page.role`/`page.refused`; state the reserve table once in `plan["geometry"]` with
   `reserve_from`.
4. A sequence that cannot be planned fails the build by name; the no-sequence fallback stays for other callers.
5. Run a real rebuild of the slice artifacts and check the register's `observed` direction binds `page.earned`; report the
   artifact hash and the row's move.


## Progress
- 2026-11-11: opened from Q94. `plan_sequence` has no caller outside tests and `slice_report`
  never plans one, so the sequence has never been measured and `page.earned` is PROPOSED for that reason.

## Recall
### 2026-11-11T11:31:16+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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

- **Merged:** `TASK-DK0241` (call the sequence from the slice) and `TASK-DK0243` (the roles' reserve must reach the
  plan) were filed separately by the decision audit and are the same two steps as this task's 2 and 3. They are merged
  here rather than kept as near-copies, which is the defect this audit exists to find.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
