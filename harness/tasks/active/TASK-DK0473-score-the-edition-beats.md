---
id: TASK-DK0473
title: "Score the edition: beats, variants, arc rules (ADR-0106)"
owner: "Dhruv Khatod"
branch: "r11/score"
base: "d3336397281fc2ba0077804537923f0e00f72b16"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-24"
updated: "2026-11-24"
---

## Goal

The edition has one typed record, `EditionScore`: an ordered list of beats, each with every variant of its form
stated (earned or refused, with measured params and a structured reason), its energy, and the arrange step's
reasons. Forms EARN, the score ARRANGES (arc rules A1-A6), flow FITS (`score.fit_fallback`). Done means: S1 moves
today's four moves and `choose_cover`'s rules into form EARN functions with zero re-pins and identical plan
digests on every corpus day; S2 lands A1/A2/A3/A6 with the determinism test and retires `quote_spread`; S3 leaves
`breaker`, `coda` and `programme` hooks each proven by a tiny test form; S4 ships ADR-0106 final plus the score
card sheet, all with `make verify-fast` green.

## Non-goals

No new form is drawn (Craft2/3/4, Back4 own those); no tokens (Craft1b); no motion; no Truth6b minutes; no More.
No edit to files another running lane owns (`contracts/minutes.py`, `tokens.json`, `styles/`, `reader/*`, `main`).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read the brief as: the score is the planning record, not a critic; flow keeps
  the last word on fit. I read `plan.art` readers as exactly three (breather x2, cover_promise) plus five test
  files. I read the editor as unable to see the resolved Look, so the Look's lead family is flow's fit step, not
  the score's. Version reading: `SCHEMA_VERSION` is shared by facts/plan/style, so a plan-schema bump is not free
  (Q3).
- **Questions asked:** S0 design posted to `inbox/oaknova.md` (`## Score — design`) with Q1 shim, Q2 A4 page-rule
  ownership, Q3 schema bump, Q4 accent as a field, Q5 the sheet. Awaiting OakNova's ruling in `inbox/score.md`
  before any code.
- **Beyond the ask:** the interface is the product, so a new form must cost one code, one EARN function and one
  critic rule and nothing else; the proof of the move is a mechanical equivalence test over the corpus
  (`as_direction(plan.score) == plan.art`), not a reading; and the score card is kept as the debugging view, not
  a one-off sheet.
- **Raw material:** `editor/direction.py` and `flow/furniture/covers.py` at d3336397 (the four EARN functions and
  the six ordered cover rules are the thing being moved); `harness-local/corpus` days; the ADR draft; decisions
  87-95; the actual plan JSON a corpus day produces.
- **Method and tools:** test-driven (red test first for each arc rule), a read-only digest probe run at HEAD before
  any edit and again after, `harness-local/agent-workflow/tools/heavy.sh` + `memguard.sh` for every heavy job, and
  `harness capture --type failure|lesson|success` at each failure/lesson/success.
- **Independent proof:** the unchanged test files plus identical plan digests on every corpus day (S1); a
  forward/reverse determinism test (S2); the rhythm judge and the score card sheet read by eye (S4).
- **Rewritten ask:** Build the one record that plans the edition's arc: move today's art decisions into form EARN
  functions with byte-identical output, add the arc rules and their reasons, open the hooks for the craft lanes,
  and prove each step with digests, tests and a score card sheet.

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
- <date>: <what happened, what was decided>

## Recall
### 2026-11-24T21:03:33+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
