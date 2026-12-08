---
id: TASK-DK0231
title: "Drop what the audit dropped, and register the rest"
owner: "Dhruv Khatod"
branch: ""
base: "f24ad247406fb33d355a009c9c205ea1730f7fc8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

S2 judged every named code in the composition engine and recorded which stay, which are amended, and
which are dropped. Nothing has been enacted. Done means: the **dropped** codes are gone from the emitters and from
the schema, each **amended** code carries its amendment, and one test (`test_composition_vocabulary.py`) walks the
register so the audit can be re-run mechanically instead of by reading — a code that is emitted but not registered
fails, and a register row that nothing emits is named as a proposal rather than treated as proof.

## Non-goals

No change to pagination, geometry, the ledger's comparisons, or any page's content. No new code:
this task removes or amends names, it does not invent them. No ADR: S2's decisions are the record, and where S2
says a decision needs an ADR, this task stops and names it instead of deciding.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read this as "enact S2", not "re-audit S2". S2's document is the decision
  record, with each row carrying `[test]`, `[measured]`, `[rendered]` or `[unproved]`; re-deriving those marks would
  be a second audit and would drift from the first. The one thing S2 asks for that does not exist is the register
  test, and without it the audit is a document nobody can re-run.
- **Questions asked:** none needed at this point — S2 is explicit about the dropped set, and the owner has asked
  for the debt to be closed rather than re-litigated. If a dropped code turns out to be load-bearing (emitted by a
  fixture that a test asserts), the amendment is to keep it and say why, recorded in the task.
- **Beyond the ask:** a professional would make the register the *source* of the vocabulary, not a mirror of it:
  one table (family, code, class, evidence kind, where it is proved), read by both the emitters' tests and the
  docs. Then S2's audit becomes a command, and a future `proposal` cannot quietly become `kept` — which is exactly
  the failure S2 found nine times.
- **Raw material:** `docs/studies/s2-vocabulary.md` (the decision per family, A–L), the emitters it names
  (`segments.py`, `pagination.py`, `contract.py`, `plan.py`, `ledger.py`, `report.py`, `gate.py`, `terms.py`), the
  four frozen snapshots' artifacts (`harness-local/slice/out/*`), and the test files S2 cites per row.
- **Method and tools:** read S2's tables, not the code, first; build the register as data; delete the dropped
  codes and fix their callers; add one assertion per amended code; then run the register test against the tracked
  artifacts and the four snapshots.
- **Independent proof:** the register test itself, in three directions: (1) an emitted code that is not registered
  fails; (2) a registered `kept` code that no artifact contains is reported, not failed, so the report says
  `kept (measured only)` honestly; (3) a dropped code that is still reachable fails. Plus the existing composition
  suite unchanged — a removal that changes a page is not a removal.
- **Rewritten ask:** "Enact S2: delete the codes it dropped, apply the amendments, and land the register test that
  makes the audit re-runnable — so a code that a page cannot reach is a named proposal, not an accident."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Transcribe S2's three tables (kept / amended / dropped) into a register as data, one row per code, with the
   family and the evidence kind S2 recorded.
2. Build `backend/tests/test_composition_vocabulary.py` first, against the current code: it should fail on the
   dropped set and on every unregistered emitter string. This is the red-before.
3. Delete the dropped codes, fix the callers, keep the pages identical (the composition suite is the oracle).
4. Apply each amendment exactly as S2 states it; one assertion per amendment.
5. Run the register test and record the honest output: kept, kept (measured only), kept (test only), proposals.
6. Report the proposals S2 left to this task's judgement, and stop there rather than deciding them.


## Progress
- 2026-11-11: opened after the pull request merged. S1 and S2 are both done as studies;
  this is the debt S2 left behind, and the register test it asked for.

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
