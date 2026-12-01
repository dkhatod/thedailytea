---
id: TASK-DK0522
title: "NR1: the engine sees a picture once; the News read is its first consumer"
owner: "Dhruv Khatod"
branch: ""
base: "bd3faeede6183543ed7c1c80c980e478b41096c8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-01"
updated: "2026-12-01"
---

## Goal

Widen the shared foundations so the engine measures a picture's colour, chooses a
picture's treatment from typed facts, and records a page's shape signature. The News
read is the first consumer: on the real 29 Nov, 30 Nov and 1 Dec days, the picture-led
feature prints with the article's measured accent and the 1 Dec News pages 3–7 no
longer share one shape signature.

## Non-goals

The page-shapes lane's files (`shape_layout*`, Watching/anime page layout,
`feature_sections.py`), FX2's text-cleaning files under `facts/`, and
`compose_settle.py` are not touched. No PR, no push to `lane/integration`.

## Definition
- **Assumptions and readings:** "the foundation" means palette + accent resolver +
  treatment vocabulary/selection + page shape signature. ADR-0111 (columns are data)
  is not landed, so 1 vs 2 vs 3-column measures are not expressible yet; variety is
  built from the opener, the picture treatment and the page's first content. Only
  story photographs vote for the accent; a kind fact is added where `Picture.kind` is
  absent, as the brief permits.
- **Questions asked:** none blocking. The brief answers the material forks (foundation
  first, build smart, kinds may be added). A page-wide plate on its own page is the
  reversible reading of "plate" while bands are unavailable; the manager may prefer to
  wait for ADR-0111.
- **Beyond the ask:** make the treatment rows one ordered data table, so a new desk
  lists allowed treatments in style and no flow branch names a desk. Record every
  chosen treatment and every unrepeatable neighbour as a structured reason.
- **Raw material:** `core/picture_quality.py::_palette_of`; the watching poster palette
  tests; `contracts/picture_scale.py`, `contracts/block_language.py`,
  `contracts/form_route.py` (predicate language); `flow/pieces.py::body_items`,
  `flow/pour.py::_place`; the 1 Dec nightly corpus under
  `harness-local/corpus/nightly/`; the measured palette of the two real lead pictures.
- **Method and tools:** falsifier first: compose 1 Dec and record the page signatures
  and the two lead palettes before any edit; then red test per deliverable; scoped
  pytest per changed module; `memguard.sh` around compose runs.
- **Independent proof:** the Watching poster palette tests (the night ground did not
  move); the 29/30 Nov and 1 Dec nightly days compose with no refusal; a dummy
  treatment row chosen with a structured reason; the 1 Dec News page signatures listed
  beside their before values.
- **Rewritten ask:** widen `_palette_of` with vivid/deep/white-sweep/sky rules without
  moving the night ground; add one scoped accent resolver with structured reasons; make
  treatments one vocabulary entry + one typed fact predicate + one style row + one
  renderer each; record a page shape signature in the plan and a `rhythm.repeat` judge
  finding; then print 1 Dec's News pages with a measured accent and no repeated
  neighbouring shape, and show the before/after evidence.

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
1. Falsifier: compose 1 Dec at HEAD; record each a4 News page signature and the two
   lead palettes (Mercedes, air traffic) as the before measures.
2. `_palette_of`: add vivid, deep, vivid_source, vivid_share, white_share and the sky
   exclusion; keep `night`/`accent`/`ink` byte-identical (poster tests are the oracle).
3. A typed `PictureTreatmentRow` + style row; an accent resolver with article/show/
   channel/day scopes and `accent.*` reasons; a minimal story-picture kind fact.
4. Page shape signature on `Page`; the flatplan preference in the pour; `rhythm.repeat`
   as a critic rule (report-only).
5. News: choose treatments in `body_items`; draw a plate/chapter as a wide item in the
   pour; set each News page's palette accent and record the reason; prove on 1 Dec.
6. Exit with `EXIT-NR1.md`, the page PNGs at 100 %, and the honest PRINT/NOT review.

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
