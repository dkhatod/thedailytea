> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The page contract

> Source of truth for: what a composed page is allowed to be. The composer
> (`backend/app/composition/layout.py`) enforces it, the conformance check
> (`backend/app/composition/page_contract.py`, `scripts/check_page_contract.py`)
> reports it, and the renderer reads the numbers the composer froze rather than
> its own copies.

A page is **a 12-column grid of fixed-height rows**. A default body line
occupies one row; compact brief lines are shorter, so their pixel heights are
summed and rounded up to rows. The page
contract bounds what may stand in that grid: where a placement may sit, when a
story may continue and when it must stop, how many pages a section may print,
how many lines each reading unit may take and what it truncates, the narrowest
measure and the tallest type, how a picture prints, how many rows furniture may
eat, and how the page ends.

Every bound below is a named constant in
`backend/app/composition/page_contract.py`. The **Constants** table is machine
read: `backend/tests/test_page_contract.py`
(`test_the_doc_constants_match_the_code`) fails when a number in this document
and the number in the module disagree, so this file cannot drift from the code.
Change a bound in both places, or not at all.

## 1. The page's anatomy

```text
row 0        nameplate (page 1 only, <= 6 rows)      running head lives in the margin, 0 rows
row 6        (a section's own first page later in the paper: band, <= 2 rows)
row 6        ┌───────────────┬────────┐
             │ lead, span 8  │ rail   │   a band: blocks side by side, closed by the tallest
             │ 2 text cols   │ brief  │
             │               │ brief  │
row 32       └───────────────┴────────┘
row 34-38    strip: at most 4 rows may be empty at the foot of a finished page
             foot rule + "No. 1 · A1 of 2" in the bottom margin, 0 grid rows
```

A **band** is a horizontal slice of the page. Blocks stand side by side in a
band; the band is as tall as its tallest block. A block closes its band and the
next block starts a new one. Position is fixed; only the size of a block's
content varies. A non-empty opening lead followed by an authored brief/rail
block uses the 8+4 arrangement: the rail sits to the right, not below a
full-width lead. That arrangement is a role constraint, not a fill-score
preference.

**How to read the numbers.** `row_span` and `lines` both count reserved grid
rows, not necessarily printed lines of small type. A4 at the default 18/16/10/16 mm margins gives a 674 px
measure and 39 rows at a 26 px leading; page 1 gives 6 of those rows to the
nameplate and none to a band, so it carries 33 rows of content. A section that
opens its own page *later* in the paper spends 2 of that page's rows on its band.

## 2. Grid confinement

1. A placement starts at `0 <= col` and ends at or before column 12:
   `col + col_span <= 12`. A block that cannot fit its band starts a new band;
   it never spills into the neighbouring columns.
2. A placement occupies whole rows on one page: `0 <= row` and
   `row + row_span <= rows_per_page`. Nothing prints outside its page.
3. Two placements may share a band, never a cell. Their rectangles must be
   disjoint on their page.
4. The first placement on a page starts below that page's furniture
   (§5), and every placement's rows and columns are read by the renderer from
   the stored values — the browser computes no layout.

*Violation codes: `grid_column`, `grid_span`, `grid_rows`, `overlap`,
`page_rows`.*

## 3. Continuation

1. A **continuation** is a part with `part > 1`. It starts at column 0 and spans
   all 12 columns. The page a story lands on is the story's alone; a narrower
   continuation would wrap two words a line beside a floated cut.
2. A story continues, at full width, for as many pages as it needs: **a section
   finishes its stories** (ADR-0019). If the edition's page ceiling (§4)
   prevents completion, composition fails rather than printing a partial story
   (ADR-0051). Historical editions may still carry a truncation foot line.
3. A **brief** and a **pointer** never continue. They are atomic: one
   placement, one page.
4. A page that opens nothing is a **continuation page**, and it is how a story
   finishes inside the paper. It is the jump, not a defect.
5. A brief on the paper's first page is a **pointer**: the same item prints in
   full later in the paper, under its own section, and the brief names that
   page. The brief stays one part and is not a continuation; the full story is
   a second placement of the same item in a different block, and the part-once
   index keys on the block. A teaser and its story count as one item.

*Violation codes: `continuation_width`, `continuation_pages`, `brief_parts`,
`story_parts`.*

