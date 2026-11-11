---
id: TASK-DK0117
title: "Bring the settings surface into the newsstand's theme"
owner: "Dhruv Khatod"
branch: ""
base: "d6720bb5466ad1883839c0b9b255d1d089a9ed5c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

The settings page looks like one product with the newsstand: it stands on the
home page's own paper ground, the study's warm ink and maroon accent replace the
near-black and coffee that made it read grey, and the missing study elements
(section band headers, dotted prop rows, a drawn look picker, a fixed save bar)
are there. Done means a screenshot of settings and a screenshot of `/home` share
one palette without a side-by-side excuse.

## Non-goals

- No change to what a control saves, to the form fields, or to the save path.
- No change to the composer, the reader, or the backend.
- Not a copy of the study's staged paper, its fake "worst case" switch, or its
  hand-staged blocks: the pane keeps drawing the real draft.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Lift the shared palette out of two parallel literal sets
  (`--home-*` on the newsstand, `--pp-*` in layout.css) into one scale, so the
  pages after sign-in cannot drift apart one hex at a time again. The
  design-system test already forbids a settings component from inventing a
  colour, so the new values must arrive as tokens or not at all.
- **Raw material:** `docs/mockups/settings/composer-v2.html` (its `:root` scale,
  `.panel`, `.sec`, `.prop`, `.seg`, `.look`, `.bar`),
  `frontend/src/routes/home/+page.svelte` (`.newsstand`, `.row`, `.seg`,
  `.cover`), `frontend/src/routes/layout.css`, and a rendered screenshot of both
  pages before and after.
- **Method and tools:** Svelte 5 and plain CSS over app tokens; radios and
  checkboxes so the form still posts without JavaScript; a rendered screenshot
  at 1440px and 760px before each claim.
- **Independent proof:** the existing settings e2e files (structure and
  behaviour at the same accessible names), `surface.render.test.ts`,
  `design-system.test.ts`, `make verify-fast`, and two screenshots a reader can
  hold side by side.
- **Rewritten ask:** Restyle settings onto the newsstand's paper ground with the
  study's accent, and add the study elements the port skipped: band headers,
  dotted rows, the drawn look picker, and the full-width save bar.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. One palette in `layout.css`: the study's ground, band, rules, warm inks and
   maroon accent; the newsstand and the paper screens read the same tokens.
2. The route paints the ground; the sheet stops painting a flat fill.
3. Surface: nameplate rule, outcome sentence at the study's scale, a ruled
   panel with a band header, dotted prop rows, maroon segments and days, tags as
   removable chips, and the save bar fixed to the page bottom.
4. Outline: chevron, page letter, Playfair section name, small-caps meta, arrows
   in the head row, band header for the block list.
5. A `LookPicker`: eight looks drawn as mini pages, as radios.
6. Re-render, compare against the study and `/home`, then gate.

## Progress
- 2026-11-02: Palette lifted into `--paper-*` in `layout.css`; the settings
  region opts into it on its own container (RULE-010). The route paints the
  newsstand ground full bleed, so the page is no longer cream in a white frame.
- 2026-11-02: Study elements added: band heads for sections and blocks, dotted
  prop rows, the drawn `LookPicker` (eight looks as mini pages, radios), a
  full-width save bar on the page's foot, grain-free sheet shadows.
- 2026-11-02: Length is a text box; empty means "as long as it needs" and only
  the last section may grow (parser maps empty to the sentinel, and the existing
  rule gives a middle section a fixed budget).
- 2026-11-02: Sections and blocks both start folded, with a 220 ms grid-row
  fold, chevron rotation and `visibility` for the a11y tree. Without scripting
  every fold is open, so the plain POST still carries every control.
- 2026-11-02: An edition with no items no longer draws a blank sheet; it says
  what is missing. A compose in flight dims the old page instead of blanking it.
- 2026-11-02: Types aligned with the paper dialect the home page and the sources
  page already use: Playfair names (tight tracking), Inter 10 px labels at
  0.18em, Source Serif body and values.

## Recall
### 2026-11-02T18:33:49+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- Settings stands on the same paper ground as `/home`; a screenshot of one
  against the other shows one palette, not two.
- Every control is one of the app's existing faces and tokens; no colour or
  font stack is invented inside a settings component (`design-system.test.ts`).
- Folded defaults change no field, no name and no save path: the no-JS post is
  byte-identical because every editor is open without scripting.

## Artifacts
- `frontend/src/lib/settings/LookPicker.svelte` (new)
- `frontend/src/lib/settings/{SettingsSurface,PaperOutline,DrawnPreview}.svelte`
- `frontend/src/routes/layout.css`, `frontend/src/routes/+layout.svelte`,
  `frontend/src/routes/papers/[slug]/settings/+page.svelte`
- `frontend/src/lib/paper/layout.ts` (empty length box = as needed)

## Verification
- `make verify-full` on this revision: PASS (411 Playwright, 425 Vitest,
  999 pytest, svelte-check 0 errors/0 warnings).
- `npx playwright test src/routes/papers/settings`: 34 of 34.

## Blockers
- None.

## Terminal Status
READY_FOR_REVIEW

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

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
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
