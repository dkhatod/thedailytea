---
id: TASK-DK0027
title: "Composer: reserve rows so a section prints its band"
owner: "Dhruv Khatod"
branch: ""
base: "3e655c44fc871f5eea3eb1aebf12adf01159a403"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

A section's first page reserves rows for its band, the way the first page already
reserves rows for the masthead, so the section letter, name and rule are part of
the frozen page rather than chrome drawn over it. `row` keeps meaning "absolute
page row", so the renderer derives the band's height from the first placement on
a section's first page and draws nothing it was not told to.

## Non-goals

- No schema change if the band height stays derivable from the first placement's
  row; only add a column if that turns out to be ambiguous.
- No change to existing editions: they carry no band rows, so they keep printing
  as they print today.

## Definition
- **Beyond the ask:** keep the band derivable instead of adding a column. The
  renderer already learns the masthead height from `items[0].row`; a section
  band is the same fact for every section's first page, so the frozen row numbers
  stay the single source of truth and no migration is needed.
- **Raw material:** `docs/reader-rebuild-design.md` §8, the mockup's `section-head`
  markup and CSS in `docs/mockups/reader-lab.html` (68px letter, 7px-tracked
  name, italic descriptor, double rule), `backend/app/composition/layout.py`
  (`MASTHEAD_ROWS`, the row coordinate decision), and
  `docs/composer-design.md` §5.1.
- **Method and tools:** test-first in `backend/tests/test_composition_layout.py`
  (first placement of a section starts at `MASTHEAD_ROWS + SECTION_BAND_ROWS` on
  the paper's first page, and at `SECTION_BAND_ROWS` on a later section's first
  page), then the solver, then a render test that the band prints and the text
  still ends where the composer measured.
- **Independent proof:** the layout tests, the existing page-fill test that no
  placement leaves its page, a server-render test containing the section letter,
  and `make verify-fast`.
- **Rewritten ask:** reserve rows for a section band in the composer so the
  section is printed on the page rather than drawn over it.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Layout tests first: band rows reserved on each section's first page.
2. `layout.py`: `SECTION_BAND_ROWS`, and band_top accounting next to the masthead.
3. `placedPages`: derive `bandRows` per page from the first placement's row.
4. `PlacedSheet`: draw the section head inside those rows.
5. Docs: `docs/composer-design.md` §5.1 and `docs/reader-rebuild-design.md` §8.

## Progress
- 2026-10-18: decision recorded before building. The owner was offered chrome
  over the measured rows, reserving rows, or no section head; they chose
  reserving rows, so the section is on the page because the composer put it
  there. Existing editions are untouched: they carry no band rows.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- The composer reserves `SECTION_BAND_ROWS = 4` at the top of every section's
  first page, by starting that section's `band_top` at the band height. Because
  the solver already compares `band_top + block rows` against the page capacity,
  the band is accounted for without any extra arithmetic, and `row` keeps meaning
  "absolute page row".
- The paper's first page therefore starts its text at
  `MASTHEAD_ROWS + SECTION_BAND_ROWS`, and a later section's first page at
  `SECTION_BAND_ROWS` (4 updated assertions).
- The renderer needs no constant: `placedPages` derives the head height from the
  first placement's row on a section's first page, and marks that page with
  `sectionStart`, so an edition composed before the band (first row 0) simply has
  no head to draw and prints exactly as it did.
- `PlacedSheet` prints the band inside the reserved rows: the letter at 64px, the
  spaced section name, a double rule.
- 41 backend tests (layout plus the real compose path), 262 Vitest cases,
  `svelte-check` 0 errors, ruff clean.
- NOT claimed: a browser look at the band from a recomposed edition. The sample
  fixture's hand-written placements predate the band, so it now draws a band
  inside rows that were sized for the nameplate alone — the sample needs its rows
  re-cut, which is the next small task.

## Artifacts
- `backend/app/composition/layout.py` (`SECTION_BAND_ROWS`, section `band_top`)
- `backend/tests/test_composition_layout.py`, `test_compose_service.py`,
  `test_edition_api.py`
- `frontend/src/lib/layout/page.ts` (`sectionStart`, derived head rows)
- `frontend/src/lib/reader/PlacedSheet.svelte` (the printed band)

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
- **Current state:** READY_FOR_REVIEW
- **Next action:** re-cut the sample fixture's rows so it shows the band, then R4b.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
