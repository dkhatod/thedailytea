---
id: TASK-DK0529
title: "ED1: the edition route draws the composed paper and a headline opens its reader"
owner: "Dhruv Khatod"
branch: ""
base: "03f81b35edba027f482ef1751133ffa3687a4e08"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

A signed-in reader opens their own edition URL and sees the paper the engine composed, drawn by
`PagePlanView` at the frame their device asks for, and clicking (or Enter/Space on) a printed
article's title opens that exact article in the reader. Done means both are proved in a real
browser on a real stored plan, and a primitive with no item id is not clickable.

## Non-goals

- No new plan format, no second renderer, no new reader screen (the in-app article view already exists).
- No backend composition change (`backend/app/curated/flow/**` is PG3's), no style/magazine rows, no
  cut-out API, no wall/feature work.
- No app chrome or global style redesign; the page route may size its own host only.
- No new dependency.

## Definition
- **Assumptions and readings:** The brief's premise is "the edition route does not draw the plan",
  but the code says otherwise and I read the code before the brief: `/edition/{id}`
  (`src/routes/edition/[editionId]/+page.server.ts`) 303-redirects to the canonical
  `/papers/{slug}/editions/{number}`; `loadEdition` sets `edition.planUrl` from `composer_version`
  `curated/*` (`src/lib/server/editions.ts:164`); `ReaderState.selectFrame` fetch-loads `phone`
  below 700 px and `a4` above (`src/lib/reader/state.svelte.ts:819-870`); `Sheet.svelte` draws the
  plan through `CuratedPage`; a title with an item id renders a native `<button
  data-article-control>` and `onArticleClick` opens the existing article overlay for the item found
  in `edition.items`. Reading chosen: the goal is the reader-visible outcome — paper drawn, headline
  opens its article — so I first prove the real surface on a real stored plan and fix only what the
  browser proves broken. Building a second path beside a working one would be the defect.
- **Questions asked:** none needed — the owner asked a yes/no product question ("does this work?"),
  the brief names the outcome, and a verification-first pass is the reversible reading.
- **Beyond the ask:** A world-class reader app also proves the failure states: the plan read fails,
  a phone frame is missing (falls back to A4 with a notice), a title has no item (not a link), and a
  title's item is missing from the edition payload (not a dead button that opens nothing). The test
  suite should hold those so the next lane cannot silently unwire the paper.
- **Raw material:** the real stored plan in the dev database (edition `4dad2857-…`, `curated/10`,
  A4 + phone rows, 12 pages, 219 primitives with item ids, 258 without; 57 edition items), the
  plan schema `backend/app/curated/contracts/page_plan.py`, the three reader files above, and the
  code's own tests (`frontend/src/lib/reader/*.test.ts`, `frontend/src/lib/curated/page-plan.test.ts`).
- **Method and tools:** run the real API (uvicorn, own port) and the real SvelteKit dev server (own
  port) against the dev database; drive Chromium with Playwright, set the dev session cookie, open
  `/edition/{id}`, screenshot A4 and phone, click a title, screenshot the article, repeat by keyboard;
  assert a no-item primitive is not a button/link. Write the failing test first for any defect.
- **Independent proof:** the browser screenshot of the real stored plan at the edition URL, the
  article screenshot whose title matches the clicked primitive's text and whose underlying item id
  matches the plan (read from the DB), a JSON probe of the plan's item/no-item primitive counts, and
  a vitest case that fails if the edition route stops handing the plan to the reader.
- **Rewritten ask:** Prove, in a real browser on a real composed edition, that the reader's edition
  URL draws the composed paper at the device's frame and that a headline opens its own article; fix
  exactly what does not, keep one renderer and one reader, and report honestly what a fixture would
  have hidden.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A signed-in reader at `/edition/{id}` (or `/papers/{id}/editions/{n}`):
  the SvelteKit reader draws the plan it fetches from `/api/editions/{id}/plan/{frame}`, and a
  click on a printed title opens the item's article view.
- **Plausible failure:** the plan read fails at the boundary between the frozen stored artifact
  and today's contract (the artifact is a versioned record, the contract is extra="forbid"), so
  the reader gets no plan and draws nothing while every unit test of the plan's shape passes.
- **Falsifier:** a stored plan that still carries a field the current contract dropped must
  still be served (200, field intact). Today it answers 500. Valid case that must pass: a plan
  with the current shape still serves with its envelope and ETag. Real surface: the browser
  draws the stored A4 and phone plans and a headline opens its own article.

## Plan
1. Prove the real surface first: real API + real dev web against the dev database, Chromium at
   the dev user's edition; record what fails.
2. Failing test for the one failure found (the plan read re-validating a frozen artifact), fix
   the route to serve the stored artifact, re-prove in the browser (A4, phone, click, keyboard,
   no-item primitive).
3. Guard the owner's click rule in the frontend render test; focused checks; scratch cleanup.

## Progress
- 2026-12-02: KICKOFF. Read the code before the brief's premise: `/edition/{id}` already
  303-redirects to the canonical reader, `loadEdition` already sets `edition.planUrl` for
  `curated/*`, `ReaderState.selectFrame` already fetches `phone` under 700 px and `a4` above,
  `Sheet`→`CuratedPage` already draws the plan, and `Text.svelte` already renders a title with
  an item id as a native `<button data-article-control>`. So the work is proof first, not a
  second renderer.
- 2026-12-02: real surface found ONE failure: `GET /v1/editions/{id}/plan?frame=a4` answered 500
  for the newest real curated plan (`4dad2857`, `curated/10`, 30 Nov): 477 primitives carry the
  removed `hard_edge` and 30 pages the removed `continued_on`, and the route re-validated the
  frozen artifact through `PagePlan` (`extra="forbid"`). The browser therefore drew no plan.
- 2026-12-02: red-first test (`test_the_plan_route_serves_a_plan_stored_before_a_field_was_removed`
  -> 500, extra_forbidden), then the route serves the stored row unchanged; test green.
- 2026-12-02: browser re-proved: `/edition/{id}` settles on the canonical reader, 24 A4 sheets
  from 12 plan pages, 4 title buttons on the opened spread; click opens the item's article with
  the printed headline and its stored body; Enter and Space both open; Escape returns focus to
  the button; a no-item text (402 in the plan) is a `<p>`, not a button or a link, and opens
  nothing; a 390 px context requests `/plan/phone` and draws 21 phone sheets.
- 2026-12-02: found, NOT fixed (outside this lane): the paper's newest compose (2 Dec 12:13)
  failed in the engine with `exhibit_plate_too_tall`, so the reader shows the 30 Nov edition
  under a compose-failure banner; the banner also overlaps the reader bar and intercepts its
  clicks. Separately, the curated compose fixture itself is red at this tip: `BodyCut` refuses
  with "a cut's blocks and indices disagree", so every compose-based test in
  `backend/tests/test_edition_plan_api.py` fails at base (7 tests), independent of this diff.

## Recall
### 2026-12-02T16:29:34+00:00 frontend: RULE-010, RULE-009
### 2026-12-02T16:29:34+00:00 editions: none
### 2026-12-02T16:29:34+00:00 rendering: none
### 2026-12-02T16:52:22+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Screenshots: `harness-local/review/ed1/` — `ed1-edition-a4.png`, `ed1-inside-p8.png`,
  `ed1-article-open.png`, `ed1-inside-p8-article.png`, `ed1-edition-phone.png`,
  `ed1-noitem-not-clickable.png`
- Diff: `backend/app/api/v1/editions.py` (plan route serves the stored artifact),
  `backend/tests/test_edition_plan_api.py`, `frontend/src/lib/curated/Primitive.render.test.ts`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The edition URL draws the reader's own stored paper | browser probe, `harness-local/review/ed1/ed1-edition-a4.png` | 24 A4 sheets from 12 plan pages, 0 "could not be loaded" | one real edition only (the dev DB's newest curated plan); a fresh compose could not be made at this tip |