## 4. Page budget and ceiling

A section's declared `pages` is a budget for starting reading units
(ADR-0033). It is not a licence to stop an already-started story: the composer
finishes that story inside the section, even if it needs more pages.

- The edition's internal ceiling is `EDITION_PAGES_MAX = 24`. When it prevents
  a selected item or story tail from printing, composition fails with
  `edition_page_limit`; it does not store a partial edition (ADR-0051).
- A dynamic section (`pages` absent, only the last section may) keeps its
  meaning: as many pages as the content fills.
- An item that does not fit at all is not silently dropped: it is cut with
  `cut_unplaceable` and appears on the paper's "Left out" page.
- `editions.page_count` equals the number of pages the placements are on, and
  the reader sees it (`A1 of 6`).

The brief bound, not the page count, is what stops a one-page section becoming
thirteen: a rail entry is at most eight rows, once.

*Violation codes: `edition_page_ceiling`, `page_count`.*

## 5. The reading units

A reading unit is a bounded amount of text. Every unit names its maximum lines
and what it truncates. The composer measures the unit *after* clipping it, so
the rows it reserves are the rows that print.

| Unit | Maximum | Truncates | Where it comes from |
|---|---|---|---|
| **Lead** | one page per part, ≤ 2 pages | body at the last whole block that fits; the tail prints the foot line | the item that opens the paper, or a block authored `style: lead` |
| **Story** | one page per part, within the section's budget | body at the last whole block that fits; the last part prints the foot line | any other wide story |
| **Brief** | 2 headline lines, 4 body lines, 1 source line; at most 8 grid rows including pointer and clearance | headline to 2 lines and body to 4 lines, at a word boundary, with `…`; the source prints on its own row beneath the body; never continues | a block authored `style: brief`, or a block of ≤ 4 columns, or a rail entry |
| **Pointer** | 2 headline lines | the headline to 2 lines, at a word boundary, with `…`; everything but the headline: no body, no deck, no byline; the page letter prints at the end of the same line | `style: pointer` / a `contents` block entry (ADR-0045) |
| **Line** | 2 lines of `title · subtitle · badge` | the joined line to 2 lines, with `…`; no body | the `line` look: listings, charts, release notes (design §5.3) |
| **Row** | 2 title lines, 1 meta line, 1 summary line at span 8+ | the title to 2 lines and the meta to 1; the summary prints only at span 8+ | the `row` look: podcasts, music, video lists (design §5.4) |
| **Tile** | 2 caption lines, 1 subtitle line | the caption title to 2 lines and the subtitle to 1; the picture is cropped to the block's one aspect, never clipped | the `tile` look, which replaces the media panel (design §5.5) |
| **Agenda** | 2 title lines, 1 meta line, plus one day header row per day change | the title to 2 lines and the meta to 1; entries without a time sort last, under one header | the `agenda` look: what is on, grouped by the owner's day (design §5.6) |

A **brief is not a short article**. It is a headline of at most two lines and at
most four lines of the author's own text — set at the ladder's 13 px step, in
the italic cut of the body face, because the rail prints a step smaller than
the lead body it teases (docs/in-brief-rail-design.md) — printed once, with
no continuation,
and the source's name on the row beneath it — the attribution a newspaper
rail entry carries. The composer clips the text, measures the clipped text,
and stores the clipped strings on the placement as `display.brief`. The
renderer prints that value; it does not re-clip and it owns no line constant.
The composer measures the clip in the italic face it prints, so a line it
charges is a line the page draws. That is what "charged at exactly what
prints" means on this page.

New compact entries carry `display.brief.compact = true`. Their headlines
use 16 px leading, their italic bodies 19 px, and micro source/pointer lines
15 px. Adjacent pieces have 4 px gaps. The composer sums headline, body,
reserved pointer and 8 px clearance in pixels, rounds up once to page rows,
then adds the single source row. The source is clipped to one measured
uppercase Inter 10 px line; the renderer adds no letter spacing to that line.
The whole entry is atomic, including its source. Older entries without the
marker retain their original spacing. `BRIEF_ROWS_MAX = 8` remains the upper
bound, not a fixed cell size.

A story's truncation is visible, never silent: the foot line is charged as a
row on the last part, so a cut story cannot hide its own cut.

*Violation codes: `brief_rows`, `brief_parts`, `pointer_lines`.*

