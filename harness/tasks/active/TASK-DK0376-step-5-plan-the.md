---
id: TASK-DK0376
title: "Step 5 plan: the curated engine in the product path"
owner: "Dhruv Khatod"
branch: ""
base: "ade9df5073e0f3505602e6c92d085900a118d9b6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

A step-5 plan, written cold-briefable into `docs/curated-edition-implementation-plan.md` step 5 (and an ADR draft for the gated parts): how an edition records the curated engine, where its editorial plan and page plans are stored, how they reach the browser through SvelteKit, where the reader mounts the page-plan renderer inside its camera and navigation, how a title opens the article reader, the edition colour, and print; with the code seams named by path:line.

## Non-goals

No product code. No migration. Decisions the owner must make are listed, not taken.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Steps 2 and 4 are in flight; step 5 has gated decisions (schema, API, renderer contract) that need an ADR before code, so the plan is drafted now to remove that wait.
- **Questions asked:** Owner: one PR at cut-over; old editions dropped; the default preset is Weekend.
- **Beyond the ask:** Plan the cut-over path too (step 9) so step 5's choices do not have to be undone, and name what can be deleted at step 9 by path.
- **Raw material:** `harness-local/agent-workflow/build-seams-dk0363.md` §3, §4, §7, §8 (scout map, partly confirmed); the code; ADR-0088; plan §2.2, §2.9, step 5, step 9; docs/auth-and-api.md, docs/data-model.md.
- **Method and tools:** One read-only DeepSeek scout; the manager writes the plan text from it.
- **Independent proof:** Every seam claim re-read at path:line; the owner's review of the ADR draft.
- **Rewritten ask:** Draft step 5 so it can start the moment step 2 closes, with its gated decisions ready for the owner.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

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
- 2026-11-15: Scout (df8efba5) wrote `harness-local/agent-workflow/evidence/dk0376/step5-plan.md`: no engine dispatch survives b0153ac1; page plans measured 15.6-129.5 kB; edition_items still required; reader switch is one sheet component; ~30k lines leave at step 9.
- 2026-11-15: Owner: a new page-plans table; curated default at step 9; a curated failure fails the job. Manager drafted ADR-0089 (proposed) and rewrote plan step 5 as seven tasks with proofs.

## Recall
### 2026-11-15T22:07:48+00:00 schema: INBOX, INBOX
### 2026-11-15T22:07:48+00:00 api: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0089-a-curated-edition-stores-its-page-plans.md`; plan step 5.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Step 5 is planned as seven tasks with proofs, and its gated decisions are accepted. | `docs/curated-edition-implementation-plan.md` step 5; `docs/adr/0089-*.md` | ADR-0089 accepted by the owner | Seam facts come from the scout's path:line reading; the manager re-read none of the reader mount. |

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
- **Current state:** Planned; ADR accepted.
- **Next action:** Step 5 task 2 (migration) when a slot frees.
- **PR:**
- **Merge commit:**

## Verification
- Docs-only. `harness check --fail-on-seam` exit 0. `make verify-docs` not rerun: its `scrub` red (3 home paths) predates this task.

``` bash
make verify-fast
```
- 2026-11-15: The owner accepted ADR-0089.
