---
id: TASK-DK0516
title: "The main article: news that is read, not previewed"
owner: "Dhruv Khatod"
branch: ""
base: "0c2f6b8e"        # lane/integration after the approved rebase; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Every reading section opens with one main article whose chosen cut prints whole paragraphs and ends on a whole thought. The cut fills 0.75–2 pages; its last page uses at least 80% or the next main shares it. The same cut prints on A4 and phone; phone scrolls more screens. The printed minutes, not the source's full length, drive the editor's budget, desk line, contents and masthead. Openers are style rows over measured facts; Python owns only the pour and the ending fit.

## Non-goals

No change to tokens/looks (house palette), Watching's release page, cover, contents or More. No L2 N-region engine rework; only rows shaped for it. No growth of `flow/sections.py` or `flow/pour.py`. No relabelling a failing check.

## Definition

- **Assumptions and readings:** A reading item is an editor `full` feature with a `BodyCut`; a `notice` is not a main. The base is `bdd5832b` (upstream picture truth). Board A is the reference for reading depth, not a pixel target; `BEFORE-day30-p3-lead-no-body.png` is the defect. `docs/curated-edition-design.md:731-766` now holds the owner's 30-Nov reading/watching direction after the approved rebase; `OWNER-MAIN-ARTICLE.md` §1-9 is its working rule. Four named openers are rows; no opener-name branch in Python.
- **Questions asked:** Owner ruled 30 Nov: (a) same cut on A4 and phone, (b) a main may open type-led with no picture, (c) 2 pages only when earned. Ruling: rebase onto `lane/integration@0c2f6b8e`; Q2 A (`feature_sections.py` calls `main_article.py`); Q3 A (one drop cap as a row value); scored-by-fill ending rule accepted; new promotion rule `main.promoted` / `main.no_legal_cut`; `picture_binding` loop row reads the critic finding.
- **Beyond the ask:** Score cut endings by measured fill, not first-that-fits; make the fifth-opener JSON-only probe the extensibility oracle; keep one authority for printed minutes.
- **Raw material:** `harness-local/corpus/{nightly,real,measured}`, base bundles/plan JSONs from `proper-news/loop-upstream`, ADR-0088 amendments 13 and 26, `harness-local/agent-workflow/evidence/grammar-seam/{RULING-EVIDENCE,TABLE}.md`, Board A and the BEFORE crop.
- **Method and tools:** Red-first tests with `uv run pytest`; first extract `flow/feature_sections.py` from `sections.py:172-471` as a pure move; then add the pour/end-fit there; opener rows in style data; loop check rows; memguard and the heavy lock for composes; 100% visual self-review against Board A.
- **Independent proof:** `main_depth`, `main_opens`, `main_fill`, `dead_area`, `minutes_truth`, `story_once`, `picture_binding` rows on six days × A4/phone beside the base; a 5th opener added by JSON only with typed errors on a bad row; full-size renders.
- **Rewritten ask:** Extract the accepted L2 first step as a pure move, then build a style-driven main-article opener and pour at the base commit, prove the six-day loop red-before/green-after, prove JSON-only extensibility, and hand over evidence with no hard-wired opener branch.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A reader opening a real day's paper sees one full main per reading section; the printer's minutes match the masthead.
- **Plausible failure:** A head/suite/breather route still skips the body; a preview is mistaken for a main; a cut is chosen for fit but printed short; a phone re-cut differs from A4; a new opener needs Python.
- **Falsifier:** Loop check rows on the printed page plan, red on base and green on the final revision; a JSON-only 5th-opener probe; a negative probe that a bad row names file/key/fix. Classes: plan-not-output, unbound claim, label-outranks-evidence, early stop, silent omission, duplication.

## Plan
1. KICKOFF done and approved; rebased onto `0c2f6b8e`.
2. Extract `flow/feature_sections.py` from `sections.py:172-471` as a pure move; unchanged tests are the oracle. Then add the pour/end-fit there and openers as style rows.
3. Six-day reel/loop evidence, JSON-only opener probe, visual self-review, ADR-0088 amendment 29. Keep `desk_plan.py` edits minimal (budget authority only) because L1 will touch it next.

## Progress
- 2026-11-30: KICKOFF approved; rebased onto `lane/integration@0c2f6b8e`; DESIGN packet and 100% studies saved; stopped for ruling; no product edit.

## Recall
### 2026-11-30T13:41:01+00:00 composition: RULE-006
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
