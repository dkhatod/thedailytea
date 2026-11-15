---
id: TASK-DK0036
title: "Front page: display type, deck and a rail beside the lead"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

A newly composed edition's front page reads like the approved study: the lead
story prints a display headline with its deck and byline under a wide plate, a
four-column rail stands beside it holding one-line briefs, and every one of those
elements is measured by the composer so no cell clips. Old editions keep their
frozen rendering.

## Non-goals

- No change to the ingestion pipeline, selection rankers, windows or caps.
- No live embeds, autoplay, or third-party players.
- No re-pagination of existing editions; the new type and rail apply to newly
  composed editions only.
- No drag-and-drop or user-positioned blocks; the composer still chooses spans.
- No "Also inside" contents strip, end-of-paper footer or drop cap (the study's
  furniture beyond the lead, deck, byline and rail).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** make the block's type a *stated* property of the authored
  layout (a block `style`), not a rule inferred from page position, so a user can
  later re-style a block without a code change; and prove the whole thing on a
  solver-produced page in Chromium rather than on a hand-built fixture.
- **Raw material:** `docs/mockups/newspaper-front-page.html` (the approved
  spread), `docs/paper-page-design.md` (the measured contract), ADR-0017,
  `backend/app/composition/layout.py` (`_rows_per_block`, `_candidates`),
  `backend/app/core/papers.py` (the shipped `front_page` preset),
  `frontend/src/lib/reader/PlacedSheet.svelte` (headline is hard-coded 22px, and
  neither deck nor byline prints), `frontend/tests/page-calibration.e2e.ts`, and
  the current render `harness-local/tmp/composed-v4.png`.
- **Method and tools:** measure with the committed metric tables at the size each
  role prints; add `style` to layout blocks with a derived default; print the
  deck (`summary`) and byline (`author`) on a lead's first part; give the lead a
  21:9 plate; author a front section of lead + rail blocks; verify in Chromium
  with the existing geometry and calibration tests, repinned to the new solver
  plan.
- **Independent proof:** Chromium measures the composed page: the lead's computed
  headline size is 38px, its deck and byline are present and inside its cell, the
  rail stands beside the lead (two blocks sharing rows), and the calibration test
  still bounds foot-of-page filler per part; `make verify-full` is green.
- **Rewritten ask:** implement both slices in one task — the display type step
  with deck and byline, and the rail beside the lead — measured, documented, and
  proven in the browser.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add block `style` (`lead`, `story`, `brief`, `rail`) to the layout schema with
   a derived default; freeze it with the edition and expose it to the renderer.
2. Measure what each role prints: title at 38/22/17px, deck at 15px, byline one
   row, plate 21:9 for a lead.
3. Print it: headline size by style, deck and byline on a lead's first part,
   rail items as one line of type.
4. Author a `front_page` section with a lead block and a rail block; play the
   solver's arrangement over it.
5. Repin the fixture from the generator, measure in Chromium, run the gates.

## Progress
- 2026-10-20: Block roles (`lead`/`story`/`brief`/`rail`/`panel`) with an authored
  `style` on layout blocks and a derived default (the opening item is the lead, a
  block of four columns or fewer is a brief). The composer and the page apply the
  same rule, so a headline's size and its reserved rows agree.
- 2026-10-20: Type step and story furniture: 38/22/17px headlines, a 17px italic
  deck, a byline with a rule, a kicker on the lead, and a 21:9 lead plate. The
  furniture is summed in pixels and converted once, so a front page does not lose
  a row per piece.
- 2026-10-20: The front page is now two modules in the shipped preset: a lead
  block and a rail block beside it, then a "Latest" section for what the front
  page did not take. Cut counters count distinct items so two sections over the
  same pool do not double-count.
- 2026-10-20: Solver fix: a block's room is what its own band leaves, and the
  blocks of a section fill the page's band before any continuation takes a page.
  Before this, a continuing lead took the page and the rail was dropped.

## Recall
### 2026-10-20T22:01:45+00:00 composition: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/layout.py` (roles, furniture, band fill)
- `backend/app/core/papers.py` (front page = lead + rail, then Latest)
- `frontend/src/lib/layout/page.ts` (`roleOf`, `ROLES`), `adapt.ts`, `types.ts`
- `frontend/src/lib/reader/PlacedSheet.svelte` (role type, kicker, deck, byline)
- `docs/paper-page-design.md`, `docs/adr/0017-columnar-page-and-media-panels.md`
- `frontend/tests/page-calibration.e2e.ts` (front-page shape proof)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  gate: make verify-full
  evidence: 674 backend, 334 Vitest, 70 Playwright passed
- kind: criterion_met
  criterion: a lead prints a display headline beside a rail in the same band
  evidence: test_layout_split.py::test_a_rail_shares_the_band_with_the_lead and page-calibration.e2e.ts "the front page prints a lead beside a rail"
- kind: criterion_met
  criterion: the deck and byline print and are measured
  evidence: PlacedSheet renders `.story-deck`/`.story-byline`; layout.py charges their pixels; the browser test asserts both on the lead
- kind: criterion_met
  criterion: old editions keep their frozen rendering
  evidence: roleOf falls back to section style/position only for editions with placements; no stored edition is rewritten

## Blockers
- The rail holds text only: a media strip inside the rail (the study's four
  pictures under the briefs) needs a rail block whose media items print as
  compact tiles. Panels stay full-width blocks for now.

## Terminal Status
- **Current state:** IN_PROGRESS - type step, furniture, rail and preset land;
  every gate is green.
- **Next action:** review the composed front page, then either set
  READY_FOR_REVIEW or add the rail's media strip.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
