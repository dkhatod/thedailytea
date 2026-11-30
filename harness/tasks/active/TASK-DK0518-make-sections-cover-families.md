---
id: TASK-DK0518
title: "Make sections, cover families and bid terms style records (L1)"
owner: "Dhruv Khatod"
branch: ""
base: "0c2f6b8ec9abdb16c202efe24622c9923e316abe"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

An art director adds a section, subsection, cover family and material-quality bid term by
editing style files alone. Typed errors name the file, key, allowed set and fix; probes P1,
P2 and P4 show FRICTION 0 with the engine hidden, and the house look's six days render as
before except BBC/Vox news videos, which move to News.

## Non-goals

No N-region geometry or page-template table (L2), no pour or judge rewrite, no topic
classifier, no story threads, no reader-facing section document or settings API.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Section means the code's desk; the reader-facing word stays section in words.json. Subject means typed facts that exist (source, bundle, series), not a classifier. The accepted TABLE and ruling own the design.
- **Questions asked:** Q1 task owner — manager created TASK-DK0518 and ran recall. Q2 record key — widen desks.json, pass style through, no module-level fallback. Q3 templates — L2. Q4 cover predicates — measured capabilities and typed thresholds.
- **Beyond the ask:** Put the typed error inline beside the spread in the art director's loop, so a designer never reads a traceback.
- **Raw material:** desks.json and the AniList rows, editors desk_for and desk_plan, covers.py, signals.py, real corpus day 28 Nov, the red probe and split-diff at 0c2f6b8e.
- **Method and tools:** TDD at the consuming surface, one typed contract reused, memguard for long runs, reel byte guard, unmodified split-diff with the engine seam hidden.
- **Independent proof:** Red-before/green-after probes; byte-identical reel for six days; scoped tests; a bad style row shown in the loop.
- **Rewritten ask:** Build the accepted four-table style seam from the raw facts, prove extension with FRICTION 0, prove migration with unchanged spreads, and give designers typed errors beside the page.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The editor resolves one claim with one structured reason; flow prints the same six days; an art director edits style rows and sees the change in the loop.
- **Plausible failure:** A record validates but no real consumer reads it; a new row needs a Python map; a migrated desk changes a reason code or a byte.
- **Falsifier:** Data-only P1/P2/P4 with FRICTION 0, the reel diff on six real days, and one bad row that the loop prints with file, key, allowed set and fix.

## Plan
1. Typed desk records in desks.json and contracts; load validation with typed errors; migrate Watching end to end; prove the six-day byte guard.
2. Derive desk metadata, reading desks, formats and search options from style; delete the Python maps.
3. Cover families and bid terms as rows; delete cover tables; ADR amendments and docs/style-authoring.md.

## Progress
- 2026-11-30: KICKOFF approved; DESIGN slice in progress.

## Recall
### 2026-11-30T14:24:40+00:00 composition: RULE-006
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- evidence/sections-records/DESIGN.md, KICKOFF.md, byteguard/RESULT.md

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Six desk records load from desks.json and resolve without a Python ladder | `uv run pytest -q backend/tests/test_curated_desk_records.py backend/tests/test_curated_desk_rules.py backend/tests/test_curated_release_facts.py` | 28 passed in 0.14 s | No cover families or bid terms yet |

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
- await DESIGN ruling; main-article lane rebase sha not yet sent

## Terminal Status
- **Current state:** DESIGN slice built; awaiting ruling
- **Next action:** build the remaining format maps, cover families, bid terms and docs
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
