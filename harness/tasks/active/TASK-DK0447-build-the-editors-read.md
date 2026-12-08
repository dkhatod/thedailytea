---
id: TASK-DK0447
title: "Build the editor's read judge"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0446"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-22"
---

## Goal

One command composes the heavy (14 Nov), live (16 Nov), quiet and no-pictures corpus days in every frame and reports mechanical truth failures — ledger disagreement, a story printed twice, known source-chrome strings, a cut mid-word or inside a list/code block, a missing desk head, a folio that is not the section, a contents number gap — and writes an editor's-read rubric sheet for an independent reviewer.

## Non-goals

It does not fix any fault it finds. It does not replace the critic or the bar; the contested-spread count stays secondary.

## Definition

- **Assumptions and readings:** The r10 bar measures geometry while the visible faults are editorial (ADR amendment 10 context). I read the judge as the outside judge for every later r11 task.
- **Questions asked:** None needed — the owner agreed that the faults in the r10 review are real and asked for an ambitious plan.
- **Beyond the ask:** Start every check as a failing record of today's draft so each later task has a red-to-green proof; make the rubric short enough that a reviewer model and the owner score the same things.
- **Raw material:** The r10 bundles and shots in `harness-local/review/shots/r10-draft-resume/`; the composed page plans (primitives with text), not screenshots, for the mechanical checks; the chrome strings found in the r10 review ('The VergeThe Verge logo.', '<-', doubled authors, 'about//portfolio').
- **Method and tools:** A pytest corpus module over composed plans, plus a dev script that writes a rubric sheet beside the contact sheets. Checks read plan primitives and ledger keys, not pixels.
- **Independent proof:** Run the judge on the r10 draft: it must report the faults named in the review (164-min News, 1/3/5 numbering, deck repeat, the air-traffic repeats). A reviewer agent of a different model scores the rubric on the live day.
- **Rewritten ask:** Build the outside judge first: mechanical truth checks over all corpus days plus a rubric that an independent reviewer and the owner use, and record today's failures as the baseline.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Every r11 task's falsifier, and the owner's review.
- **Plausible failure:** A check passes because it reads a field that the plan does not use to print (it checks a model value, not the printed text).
- **Falsifier:** Each check fails on the r10 draft for the fault it names, and passes on a hand-made plan without that fault.

## Plan

1. List each check with the r10 page that shows its fault.
2. Write the checks over composed plans; mark today's failures as expected (xfail with reason) so later tasks flip them.
3. Write the rubric (lead fitness, story repeats, number truth, desk hierarchy, cut quality, cover, pictures, clutter) and score the live day with an independent reviewer.

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.
- 2026-11-22: Judge lane (hy4) reviewed all live signatures and a seeded heavy/quiet sample; 10 checks gate, the rest advisory. Committed by OakNova after the live-tree re-run.

## Recall
### 2026-11-21T16:48:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`
- `backend/app/curated/dev/editors_read.py` (CLI documented in its docstring)
- `backend/tests/test_curated_editors_read.py`, `backend/tests/test_curated_editors_read_corpus.py`
- `harness-local/agent-workflow/evidence/r11-judge/precision.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The editor's read finds the named r10 faults on printed plans | `uv run pytest backend/tests/test_curated_editors_read_corpus.py` | 11 strict xfails on the live tree after DK0448 (39 s, peak 1.5 GB) | Faults not named in the r10 review |
| The checks' logic is pinned by red and preserve tests | `uv run pytest backend/tests/test_curated_editors_read.py` | 28 passed | - |
| 10 checks gate with measured precision | `harness-local/agent-workflow/evidence/r11-judge/precision.md` | 1,284 findings collapse to signatures; 9 checks have every signature reviewed and all true (rule b); folio 60/60 reviewed, Wilson lower bound 0.940 (rule a); 3 earlier false-positive classes fixed, each with a preserve test | Recall. `numbers.disagree`, `furniture.source_slug` and `story.repeat` have 0 corpus hits and stay advisory; slugs are known to print, so slug recall is weak. The reviewer was another hy4 agent, not an independent model |
| Gaps the plan cannot answer are counted, not hidden | `precision.md` "Gaps for DK0449" | `gap.sitting` 72, `gap.item_identity` 228, `gap.folio_section` 12, `gap.coverage` 1 | - |
| Code quality | ruff, pyrefly, lint-imports on owned files | pass, 0 errors, 13 kept; `editors_read.py` 661 lines | - |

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
| Follow-up (22 Nov): `furniture.source_slug` has recall (manager-gated on 67a1f786) | the check now compares whole printed source lines against the plan's owner labels; frozen `--judge-only` on 72 cached plans vs an independent printed-label oracle | 74 findings = 74 oracle hits (recall 0 → 74/74); 6/6 signatures reviewed true (Wilson 0.61–1.00); 5 synthetic red/preserve tests; on 67a1f786: ruff and pyrefly clean, 35 passed, 9 xfailed. The new live-day strict xfail still fails: 9 credit lines in flow/desks.py print plan labels | Recall on formats the corpus lacks; a stated name that equals another source's label could be flagged |

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; the editor's read gates 10 checks.
- **Next action:** wave-2 lanes flip the strict xfails; DK0449 adds the sitting and item ids so the gaps close.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
