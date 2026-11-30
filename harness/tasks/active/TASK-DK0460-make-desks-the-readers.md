---
id: TASK-DK0460
title: "Make desks the reader's data"
owner: "Dhruv Khatod"
branch: ""
base: "016d4002fb1f9d0c6466a237243dd3e1c6392cfd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

The reader owns the paper's sections. A desk is data: a name, a rule, a format, a room, a
position and a hidden flag (design §14.2–14.3). The engine prints whatever desks the reader
has, and today's six desks become the derived default. Treatments key on the desk's
FORMAT, never on its id, so a section the reader makes in settings-v5 ("Add a section")
prints with the same craft as a built-in one.

## Non-goals

- Phase 1 has no storage, API or settings UI. Those come in phase 2, which joins the DK0442
  cutover and settings-v5.
- No new formats. The set stays closed at five: feature, briefing, agenda, watch_grid, digest.
- No expression language in rules (§14.2).

## Definition

- **Assumptions and readings:** The design is decided (design §14, owner 16 Nov). settings-v5
  is the settings design (owner 22 Nov), and its "Add a section" names the rule predicates:
  kinds, a bundle (source group) or chosen sources. Today `editor/desks.py` fixes `DESK_IDS`,
  `editor/desk_plan.py` fixes names, formats and `READING_DESKS`, and `flow/arrange.py` keys
  grids and order on desk ids. The output contract (`DeskPlan.desk_id: str`, `format`) is
  already open.
- **Questions asked:** None new. v5's three predicates supersede §14.2's two (the owner chose
  v5 as the design); the manager records that in §14.2 as built. The format list stays
  closed (§14.2).
- **Beyond the ask:** This is the engine's extensibility keystone. Every later desk feature
  (DK0456 desk fronts, the back's "More" grouping, the phone) must key on format, so this
  lands BEFORE DK0456. A conformance test proves that a reader-made desk prints with no
  engine edit.
- **Raw material:** design §14.1–14.8, the settings-v5 mockup (paper-add-desk.png,
  paper-desk-sheet.png), `contracts/editorial.py`, `editor/desks.py`, `editor/desk_plan.py`,
  `flow/arrange.py`, and the open corpus days.
- **Method and tools:** A deepseek lane, after Ledger7 lands (it owns these files today).
  Byte-identical plans for the default desks are the oracle for the move.
- **Independent proof:** (1) All corpus plans are byte-identical with the derived default
  desks. (2) Conformance: a synthetic reader desk ("Games", kinds article plus chosen
  sources, format digest, position 2) prints in place with `desk.rule` reasons. A hidden desk
  prints nothing and its items go to More. A renamed desk prints its name on the folio and
  the contents. Every item still prints exactly once. (3) No engine module names a desk id:
  a grep test in the test suite.
- **Rewritten ask:** Make "Add a section" in settings-v5 true in the engine: the reader's
  sections, the reader's order, the paper's craft.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The editor and the flow, now; the v5 settings and the cutover in
  phase 2.
- **Plausible failure:** Defaults look identical, but a hidden id check stays (for example
  `READING_DESKS`, or arrange's `ORDER`), so a reader desk silently falls into More or gets no
  room.
- **Falsifier:** The conformance test with a desk id the code has never seen, plus the grep
  test; byte-identical default plans must still pass.

## Plan

1. Contract (`contracts/editorial.py`, input side): `DeskSpec {desk_id, name, rule: {kinds,
   source_groups, source_ids}, format, room, position, hidden}`, plus `Edition.desks:
   list[DeskSpec]` with the default from a pure `default_desks()` that reproduces today's six.
   Bump the schema once, sequenced with DK0451/DK0452 (one bump per wave).
2. Editor: `desk_for` walks `edition.desks` in position order; the first matching rule wins;
   no match goes to More (§14.2). `READING_DESKS` becomes "desks whose format reads"
   (feature, briefing). Reasons: `desk.rule` with the predicate that matched,
   `desk.hidden`, `desk.fallback`.
3. Flow: `arrange.py` keys grids and order on format and position, never on id; folio and
   contents print `DeskSpec.name`.
4. Tests: byte-identical corpus plans, the conformance cases, and the grep test.
5. Phase 2 (a separate gated task with DK0442): storage per user, the API, derivation on
   source setup (§14.3: re-derivation never overwrites a reader edit), and the v5 sheet.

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
