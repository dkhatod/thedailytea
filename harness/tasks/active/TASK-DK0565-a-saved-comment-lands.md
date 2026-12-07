---
id: TASK-DK0565
title: "A saved comment lands beside its passage, not at the top of the column"
owner: "Dhruv Khatod"
branch: ""
base: "9e23518e6d408ccd49791d1fd05d9b479f06c7d0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-07"
updated: "2026-12-07"
---

## Goal

A comment saved on a selected passage shows beside that passage at once, in the reader the paper opens, with no reload. Done means: the card's measured top sits within 40px of its passage's top in the gutter, on the first frame it is drawn, and the reading has not moved.

## Non-goals

- The notebook's own margin (`NotebookMargin.svelte`) and its placement.
- The comment API, marks schema, colours, and the notes panel (`ReaderNotes`).
- The below-article comment stack, which has no offsets by design.
- Any change to the paper's composition or the reader's typography.

## Definition
- **Assumptions and readings:** "reader view" is the article overlay the paper
  opens from a story headline (`/papers/<slug>/editions/<n>` → `ArticleReader`),
  and "it teleports to the top" is the *comment card*, not the scroll: I
  reproduced the card at `top: 0px` while its mark sat at viewport y=850, and the
  scroll never moved. "Loaded in its proper place after the notebook" is the
  remount, which re-measures everything. Chose this reading because the card is
  the only thing that changed place between the two observations.
- **Questions asked:** none needed — the reporter named the surface, the action
  and the recovery; the defect reproduced on the first attempt.
- **Beyond the ask:** the third report of one root cause (TASK-DK0083's composer,
  now the saved card) is a missing foundation, per law 5. The foundation is that
  placement is driven by the geometry it measures, not by a hand-written list of
  causes that must be remembered whenever a new one appears.
- **Raw material:** the live page at 1600×1000 on
  `/papers/8454b9df-6f1c-4b0b-9a93-e71e2fc7b166/editions/1`, where the open
  composer measured `top: 2790.59px` beside its block and the saved card
  measured `top: 0px`; `useMarginNotes.svelte.ts` `replaceWhen`;
  `ReaderComments.svelte` `tops[id] ?? 0`.
- **Method and tools:** drive the real page over CDP, record the card and scroll
  geometry around the save; then a Playwright falsifier on the reader lane's own
  fake API, run red on the old code and green on the new.
- **Independent proof:** the Playwright case measures the card against its
  passage in a real browser and fails on the old code; the reader's existing
  composer-placement and reading-position cases must stay green.
- **Rewritten ask:** make the gutter place a comment card from the geometry it
  measures, so every card — a new one included — is drawn beside its passage on
  first paint, and remove the hand-written cause list that let this happen.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the reader the paper opens from a story headline,
  with a gutter wide enough for comments; the consumer is a card drawn beside
  the passage on the frame it appears.
- **Plausible failure:** a card that is measured only when the *reader* decides
  to re-measure — a saved mark that no listed cause mentions stays unmeasured
  and falls back to the top of the column, which looks correct on a remount and
  wrong while writing.
- **Falsifier:** `tests/reader.e2e.ts` "a saved comment sits beside its passage,
  not at the top of the column", which measures the card against its paragraph
  in a real browser; plus the existing "the comment composer sits beside its
  block" and "starting a comment keeps the reading where it is" as the valid
  cases that must stay green.

## Plan
1. Reproduce on the live page and record the geometry (card, passage, scroll).
2. Make placement follow the geometry it measures: read the notes in the effect,
   observe the reading wrap and every card with a `ResizeObserver`, and delete
   the hand-written cause list (`replaceWhen`).
3. Draw a card only once it has an offset, so an unmeasured card can never sit
   at the top of the column; wait for that render before focusing the composer.
4. Prove red on the old code and green on the new, in the reader's own lane.

## Progress
- 2026-12-07: reproduced on `/papers/8454b9df-…/editions/1` at 1600×1000 over
  CDP. Open composer: `top: 2790.59px`, beside its block. After Enter: the new
  card `top: 0px` with its mark at viewport 850 while the surface stayed at
  `scrollTop 2000` — the card left its passage, the reading did not move.
