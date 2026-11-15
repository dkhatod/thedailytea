---
id: TASK-DK0237
title: "Audit every decision composition makes, and who consults it"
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

Every **decision** the composition engine makes has one row: what it decides, what input it reads, where its rule
lives, **who consults that rule**, and the falsifier that proves the consultation happens. Done means a study
(`docs/studies/composition-decisions.md`) with that table for the whole pipeline, a ranked list of decisions whose rule
exists but is not consulted (or has no owner), and one task per gap that matters — so "a rule nobody reads" is found by an
audit rather than by a reviewer.

## Non-goals

No code change in this task. No new rule, no new device, no stance. It does not re-audit the vocabulary
(that register exists) or the profile's fields (that review is done); it audits **decisions and their consultation**,
which is the layer above both.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The vocabulary register audits *names*; this audits *decisions*. The gap it
  exists to find is the one behind the owner's Spotify question: `allowed_looks` was defined, exported and **called by
  nobody** — a rule that exists and is never consulted is indistinguishable, in a green test suite, from a rule that does
  not exist. I read the ask as "do this systematically, with a method that can be re-run", not "look around".
- **Questions asked:** the owner asked whether another agent should look for this class of high-level concept. Answer
  recorded here: yes, and with a table per decision rather than an essay, because a list of concerns cannot be
  re-checked while a table can.
- **Beyond the ask:** a professional would make the audit **re-runnable**: name the decision surfaces in one place (a
  module or a document fragment), so a later script can grep each rule's call sites and fail when a rule has no caller.
  That turns "we audited it once" into "a rule with no consumer is reported", which is the register's own trick applied
  to behaviour instead of names.
- **Raw material:** `backend/app/composition/intent/` (all of it: `contract`, `pagination`, `plan`, `segments`, `ledger`,
  `devices`, `archetypes`, `pages`, `profile`, `quotation`, `pictures`, `geometry`, `furniture`, `terms`, `vocabulary`),
  `backend/app/composition/looks.py`, the four frozen snapshots and the tracked fixture, the reader's drawing path
  (`frontend/src/lib/reader/PlacedSheet.svelte`, `scripts/slice/surface/slice.js`), the stance files, and
  `docs/adr/0071`, `0072`, `0073`, `0075`, `0076`.
- **Method and tools:** enumerate decision surfaces from the code (not from memory), then for each: the input, the rule,
  the **call sites** (grep, with counts), the falsifier, and the class of failure if the rule is ignored. Rank by
  reader impact × likelihood. Quote the line numbers.
- **Independent proof:** the audit's own claims are checkable: every "consulted" row cites a call site and a test; every
  "not consulted" row cites the rule's definition and shows an empty grep; and a sample of three rows is re-derived by a
  second agent from the code alone, recorded as agreement or disagreement.
- **Rewritten ask:** "Audit every decision the composer makes — input, rule, consumer, falsifier — publish the table,
  and rank the decisions whose rule nothing consults, so the guardrails that exist only on paper are named."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Enumerate the decision surfaces from the code: lead choice, stance resolution, sequence, page role, reserve,
   look eligibility, span narrowing, device choice, break, deferral, identity, continuation cue, held accounting, ledger
   comparison, gate verdict, plan schema, and anything the code adds.
2. For each: input, rule location, call sites with counts, the falsifier, and the failure class if ignored.
3. Publish `docs/studies/composition-decisions.md` with the table, the ranking, and a short "how to re-run this".
4. File one task per gap that matters, each with a falsifier; do not file a task for a gap that a test can close in the
   same pass.
5. Ask a second agent to re-derive three rows blind from the code, and record the agreement or disagreement.


## Progress
- 2026-11-11: opened after `allowed_looks` was found defined, exported and called by nobody.
  The owner asked for this class of guardrail to be found systematically rather than by a reviewer.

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
