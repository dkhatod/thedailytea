---
id: TASK-DK0209
title: "make the spread generator account for a whole edition"
owner: "Dhruv Khatod"
branch: ""
base: "c41aaa044247fb4656c84fe685a48e1e64ef8d49"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

The Spread generator prints a complete edition, not five excerpt pages: every text block of
every story prints exactly once and in order, at A4 and at phone size, and a generated ledger
proves it. A composition that loses or repeats material refuses to resolve.

## Non-goals

No reader change, no page-model decision, no ADR, no settings. The workbench editions stay a
studio artifact. No mid-block (sentence) splitting — that is named as the next limit.

## Definition

- **Assumptions and readings:** "close these content-accounting gaps before proposing a
  reader port" reads as: the generator must account for its material before anything is ported.
  The alternative reading — keep the five-page study and label it as such — is rejected
  because the owner's next question is which page model the reader needs, and an excerpt
  cannot answer it. Chosen: make the composition complete first, and narrow every architecture
  claim in the same pass.
- **Questions asked:** none needed — the review listed six defects with sources, so the ask
  was specific. The one judgement made alone: a picture that will not fit steps down before
  text leaves the page, so a gesture survives at a smaller size.
- **Beyond the ask:** the ledger is not a test that can be skipped; it runs inside `resolve()`
  and raises. Every reason in the plan is now produced by the pass that drew the page, so a
  skipped move cannot leave a reason behind (the review found `plates-most-pictured` false on
  the frozen corpus; it now measures and picks the story with the most pictures).
- **Raw material:** `scripts/composition_workbench/plan.py`, the review's six defect reports
  with line numbers, `harness-local/review/plan-a4.json` / `plan-phone.json` (the saved plans
  whose phone opening printed blocks 0-1 then started at 4), the frozen ten-story corpus, and
  `docs/spread-plan.md`.
- **Method and tools:** accounting before aesthetics — `paginate()` consumes every block and
  creates continuations, `fit()` shrinks one page or grows one page per measurement,
  `measure-study.mjs` gained a foot-rule and a loaded-image check, and every claim about the
  same-ness of plans was rewritten as "one intent, format-specific composition".
- **Independent proof:** `measure-study.mjs` in Chrome measures every sheet against its own
  foot rule, its sheet edge, its column boxes and its pictures' natural ratio; the ledger is
  generated from the pages that printed and is asserted complete for both formats (48 A4
  pages, 94 phone pages, 338/338 blocks, 0 sheets over). Poisoning one page's printed range
  makes the ledger report the missing block, which a test checks.
- **Rewritten ask:** make the generator paginate instead of trim: carry trimmed blocks to a
  new page, split intent from composition, generate reasons from what was drawn, page the
  contents without truncation, print list blocks, measure against the foot rule and loaded
  images, and prove the whole edition with a ledger before anyone talks about the reader.

## Claims

- `resolve()` raises when a block is missing or repeated; both formats resolve complete.
- Contents pages list every story with the page each starts on, paginated by rows.
- Reasons come from the render pass, so `strip-on-most-pictured` is true on the frozen corpus.
- Loose `python -m composition_workbench.plan ... --measure` exits non-zero if a sheet stays over.

## Artifacts

- `scripts/composition_workbench/plan.py` (intent, paginate, compose, render, ledger, fit)
- `scripts/composition_workbench/measure-study.mjs` (foot-rule overlap, unloaded pictures)
- `scripts/composition_workbench/tests/test_plan.py` (23 tests)
- `docs/spread-plan.md` (rewritten: what changed, what is promised, what is not)
- `harness-local/review/plan-a4.html`, `plan-phone.html`, `plan-a4.json`, `plan-phone.json`,
  `harness-local/review/index.html` (gallery and ledger table)

## Blockers

None.

## Terminal Status

READY_FOR_REVIEW