- 2026-12-07: the e2e falsifier measured 778.7px between card and passage on the
  old code, and 4px with the fix on the live page and in the reader lane.
- 2026-12-07: the first fix hid an unmeasured card with `visibility: hidden`,
  which made the composer unfocusable — the existing focus case caught it, so
  the composer is now focused one render after it is measured.
- 2026-12-07: the whole reader lane ran 43 passed, 1 skipped (a `test.fixme`),
  2 failed. Both failures (`the momentum that closes the reader does not turn a
  page behind it`, `[Memory2] the article offers a quiet "Not this one"`) fail
  the same way in isolation and with HEAD's three reader files restored, so
  they are pre-existing in this tree and not this change.
- 2026-12-07: owner approved ADR-0146; the task is READY_FOR_REVIEW with the gate waived.
- 2026-12-07: probe comments were written to the local dev database while
  reproducing and removed through the reader afterwards; the reader's own
  pre-existing mark was left untouched.

## Recall
### 2026-12-07T05:38:27+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-12-07T05:38:30+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/useMarginNotes.svelte.ts`
- `frontend/src/lib/reader/ReaderComments.svelte`
- `frontend/src/lib/reader/ArticleReader.svelte`
- `frontend/tests/reader.e2e.ts` (falsifier)
- `frontend/src/lib/reader/ReaderComments.render.test.ts` (unmeasured-card rule)
- `docs/adr/0146-the-comment-gutter-places-cards-from-measured-geometry.md`
- captures: `ac807fb3-99d5-4f2f-ba80-9a4ad0168452`, `1b78eaaf-c91d-4af4-ac29-40a4d56196ef`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| A comment saved on a passage is drawn beside that passage in the real paper | CDP probe of `localhost:5173/papers/8454b9df-…/editions/1` at 1600×1000, `block` 6, first frame after Enter | new card 4px from its paragraph, `scrollTop` 2547 → 2547 | one window width, one article, Chromium |
| The same case fails on the code before the fix | `npx playwright test tests/reader.e2e.ts -g "a saved comment sits beside its passage"` on HEAD's three files | 1 failed: card 778.71875px from its passage | local lane only; CI does not run `reader.e2e.ts` |
| The case passes after the fix, with the neighbouring gutter cases | same command, four reader cases | 4 passed | not run on Gecko (`TDT_FIREFOX=1`) |
| A card with no measured offset is not drawn at the top | `npx vitest run src/lib/reader/ReaderComments.render.test.ts src/lib/reader/marginLayout.test.ts` | 16 passed, incl. the two new rules | SSR render proves markup, not geometry |
| Placement no longer depends on a hand-written cause list | `grep -rn replaceWhen frontend/src` | 0 hits | does not enumerate every reflow the observer sees |
| The changed surfaces type-check | `npm run check` | 0 errors, 3 warnings in untouched files | not the full gate |
| The class of defect is recorded once, not fixed a fourth time | `docs/adr/0146-…-measured-geometry.md` | accepted by the owner, 2026-12-07 | the code review of the ADR's wording |
| The task file and the seam record pass | `harness check --fail-on-seam` + `pytest harness/tests -q` | seam gate passed, 172 passed | `make verify-docs` is red before this diff: `scrub` finds a home path in `backend/_beat_demo.py:57` (commit 6cd69b14) |
| The two other red reader cases are not this change | `npx playwright test tests/reader.e2e.ts -g "the momentum…|\[Memory2\] the article offers…"` with and without the three reader files | 2 failed both ways, same symptoms | not diagnosed here; both fail before the reader's marks exist |

## Blockers
- none

## Terminal Status
- **Current state:** fixed, proved in the reader lane and on the live page, and the rule is recorded (ADR-0146, accepted 2026-12-07). Not gated (owner asked for targeted proof, not the full gate).
- **Next action:** run `make verify-full` before merge if the owner wants the gate.
- **PR:** not opened (no request yet).
- **Merge commit:** none.

## Verification

``` bash
npx playwright test tests/reader.e2e.ts -g "a saved comment|the comment composer sits beside its block|starting a comment keeps"
npx vitest run src/lib/reader/ReaderComments.render.test.ts src/lib/reader/marginLayout.test.ts
npm run check
```
