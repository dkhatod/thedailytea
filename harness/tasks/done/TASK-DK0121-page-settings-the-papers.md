---
id: TASK-DK0121
title: "Page settings: the paper's own size and margins"
owner: "Dhruv Khatod"
branch: ""
base: "56cfcafcfa9bfe6a42f895184365c3e82a54878a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

A reader can set the paper's own page in the settings surface: A4 or US Letter,
and the four margins in millimetres. The composer prints onto that page, so the
preview and the next edition change shape. A value the paper cannot print is
refused when it is saved, naming the field.

## Non-goals

- Page sizes beyond A4 and US Letter. The composer's `PAGE_SIZES_MM` holds two
  names; more sizes is a separate decision with its own tests.
- The page budget's meaning (the docs say a floor, the mockup says a cap). That
  is a schema question, not a settings control.
- Hand-placed pages: a blank page, a cover page, a story pinned to a page.
- The reader's own page geometry. It already reads `editions.geometry`.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** bound the margins in the API as well, so a client that
  skips the form cannot blank a paper with 300 mm margins. Today the API accepts
  any non-negative integer, and the composer then finds no rows. Also prove the
  composer honours the page, rather than asserting the form did.
- **Raw material:** `backend/app/composition/sheet.py` (`PAGE_SIZES_MM`,
  `Margins`, `geometry_from_layout`), `docs/composer-design.md` §5.1 (the grid
  as built: 12 columns, rows = content height / leading, masthead 6 rows, bottom
  strip 4), `docs/data-model.md` (page budgets), `frontend/src/lib/paper/layout.ts`
  (`applyLayoutForm`), `docs/mockups/settings/composer-v2.html` (the page
  controls a reader was shown).
- **Method and tools:** test first — pytest for the API bound and for compose
  fitting a page with tighter margins, vitest for the form parse, Playwright for
  the saved value and the drawn preview. Harness captures for what breaks.
- **Independent proof:** the composer's own preview answer (`/preview`) reports a
  different page count for a page with wider margins, and `make verify-full`
  passes on the final revision.
- **Rewritten ask:** add a Page group to the paper settings — A4 or US Letter,
  four margin boxes in millimetres — parse and bound it in one place, refuse an
  impossible value at save naming the field, and let the drawn preview and the
  next edition follow it.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Backend: give `Margins` the bounds a page can hold (6–40 mm), so the service
   validation refuses the rest through the `ValueError` it already catches. Test
   the bound, and test that compose fits fewer rows on a smaller content box.
2. `paper/layout.ts`: read `type.page` and `type.margin_mm` in `applyLayoutForm`,
   keep the stored value when the form does not carry it, and refuse out-of-range
   numbers naming the field. Vitest first.
3. `SettingsSurface.svelte`: a Page group — two size tiles drawn at true aspect
   ratio, four margin boxes, a reset to the default margins — wired into the one
   draft, its dirty count and the one save. Playwright first.
4. Gate, capture, commit.

## Progress
- 2026-11-02: Scope agreed with the owner: "page settings". Page budget and
  hand-placed pages are out. A page shape the composer cannot print is refused
  at save, naming the field — which is what the API already does for an unknown
  size name, and what it does not do for a margin that leaves no room.

## Recall
### 2026-11-02T21:04:25+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte` — the folded Page group, wired into the one draft
- `frontend/src/lib/paper/layout.ts` — `PAGE_CHOICES`, `PAGE_EDGES`, `DEFAULT_MARGINS`, `MARGIN_MIN_MM`/`MARGIN_MAX_MM`, `pageOf`, `composable`
- `backend/app/composition/sheet.py` — `MARGIN_MIN_MM`/`MARGIN_MAX_MM`, the bounds the save path applies
- `backend/app/services/layouts.py` — refuses a margin outside that band (`type.margin_mm`)
- `frontend/src/routes/papers/settings.page.e2e.ts` — four cases, including the legacy-key regression
- `frontend/tests/fake-api.mjs` — `PAGE_PROFILE`, `LEGACY_PROFILE`, and `deadKeys()` so the double validates like the API

## Claims
- kind: gate_passed
  command: make verify-full
  result: pass on this revision
  evidence: 1005 fast + 426 slow pytest, Vitest 111 files, Playwright 418/418
- kind: criterion_met
  criterion: A reader can choose A4 or US Letter and set the four margins in millimetres.
  evidence: `frontend/src/routes/papers/settings.page.e2e.ts` — "the page saves its size and margins, and a reload keeps them"
- kind: criterion_met
  criterion: The composer prints onto that page.
  evidence: `backend/tests/test_composition_layout.py::test_the_layout_s_margins_decide_how_much_type_a_page_holds`
- kind: criterion_met
  criterion: A page the paper cannot print is refused at save, naming the field.
  evidence: `backend/tests/test_layout_service.py::test_the_frozen_type_must_print` (9 mm, 41 mm) and the surface's sentence in `settings.page.e2e.ts`

## Blockers
- none

## Terminal Status
- **Current state:** Code, tests and docs are complete; `make verify-full` passes on this revision. Needs the owner to look at the Page group and decide whether more page sizes are wanted.
- **Next action:** Owner review; then PR.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
