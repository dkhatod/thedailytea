# T5c: the line the paper already prints

- **Task:** T5c. One variable: what the index line under the nameplate prints.
- **Date:** 2026-11-09.
- **Status:** the line carries **what leads** (the lead block's page extent) and
  **what the edition holds** (every section with the page it starts on), in the
  row the composer already charges. No block, page or layout field was added.
  The clause that only partly passes is §5 clause 4, and the measurement that
  decided it is in §3.
- **Pre-registration:** `harness-local/probe/t5c/PLAN.md`, written before the
  first render.

---

## 1. What was tested

T5b established that page 1 is 33 of 39 rows full (`a1_bottom_row` 33) before a
contents block is reached, and that the block's 8 reserved rows have no
placement, so the block prints no row. The cheaper hypothesis: **the line the
paper already prints is the free carrier.** It is drawn on A1 in one row the
composer charges (`INSIDE_ROWS`), in small label type.

Before: `INSIDE FRONT PAGE A1 · LATEST B1`
After:  `INSIDE LEAD A1–A10 · FRONT PAGE A1 · LATEST B1`

## 2. The change (3 files, +146 −2)

| file | what |
|---|---|
| `frontend/src/lib/layout/page.ts` | `LeadEntry` (`from`, `to`); `leadExtent()` reads the pages a block prints on from the placements; `placedPages` puts `lead` on page 1 only |
| `frontend/src/lib/reader/PlacedSheet.svelte` | the index line draws the lead token first, in the same voice; `overflow-hidden` on the row so no material can make the line grow |
| `frontend/src/lib/layout/page.test.ts` | +76 lines, three tests: the token, the extent across pages, no token when page 1 holds no lead |

**Why the reader and not `compose.py`.** `page.inside` does not exist in the
composer; the reader builds it from the edition it was given
(`frontend/src/lib/layout/page.ts:366–390`). Writing the line in the composer as
well would be the same rule in two places, and storing it would need a new field
on the edition — the thing the pass rule forbids. The composer is untouched, so
the captured edition is the *same bytes* in both arms.

**What leads is read, not invented.** `roleOf()` already answers it — it is the
reader's copy of the composer's `role_of`, and it handles authored styles and
derived ones. `leadExtent()` then takes the block's own placements: every part of
a continued story carries its block key (ADR-0019), so A1–A10 is a fact from
`edition_items`, not a count.

## 3. The measurement that changed the token

The first implementation named the lead by its **headline**, the reading the
earlier probe used (`production-probe.md` §1 clause 2). Measured in the real
reader, edition 4, from the DOM:

| token | text | chars | width used | row | verdict |
|---|---|---|---|---|---|
| before | `INSIDE FRONT PAGE A1 · LATEST B1` | 32 | 247 of 674 px (37%) | 26 px, `scrollHeight` 24 | one line |
| headline | `INSIDE LEAD What Google and Reddit's bad days have in common A1 · …` | 91 | 607 of 674 px (90%) | 26 px, `scrollHeight` **34** | **two lines, clipped** |
| extent (shipped) | `INSIDE LEAD A1–A10 · FRONT PAGE A1 · LATEST B1` | 46 | 357 of 674 px (53%) | 26 px, `scrollHeight` 24 | one line |

The row is 26 px and one line is 15 px, so a second line is 34 px of content in a
26 px row: it overflows, and with `overflow-hidden` the reader loses
`LATEST B1`. That is clause 6 failing, so the headline token was rejected on the
measurement, not on taste. The free row holds about 85 characters of this type;
a 50-character headline plus the surviving section list is 91. The headline is
also printed 20 px below the line in 38 px display type — the token would have
said the page's loudest thing twice in small capitals.

The sheet is one fixed 674 px layout scaled to the viewport (scale 0.67 at 1440,
0.43 at 390), so both widths wrap at the same character count. The phone is not
the tighter arm; it is the same arm, smaller.

## 4. The two arms

| | before | after |
|---|---|---|
| edition | `df84816f-b8dc-4e30-a895-f0930801c50c` (number 4, 2026-08-09) | the same edition, unchanged |
| code | `3aa4c07` + T5b diff (reader files identical to `681f5a8`) | `681f5a8` + this diff |
| pages | 19 (A1–A10, B1–B9) | 19, same pages |
| items placed | 23 | 23 |
| stories on A1 | 5 (lead + 4 rail) | 5 |
| A1 bottom row | 33 of 39 | 33 of 39 |
| index line | `INSIDE FRONT PAGE A1 · LATEST B1` | `INSIDE LEAD A1–A10 · FRONT PAGE A1 · LATEST B1` |
| page 1 DOM text | date, `5 STORIES · 2 SOURCES`, `A1 OF 19`, line, `FRONT PAGE`, lead, byline, rail | identical plus the lead token |

Only the index line's own text differs. A1's innerText diff is the two added
lines and the `·` moved to the front of `FRONT PAGE A1` (the separator rule now
wants one when the lead token is present); nothing else on the page changed. No
story, block, row, page count or nameplate field moved.

## 5. Verdict, clause by clause

| # | clause | verdict |
|---|---|---|
| 1 | one variable: what the INSIDE line prints | **pass.** The composer did not run: both arms are the same stored edition, so the variable is the line and nothing else. |
| 2 | both arms through the real reader at 1440 and 390, headless, artifact A | **pass.** After: 38 frames, all 12 `capture-a.mjs` checks PASS (`viewport is 1440x900@1` / `390x844@2`, `every page box is whole`, `no blank frame`, `no stale shutter`). Before: T5b's `A-control/4`, the same edition and method, and `git diff 3aa4c07..HEAD` on both reader files is empty. Rejected variant: measured with the headline token (§3) on the same edition. |
| 3 | same account, clock, settings, material | **pass.** Same account, same paper, same edition id, no compose and no seen-set rewind. |
| 4 | says what leads and what the edition holds — or, when nothing is held, what is inside with page letters | **partial, by measurement.** It says what leads as the lead block's extent (`LEAD A1–A10`) and holds the full section map with page letters (`FRONT PAGE A1 · LATEST B1`). It does **not** name the lead by its headline: that token overflows the row by one line (§3). The "nothing is held" branch is unchanged: a paper with one section charges no index row, so it prints no line (`page.test.ts` "prints no index for a paper with one section"). |
| 5 | no page, block or story-count change | **pass.** 19 pages, 23 placements, 5 stories on A1, bottom row 33 of 39 — identical. The line fits its own row (`scrollHeight` 24 ≤ 26) instead of growing it. |
| 6 | nothing already on the line is lost | **pass.** The after DOM text contains `FRONT PAGE A1` and `LATEST B1`; the whole line is one visual line at both widths. |
| 7 | `make verify-fast` passes | **pass.** ruff clean, Pyrefly 0 errors, import-linter 5 contracts kept, pytest 1,321 passed 6 skipped, workbench 364 passed 3 skipped, svelte-check 0 errors; full vitest 1,232 passed. |

Six of seven clauses pass; clause 4 passes for "what leads" only in the extent
form.

## 6. The half-second read

- **Before, 1440 and 390:** "two sections, and the second starts on B1." The
  reader cannot tell that the story in front of them runs to A10, nor that ten of
  the nineteen pages are that one story.
- **After:** "the paper leads with one story that runs A1–A10, then a Latest
  section at B1." The extent is the fact page 1 could not otherwise show; it costs
  110 px of a row that had 427 px spare.
- **Lost:** nothing. The phone renders the same line at 4.3 px screen type, as it
  already rendered the 32-character version at 3 px — the paper view is one
  scaled sheet, and this change does not alter that.

## 7. Provenance, artifact A

```yaml
artifact: A                      # published-edition render, drawn by the real reader
edition: df84816f-b8dc-4e30-a895-f0930801c50c      # number 4, local date 2026-08-09
code_revision: 681f5a8 + this task's diff (dirty: yes)
layout_ran: composer             # edition composed by ComposeService; not re-composed for this capture
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/4
viewport: 1440x900@1
result: rendered                 # 19 pages, A1-A10, B1-B9; all 12 capture checks PASS
partial: no
```

```yaml
artifact: A
edition: df84816f-b8dc-4e30-a895-f0930801c50c
code_revision: 681f5a8 + this task's diff (dirty: yes)
layout_ran: composer
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/4
viewport: 390x844@2
result: rendered                 # 780x1688 PNGs, all 19 pages, no blank or stale frame
partial: no
```

Before arm: `harness-local/probe/t5b/A-control/4/` (same edition, same method,
recorded in `docs/studies/production-t5b.md` §6). After arm:
`harness-local/probe/t5c/A-after/4/` (`capture.json`, `capture.log.json`, 38
PNGs). Line geometry: `harness-local/probe/t5c/line-before.json` and
`line-after.json`, measured by `measure-line.mjs`. The PNGs could not be viewed
in this run (image reads are refused in this session), so no visual claim is
made beyond the DOM text and the capture harness's own geometry checks. The dev
account's hour was spent by the first two runs; the after-arm capture reused the
session cookie instead of logging in again (`reader-drive.mjs` gained a
`TDT_COOKIE` path for that, in the git-ignored `harness-local/`).

## 8. What was refused, and what remains open for ADR-0072

Refused:

1. **Any change to `backend/app/services/compose.py`.** The line is a projection
   of decisions the composer already made; a second copy of that rule in the
   composer is a defect even while both pass.
2. **A new block, page or layout field** — the T5b result stands: page 1 has no
   room and the block's reservation has no placement.
3. **Reserving a second row** so the full headline fits. That changes
   `INSIDE_ROWS`, moves every block below it, and is a pagination change, not
   furniture.
4. **The headline token** (`LEAD <headline> A1`), rejected on the 34-in-26
   overflow (§3) and on repeating the display type 20 px above itself.
5. **A one-section line.** It needs a reserved row the composer does not charge.
   Left as it is, and reported.

Open for ADR-0072:

1. **What the free row can say is about 85 characters.** That is a furniture
   budget, and it is the real ceiling on "orientation without a block" — not the
   pointer semantics T5/T5b were chasing. A design that wants the lead's headline
   on page 1 needs a row, and a row is a page-contract change.
2. **"What leads" as an extent is only as good as the block key.** An edition
   whose lead block has no `blockKey` (pre-schema-3) prints no token; the line
   then says exactly what it said before. That fallback is untested on real
   pre-contract material — the account holds none.
3. **The one-section day is still unoriented.** A short paper charges no index row
   at all, so it cannot say what it holds. This is the same "no room" answer as
   T5b, one level down, and it is where option D (a reference section) would earn
   its space.
4. **The index line names sections, not stories.** A four-section paper still gets
   four names and four letters; nothing points at a second story inside a
   section. That is the pointer question, untouched here.
