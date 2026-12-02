---
id: TASK-SC0001
title: "A crop keeps the picture's subject, and knows when it cannot trust its subject"
owner: "Dhruv Khatod"
branch: ""
base: "4eb6009039875fc7ee5efcc955c813e9776c3653"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-01"
updated: "2026-12-02"
---

## Goal

A plate's crop keeps the picture's subject whole when the subject fact can be trusted, and keeps
burned-in words clear; when the subject cannot be trusted, the crop keeps the words and the
frame's centre of detail, and the picture fits whole instead of being cut. Done means the falsifier
sheet's losing rows fall, the three reason codes exist, and the touched tests pass against baseline.

## Non-goals

No shot list (ADR-0116 / SH1), no renderer, no shared picture contract widening, no plate, pieces,
columns, shape_layout, covers or agenda edits.

## Definition
- **Assumptions and readings:** "trusted subject" = the mask states a figure the crop may follow;
  "diffuse" = measured on the falsifier set, and fill and figure count were rejected with numbers.
  Read `safe_crop` as the page's crop law and `flow/pick_and_crop` as the printed-crop path that
  this lane reports but does not own.
- **Questions asked:** three, in the DESIGN exit (reach of the law into print, the trust gate list,
  whether fit-whole ships before a renderer).
- **Beyond the ask:** state the crop's basis and the subject's trust as data so ADR-0116's shot list
  reads one fact instead of re-deriving it; reject the two measures the brief suggested (fill,
  components) with corpus numbers instead of shipping them.
- **Raw material:** `harness-local/corpus/measured/day-2026-11-{28,29,30}.json` and `day-2026-12-01.json`
  (5 232 stored picture slots, 4 907 with a subject), the 26-picture falsifier
  (`evidence/crops/sc1/cases.py`) and its PNG sheets.
- **Method and tools:** falsifier contact sheet first (before/after, 3:2 and 4:5, at 100 %); the
  facts read through `of(picture)`; memguard for every render; the touched tests as the oracle.
- **Independent proof:** the sheet's by-eye count of keeps vs loses, plus the corpus rate of each
  gate and of fit-whole; a positive control that keeps a real two-figure face trusted.
- **Rewritten ask:** give the crop law the subject and the lettering it may not cut, make the
  subject's trust a structured fact with three reason codes and an explicit fit-whole outcome, and
  prove it on 26 real pictures before and after.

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
1. Falsifier: 26 real pictures of four nights, before sheet at 3:2 and 4:5, by eye. **done**
2. Measure the trust gates on the falsifier and the corpus; reject the ones that do not separate. **done**
3. The law: `facts/picture_crop.crop_of` (+ `Crop`, `kept_share`), `safe_crop` delegates. **done**
4. The trust as a row: `contracts/picture_crop_rules.PictureCropRules` + `subject_trust`. **done**
5. `fit="whole"` in `PictureFit`; `_focal` obeys the trust; `subject_absent` states nothing untrusted. **done**
6. After sheet, look at 100 %, count keeps vs loses, write EXIT-SC1.md. **done**

## Progress
- 2026-12-01 18:20 lane opened; read the brief, ADR-0113, picture-facts, EXIT-FX3, the law and its callers.
- 18:55 DESIGN exit: falsifier (12/26 lost at 3:2, 13/26 at 4:5), the four gates measured, the two
  rejected measures with numbers, three questions.
- 20:10 manager approved as recommended; layer rule moved the trust rule into `contracts/`.
- 21:05 law + row + fit + focal + tests green (173 passed); after sheet 21/26 and 23/26 keep.

## Recall
- [RULE-006] (composition, active:measurement,typography,line-count) Use the same fonts and text metrics in composition and rendering; otherwise reserved page capacity will not match the content that is printed.
- layout: no rules for this domain.

## Artifacts
- harness-local/agent-workflow/evidence/crops/EXIT-SC1.md (the exit and the numbers)
- harness-local/agent-workflow/evidence/crops/DESIGN.md (the approved packet)
- harness-local/agent-workflow/evidence/crops/sc1/ (cases, sheets before/after, trust/feasible/gates/after probes)
- docs/picture-facts.md §6a (the law as a consumer may read it)

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| a crop keeps the subject on 21 of 26 pictures at 3:2 (was 14) | `uv run python …/sc1/after.py` -> `data/after.json` rows | 21/26 and 23/26 at 4:5, eyeballed on `plates/after-*.png` | the eye is mine; 5 rows still lose where the box cannot hold the subject |
| over the four nights the subject is whole on 3 227 of 4 864 crops at 3:2 (was 2 410) | same probe -> `aspects["3:2"]["subject whole after"]` | 3 227 vs 2 410; 4:5 2 962 vs 1 648 | kept_share is a box area, not a reading of the picture |
| the subject's trust is measured, not guessed | `pytest tests/test_picture_crop.py` | 30 passed (kind, no_subject, speck, words; a thin-mask face stays trusted) | 26 pictures are not a corpus |
| the thresholds are one row, not constants | `pytest tests/test_picture_crop.py -k row` | a changed row makes the title card trusted | no style fragment can carry it (import-linter), so it is the row's defaults |
| every reason is structured and states its basis | `pytest tests/test_picture_crop.py -k basis` + `-k untrusted` | `crop.subject` / `crop.subject_untrusted` / `crop.fit_whole`, `kind: facts` | no renderer reads `fit` yet |
| no new red test | `pytest` on 15 touched + adjacent files | 205 passed, 8 failed, all 8 in baseline `20261201T174405/causes.txt` | `make verify-fast` not run (shared tree) |

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; the law, the row, the fit, the focal and the tests are in the
  WIP commit on `lane/crops`.
- **Next action:** manager reads the diff, then lands; `fit="whole"` needs a renderer (page-shapes).
- **PR:** none (manager lands, no PR by brief).
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
