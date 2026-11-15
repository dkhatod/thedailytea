---
id: TASK-DK0225
title: "Let a page earn its role from the material"
owner: "Dhruv Khatod"
branch: ""
base: "3814b43858d8527bbbaaa97e1c552ca767ca6f00"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0224"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Archetypes with earn and refuse: before the paginator places a row, a page states what it is *for* — `front`, `feature`, `reading`, `catch-up`, `briefs`, `department`, `close`, plus at most one `turn` and one `photo_essay` — chosen from the material profile against the stance's allowed and refused lists, with a `{kind, code, params}` reason. Done means: a page never carries a role the stance refuses, a `turn` never lands before page 2 or after the second-to-last page, two gestures are never adjacent, an archetype whose requirement the material cannot meet is refused *by name*, and the sequence is reproducible from (profile, stance, settings).

## Non-goals

No device rendering, no banker, no reader change, no stance file edit beyond reading it, no change to the legacy composer. It does not measure anything: roles are decided before rows exist.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings: (a) `role` stays a label the paginator sets after the fact, (b) the role is chosen first and the paginator inherits it. I chose (b) because ADR-0071's first discovery is that *a packer cannot make a page* — judged by fill, it succeeds on a page full of nothing. `intent/` already carries `Page.role`, so the seam is a writer, not a new field.
- **Questions asked:** The owner answered the alignment set: Broadside first, curation is blocks + stance + pin, the reader is sheets + read in place. Sequence strategy is not asked: ADR-0071 already names a bounded beam search with k = 8, and the plan records the choice.
- **Beyond the ask:** A professional would make the refusal *legible to the critic*: every refused archetype records what it wanted and what the material lacked, so the critic prints "page 4 wanted a feature and the material had no picture above 300px" instead of a silent downgrade. A silent downgrade is how a paper becomes a feed.
- **Raw material:** `docs/paper-stance-build.md` §3 (plan the sequence) and §4 (compose with the banker), ADR-0071 §2 (the seven archetypes and what each requires) and §3 (the gesture budget), `docs/paper-north-star.md` (the six beats, which are the actual brief), `backend/app/composition/intent/contract.py` (`Page.role`, `repeats`, `identity`), `backend/app/composition/stance/data/broadside.toml` (allowed and refused archetypes), and the five hand-built sheets at `http://127.0.0.1:8852/directions-scale.html`.
- **Method and tools:** bounded beam search over (items left, pages left, gesture budget left, roles used); score with the stance's preferences now and the critic's terms once they exist; forbid the adjacency and boundary rules explicitly; make the search deterministic and test the tie-break, not only the winner.
- **Independent proof:** (1) a property test that no emitted sequence violates a stance refusal or a gesture rule across 50 generated profiles; (2) determinism: the same profile and stance produce the same sequence, and a one-line preference change moves it in one place; (3) every emitted page still fits its box through the existing paginator and gate, so a role decision cannot smuggle in an overflow.
- **Rewritten ask:** "Decide what each page is for before anything is placed: honour the stance's allowed and refused archetypes, spend a scarce gesture budget, refuse an archetype by naming what the material lacked, and prove a sequence is legal and reproducible before a single row is placed."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read `contract.py`'s `Page`, the paginator's current role assignment and the two stance TOMLs; write the role table with each archetype's requirement and refusal.
2. `backend/app/composition/intent/pages.py`: the sequence pass — input a `MaterialProfile` and a `Stance`, output roles with reasons; no rows, no measurement.
3. The gesture budget: never adjacent, boundary rules, earned from the material, frozen with the edition.
4. Rules tests (refusal, adjacency, boundaries), a 50-profile property test, and a determinism test.
5. Wire the paginator to inherit the role instead of choosing it; the gate must stay green unchanged.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-11T04:41:41+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
- **Current state:** CODE_COMPLETE on `feat/composition-overhaul` (`31f30e0`, `7d46f62`, `75a35c3`).
  The boundary landed: `PageMaterial` + `page_material()` + `revalidate()`, with `page.refused` on the page.
  The index path is deleted. Five reviewer defects fixed; three editions as tests.
- **Next action:** the paginator still prints one item, so editions (b) and (c) exercise `revalidate` directly
  rather than end to end. Make the paginator print a second item, re-run them as full editions, then M3.

- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