| A printed title opens its own article | click `[data-article-control="5b9ab002…"]`, `ed1-article-open.png`; page 8 click, `ed1-inside-p8-article.png` | overlay title = printed headline + source; body paragraphs from `/v1/item-versions/{id}`; `Escape` restores focus to the BUTTON | Chromium only; not tried in Safari/Firefox or with a screen reader |
| The click is keyboard reachable | focus + `Enter`, then focus + `Space` | both opened; focus ring `outline: solid 2px` | not proved with a real switch device or VoiceOver |
| A primitive with no item is not a control | DOM probe + click on a folio text | 402 no-item texts; tag `P`, no button/anchor, click opens nothing | does not cover an item id that is in the plan but absent from the edition payload (that case is gated by `interactiveItems`) |
| The plan read serves a frozen plan whose contract dropped a field | `uv run pytest backend/tests/test_edition_plan_api.py -k stored_before` | 1 passed (500 before the fix) | the normal compose→store→read path is red at base (`BodyCut`), so this green does not re-prove it |
| The frame follows the device | 390 px Chromium context | `/plan/phone` requested first, 21 phone sheets; A4 read only for print | the 700 px breakpoint is a code constant in `reader/state.svelte.ts` (out of lane, and a knob-not-data smell) |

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
- None for this task. Outside it: (1) the current curated compose refuses every fixture in
  `test_edition_plan_api.py` with `BodyCut: a cut's blocks and indices disagree` (7 tests red at
  base, composition-owned); (2) the dev paper's newest compose failed `exhibit_plate_too_tall`,
  so the reader shows the previous edition under a banner that also overlaps its bar.

## Terminal Status
- **Current state:** EVIDENCE READY — focused checks green. Not gated: the manager runs
  `make verify-fast`/`--full`.
- **Next action:** manager review of the diff and the screenshots; decide whether the compose
  reds (BodyCut, `exhibit_plate_too_tall`) are the composition lane's next step.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