## 6. Measure and type

1. **Minimum measure.** A reading unit sets at least `MIN_MEASURE_CHARS = 20`
   characters per line, measured from the committed font metrics. A span whose
   two-column measure would fall below it is set in one wide column instead
   (`TEXT_COLUMNS_MIN_SPAN = 7`): a six-column story gives 19 characters a line,
   a twelve-column story gives 35.
2. **The type ladder.** Reading type comes from five sizes and no others:
   38 px lead headline, 22 px story headline, 17 px body (also the deck and
   pull-quote), 13 px label (also the rail brief, which prints a step under
   the body it teases), 10 px micro. Nothing prints below 10 px. The
   pull-quote is pinned to the body step by `BODY_PX`, not the brief key, so
   a move of the brief role does not move the quote.
   The nameplate is furniture, not a reading unit: it may be larger, and it
   prints on page 1 only.
3. **At most four reading sizes on a page.** A page with five has no hierarchy.
4. The composer measures every unit at the size its role prints; the renderer
   reads the same role map from the edition (`geometry.contract.type_px`). A
   headline's rows are the rows it costs.

*Violation codes: `measure`, `type_sizes`, `type_ladder`.*

### Pictures

A post's pictures are not all the same thing, and printing them all at the
story's measure is wrong: a Substack divider (`..._1503x65.png`) becomes a
smeared band, and a 120 px icon becomes a blurry wall. The source's own
dimensions decide the treatment, and the composer freezes its answer on the
placement (`display.runs`) so the renderer draws exactly the box it charged.

| Class | Test | Prints |
|---|---|---|
| **rule** | aspect ≥ `RULE_MIN_ASPECT` (6:1), or a name that says so (`linebreak`, `divider`) | a thin centred line, `RULE_WIDTH_FRACTION` (¼) of the column wide, at most one row |
| **small** | a source no wider than `SMALL_MAX_PX` (300 px) | at its own size, never upscaled, at most `SMALL_MAX_ROWS` (12) rows |
| **picture** | everything else | across the story's whole measure, at most `FIGURE_MAX_ROWS` (14) rows tall |

A **picture** breaks the text. The paragraph above it ends on a row boundary, the
picture takes whole rows of its own, and the paragraph below starts fresh. That
is why a part prints as *runs*: a text run in the story's columns, a spanning
figure, another text run. The composer charges each run separately
(`ceil(lines / columns)` for text, the box for a figure), which is exact: a
spanning figure inside one multi-column flow would balance the columns itself
and leave a tail the composer could never charge.

An **inline** picture prints inside a column of a text run, which is what "small
picture inside a column" means. A part can hold one with no text at all — a banner
that opens a story, a divider alone on its rows — and there is then no column to
draw it inside, so it prints as a figure of the same measured rows. A run list
that names a picture the renderer cannot draw is a contract violation, and the
reader that dropped it drew nothing while the composer charged the rows.

A figure's box is drawn in **page pixels** (`rows × rowPx`), the same unit the
grid uses. The reader's `--reader-leading` is a line-height *multiplier*, not a
length: a `calc()` against it is invalid CSS, the declaration is dropped, and
the picture falls back to its intrinsic ratio — which is how a 14-row figure
once drew 588 px and pushed a page four rows past its foot.

The picture draws **inside** the box at its own ratio, shrunk to fit
(`object-contain`): a wide screenshot is narrowed, never cut at the sides, and
a picture shorter than the box leaves the spare rows as paper. The plate alone
crops (`object-cover`), to its frozen aspect below.

The item's own cover is the **plate** above the text, at the frozen
`plate_aspect` (3:2), cropped with `object-cover` and never letterboxed. A cover
that is really a banner or a divider prints **no plate** (`display.plate` is
false) and stays in the text at its own size: a 1100×100 mock is not a
photograph.

A pre-contract edition keeps the old rendering (a 21:9 lead plate and
one-third-column floated cuts) because its rows were charged that way.

## 7. Furniture and the foot

Furniture includes the nameplate, section band, running head and foot rule.
For the head-row check, printed quiet-section notices and media-grid headers
count as content, not empty space (ADR-0051).

1. **The nameplate** is the paper's, not a section's: page 1 only, at most
   `NAMEPLATE_ROWS_MAX = 6` rows.
   **The index line** follows it in `INSIDE_ROWS = 1` row when the paper has two
   or more sections (ADR-0048). It is furniture, not a setting: the composer
   charges the row before the page is solved, and the renderer draws the line in
   the rows already reserved. A one-section paper charges nothing.
2. **Every other furniture block** on a page comes out of
   `FURNITURE_ROWS_MAX = 3` rows: a section band is 2 rows (a letter and the
   department name in label type, plus a rule — **no 64 px display letter**), a
   a brief block's opening label ("In Brief") is 2. A media-grid header is
   printed content for the head-row check. The paper's first
   page has no band: the nameplate already names the paper and the lead's kicker
   names the department, so a band there would spend two rows of the front page
   on a fact the reader has twice. A brief group names itself above its first
   entry, including when it follows a lead in a later band; it repeats the
   label if it spills onto another sheet. A section band or shared label
   replaces that heading only when the brief itself opens the section.
   The label is stored on the placement's `display.label`, in the two
   charged rows above the first entry, in the block's own columns.
   The first printed content must begin within the furniture budget. A section
   band and a brief label are not charged on the same band. Non-empty sections
   currently start on fresh sheets (ADR-0051).
3. **The running head and the foot rule cost no grid row**: they print in the
   top and bottom margins.
4. **The foot.** A page that is not the paper's last ends within
   `STRIP_ROWS = 4` rows of the bottom edge. Placement is whole-paragraph, so a
   page can end short when the next paragraph does not fit; the composer
   reports that as the advisory `page_fill` and does not break a paragraph
   mid-sentence.
5. **Entry points.** A page that opens a story opens at least one, and a page
   may hold at most `ENTRY_MAX_PER_PAGE = 24` units — denser than that is a
   contents list, not a page. A page that opens nothing is the jump of a story
   that has already started, which is how a long story finishes (§3).

*Violation codes: `head_rows`, `page_fill` (advisory), `entry_points`.*

## 8. The constants

<!-- contract:constants — parsed by backend/tests/test_page_contract.py -->

| Constant | Value |
|---|---|
| GRID_COLUMNS | 12 |
| PAGE_ROWS_MIN | 24 |
| GRID_GUTTER_PX | 12 |
| JUMP_ROWS | 1 |
| FOOT_ROWS | 2 |
| EDITION_PAGES_MAX | 24 |
| STRIP_ROWS | 4 |
| BRIEF_HEADLINE_LINES | 2 |
| BRIEF_BODY_LINES | 4 |
| BRIEF_SOURCE_ROWS | 1 |
| BRIEF_ROWS_MAX | 8 |
| POINTER_MAX_LINES | 2 |
| MIN_MEASURE_CHARS | 20 |
| MIN_TYPE_PX | 10 |
| TYPE_SIZES_PER_PAGE_MAX | 4 |
| TEXT_COLUMNS_MIN_SPAN | 7 |
| RULE_MIN_ASPECT | 6.0 |
| RULE_WIDTH_FRACTION | 0.25 |
| SMALL_MAX_PX | 300 |
| SMALL_MAX_ROWS | 12 |
| FIGURE_MAX_ROWS | 14 |
| NAMEPLATE_ROWS_MAX | 6 |
| FURNITURE_ROWS_MAX | 3 |
| MASTHEAD_ROWS | 6 |
| SECTION_BAND_ROWS | 2 |
| SHARED_LABEL_ROWS | 2 |
| PANEL_HEADER_ROWS | 2 |
| PANEL_FOOTER_ROWS | 1 |
| ENTRY_MAX_PER_PAGE | 24 |

The type ladder is `TYPE_LADDER = 38, 22, 17, 13, 10` px, and the role sizes are
`lead 38, story 22, brief 13, rail 13, panel 17, line 13, row 13, agenda 13,
tile 10`. Each look names its own key, so no look borrows another's size.

## 9. What enforces it

One source of truth, three readers:

| Reader | What it does |
|---|---|
| `page_contract.check(snapshot)` | the only implementation of the bounds above; returns `Violation`s, never raises |
| `layout.place()` | builds the snapshot from its own plan and **raises `PageContractError`** on any error-severity violation: a composed page satisfies the contract by construction |
| `scripts/check_page_contract.py` | reads real editions from the database, derives each placement's reading unit from the frozen layout, and reports violations and the contract's numbers; `--recompose` re-lays the edition's own items with the current composer |
| `frontend/src/lib/layout/page.ts` | reads the head, band, label, panel and type rows from `editions.geometry.contract`, which the composer froze; it keeps no copy of them |

The tests call the same `check()`. The replay fixture
`harness/corpus/page-contract-edition-no1.json` is edition No. 1 exactly as it
printed before this contract existed; `backend/tests/test_page_contract.py`
asserts that it violates the grid, the page budget, the brief bound and the
furniture budget, and that the same edition recomposed from its own items
conforms.

Severity: `error` means the page is wrong and the composer refuses it.
`warn` means the page prints but a reader would notice: `page_fill` and the
density checks. The conformance check exits 0 only when there are no errors.

## 10. Proof on edition No. 1

Edition No. 1 (`64af644c`, 2026-10-20, composer 4, 13 pages, 3 items) is the
evidence. It printed one story in an eight-column band and its tail in a
twelve-column span that still started at column 8 (rows spilling off the grid,
clipped by the page), a four-row section band on page 1, and two articles set as
"briefs" that ran 20, 30, 36 and 38 rows across thirteen pages.

| Number | Before | After |
|---|---|---|
| Pages | 13 | 16 |
| Paper length | one section declares 1 page and prints 13 | content-driven: the lead finishes on A6, and the two front-page teasers print in full on B1–B2 and B3–B10 |
| Off-grid placements | 7 (A7–A13, col 8 + span 12) | 0 |
| Continuation width | started at column 8 with a 12-column span, so 4 of 12 columns printed (A7–A13) | 12 columns, from column 0 |
| Brief rows | 20, 30, 36, 38 | 10, 10 |
| Brief parts | up to 7 | 1, 1, each naming the page its story prints on |
| Stories printed in full | 1 of 3 | 3 of 3 |
| Furniture on page 1 | 10 rows (6 nameplate + 4 band) | 6 rows (nameplate; no band) |
| Pictures | a 21:9 lead strip and 66 px floated cuts | a 3:2 plate; dividers one row; photographs at 14 rows across the measure, breaking the text |
| Page fill | A1 ends at row 35, A2–A13 are one story each | A1 is full to row 39; A6 is the last page |
| Biggest reading size | 64 px (the band letter) | 38 px (the lead) |
| Entries in the first fold | 2 | 3 |
| Items on page 1 | 3 (one cramped into 4 columns) | 3 (lead + two briefs) |
| Minimum measure | 23 characters | 23 characters (page 1), 35 (page 2) |
| One story's share of the printed area | 46% (2 312 of 4 988) | 36% (2 376 of 6 516): three stories share the paper |

The last row is the honest cost: finishing every story, printing every
front-page teaser in full, and letting photographs break the text makes a
sixteen-page paper for three items. The 13 pages of the old paper were not the
lead's length; seven of them were a rail entry printed as an article, and the
contract's brief bound is what stops that. The new length is the other half of
ADR-0019: the teaser is a pointer (ADR-0020), not a substitute for the story.

What the paper prints, from the fixture the browser tests use
(`frontend/src/lib/server/fixtures/page-contract-edition-no1.json`):

- **A1** carries the nameplate and no band: a 38 px lead in eight columns with
  its 3:2 plate, and two 10-row briefs in the four-column rail, each closing
  with its source line and "Full story on page B1" and "… B3".
- **A2** is the lead's jump at full width from column 0, closed by "Continued on
  page A3".
- **B1** is the first teaser's full story on its own page, closed by "Continued
  on page B2".
- A **divider** prints as a one-row line; a **photograph** spans the measure at
  up to 14 rows and breaks the text around it.
- The paper prints no foot line: a healthy edition finishes what it starts.

Every page was checked in Chromium against the composer's rows (0 px of cell
overflow); the check is a script, not a picture kept in the repository, so it
cannot go stale as the paper changes.

## 11. Out of scope

No new sources, embeds, app restyling, re-pagination of existing editions, new
sections, or furniture beyond what this document allows. Splitting a paragraph
across a page break is not built: placement is whole-paragraph, which is why
`page_fill` is advisory. When it is built, it must extend §7.4 and add a
violation code; it must not quietly change the strip tolerance.
