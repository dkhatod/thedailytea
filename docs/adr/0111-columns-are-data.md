# ADR-0111: A grid is a row on the region, and the pour reads it

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; DECISIONS-LOG D44). Built in B2 after page-shapes B1b/B1c land.
- **Date:** 2026-12-01
- **Deciders:** owner, art director, page-shapes (flow owner), News N2 study
- **Related:** `docs/art-direction.md` §1 (the house hand), §6 (the page is a structure),
  §8 (frames composed natively); `docs/curated-edition-design.md` §13 ("No page feels reused",
  "Choices are data; procedures are code", "The engine sets no limit on the art");
  `docs/mockups/curated-edition/mixed.html` (the house frame, the owner's model);
  `docs/extension-seams.md` §3 ("Page-mode geometry … is a core layout fact. Changing them is an
  ADR" — this is that ADR); ADR-0017 (columnar page and media panels), ADR-0044 (a block's height
  is a share of the page), ADR-0072 amendment 04 (the grid is the boxes), ADR-0107 (one token
  sheet is the house style).
- **Evidence:** `harness-local/agent-workflow/evidence/news-study/B2-PLAN.md` §1 (the census of
  41 call sites and the migration order), `evidence/news-study/REVIEW-N2.html` §3 (the four
  measured widths the News shapes need, drawn), `evidence/news-study/study/` (the 11 frames that
  had to write their own pour).

## Context

The composed paper has exactly **one** grid per frame, and fifteen modules read it as a constant.

`contracts/style.py:146` states `Frame.columns_px: list[Px]` and a validator that makes the
columns and their single `gutter_px` fill `content_px` exactly (line 180). That was the port of
`flow.js`'s hard-coded two columns of 306 px, and it was right: it made the A4 pair data. On A4
the values are `columns_px=[306, 306]`, `gutter_px=34`, `content_px=646`
(`styles/magazine/tokens.json` → `grid.a4`).

The census (`B2-PLAN.md` §1, 41 call sites in `backend/app/curated/**`) shows what the constant
became:

| what the code assumes | where |
|---|---|
| the page's column count is the frame's | `flow/pages/pages.py:106,112,129`; `flow/pour/pour.py:92`; `critic/grid.py:199` |
| the first column's width is *the* column width | `flow/furniture/more.py:216,464,526`; `flow/furniture/colophon.py:101,252`; `flow/main_article.py:123`; `flow/lead.py:58`; `flow/book.py:337` |
| a page that needs one column **forges a frame** | `flow/furniture/more.py:92` — `frame.model_copy(update={"columns_px": [frame.content_px], "gutter_px": 0})` |
| a page that needs another width for a whole section states `Section.width_px` (one width, one column) | `flow/pour/pour_section.py::_columns_of`, swapped in per section |
| a band may span at most the frame's columns | `contracts/rules.py:114`; `flow/openers.py:55-57` |

Three failures follow, and all three are measured in the News study:

1. **A page cannot hold two grids.** `mixed.html` — the owner's approved model of space use —
   is a stack of bands, each with its own grid: `.band` is `1fr 1fr` with a 34 px gap (which *is*
   the house pair, 306 + 34 + 306), `.band--2` is `1.35fr 1fr`, `.briefs` is `1fr 1fr` with a
   16 px gap and a cell that spans both. The engine can express only the first.
2. **The news shapes need four grids on one A4 page.** The study's frames use, at a 646 px
   content width: the house pair `[306, 306]/34`; the broadsheet front `[412, 202]/32`; the
   contact sheet `[315, 315]/16`; the long read `[202, 202, 202]/20`. Every one of them fills 646
   exactly. The engine prints one of them.
3. **The pour does not know a column's intrusion.** The study had to write its own `POUR`
   (`study/js/pages.js`) because `flow/columns.py` + `type_column.py` pour every column to one
   height: 1 December page 7 stops column 1 240 px short (EXIT-STUDY §2). A stated grid does not
   fix this alone — each column's top is a fact — but a stated grid is the record that makes the
   fact expressible.

The owner's instruction that decides it (`curated-edition-design.md` §13): *"The engine sets no
limit on the art … A study the engine cannot reproduce is a defect in the engine."* The study
needed four grids; the engine has one; therefore the engine has a defect, and it is exactly the
one `extension-seams.md` §3 reserved an ADR for.

## Decision

**We will make the grid a row on the region it governs, and give the pour the grid of the region
it is filling.**

1. **`Grid` is a contract of its own.** `Grid(columns_px: list[Px], gutters_px: list[Px])` with
   one validator: `sum(columns_px) + sum(gutters_px) == width_px` of the region the grid governs
   (the frame's `content_px` for the page, the band's width for a band). `gutters_px` has length
   `len(columns_px) - 1`, so unequal gutters are data (a contact sheet's 16 px rhythm inside a
   page whose house gutter is 34). `Frame` keeps a `grid` field; `Frame.columns_px` and
   `Frame.gutter_px` remain as read-only aliases for one release so that the 15 call sites move
   one commit at a time (`B2-PLAN.md` §1's migration order).
2. **A page states its bands, and each band states its grid.** `Page` gains
   `bands: list[Band]`, and `Band(columns_px, gutters_px, top_px, height_px | None)` — a
   horizontal region of the content box. A band without a grid inherits the frame's. A piece
   states the band it stands in and the span it takes (`Piece.band`, `Piece.span_columns`, the
   field a `Section` already has at `contracts/rules.py:114`).
3. **The pour takes a grid.** `_Pour.column_widths` becomes `_Pour.grid: Grid`, set by the caller
   per region (`pour.band(band)`), and `_Pour.column_x(index)` reads the grid it holds
   (`flow/pages/pages.py:129` already does the arithmetic — it moves onto `Grid`). `Section.width_px`
   and `more.py`'s forged frame both become a band with one column: **they are deleted, not
   kept**.
4. **The grid is style data, and it is validated by one rule.** A style row states the frame's
   grid and any named band grids (`grid.a4`, `grid.a4.bands.<name>`); a builder states no widths
   in Python. The token sheet (`docs/adr/0107`) is the only place a width lives.
5. **A band's edges are on the page's edge.** The house hand (art-direction §1) is the *outer*
   edge: every band starts at the content box's left edge and ends at its right edge. This is the
   one rule the judge enforces for grids (`grid.band_edges`, below); it is what makes a page of
   four different grids still read as one paper, and it is why the mixed grids of `mixed.html` do
   not break the ghost test — the ghost test reads type and furniture, and the furniture is set
   on the frame's margins whatever the band's inside does.

### The reason codes this adds (structured, never prose)

The ADR adds no prose reasons. Three codes join the closed set in `docs/composition.md`:

| code | params | when |
|---|---|---|
| `grid.stated` | `{band, columns, gutters, width_px}` | a page prints a band whose grid is not the frame's (so the reader can see the grid was chosen) |
| `grid.band_edges` | `{band, left_px, right_px, want_left_px, want_right_px}` | **a refusal.** A band's left or right edge is not the content box's edge |
| `grid.span_over` | `{band, span, columns}` | **a refusal.** A piece spans more columns than its band states |

### The judge rule, and the falsifier a builder writes first

The falsifier comes first and it is one fixture with four bands:

```
a page with four bands: [306,306]/34, [412,202]/32, [315,315]/16, [202,202,202]/20
→ the plan states 4 bands, 4 grids, and pours 646 px of text into each
→ `grid.stated` prints 4 times, `grid.band_edges` 0, `grid.span_over` 0
then: a band whose columns fill 640 px of a 646 px content box
→ refused by the `Grid` validator before the pour runs (a typed error, not a finding)
then: a piece spanning 3 columns of a 2-column band
→ `grid.span_over` refuses
```

`critic/art/grid.py` (new, ~80 lines) reads the plan's bands and checks the two edge refusals;
the `Grid` validator does the arithmetic. `critic/grid.py:199,232` (which reads
`len(frame.columns_px)` to check alignment) reads the band's grid instead, and stops being a
second opinion about the same number.

## Consequences

### Positive

- The seven News shapes of the study become expressible as data: the front's 412:202 rail, the
  contact sheet's 16 px rhythm, the long read's three 202 columns, `mixed.html`'s bands.
- Two special cases are **deleted**: `more.py`'s forged frame copy and `Section.width_px` +
  `_columns_of`. The mechanism shrinks while the vocabulary grows.
- A second look (a dark, grid-led broadsheet) can ship as style files: its grid is a row.
- The pour gains the place to learn each column's intrusion (its grid is a record, so a column's
  top is a record too) — the 240 px shortfall of 1 December page 7 becomes expressible.

### Negative

- 41 call sites move, over five commits, with `frame.columns_px[0]` alive as an alias meanwhile.
  During the migration one file states a grid in two places; the alias is what keeps the diffs
  small, and its removal is the last commit.
- `Band` is a new noun on the plan, so the reader, the dev review and the export learn it. The
  plan's schema version moves (the reader tolerates it the way it tolerates a new primitive type).
- A designer can now draw a page of four grids and a page of one grid that look like two papers.
  The guard is a judgement (the morning review) plus `grid.band_edges`; the measured guard is
  the cover test, which already fires on two pages with the same shape fingerprint.

### Neutral

- The A4 grid does not change: `[306, 306]/34`. The phone's does not change: `[346]/[]`.
- The 12-column grid named in `extension-seams.md` §3 is **not** adopted. A 12-column base grid
  derived from 646 px needs gutters that land on no house value (see `B2-PLAN.md` §1.4 for the
  arithmetic: 646 = 6·96 + 5·14, and neither 96 nor 14 is a house number or keeps the 306 column
  edge). The paper's grid is 2 columns of 306 with a 34 gutter; a band states its own count, and
  the count is a row.

## Alternatives considered

- **One grid per page, chosen from a menu of named grids** (`two`, `three`, `rail`). Rejected: it
  cannot express `mixed.html`'s `.briefs`, which is a grid inside a grid with a spanning cell —
  and mixed.html is the owner's approved model of space use.
- **A 12-column base grid with every piece spanning N of 12.** Rejected after the arithmetic: the
  house's 306 px column and 34 px gutter do not compose into a uniform finer grid that fills 646
  exactly (`B2-PLAN.md` §1.4). Adopting it would move the house columns, and art-direction §1
  forbids that in the same breath that it asks for variety.
- **Make the grid a property of the section** (widen today's `Section.width_px` to a list).
  Rejected: a page can hold two sections (`curated-edition-design.md`: "two mains share a page"),
  and a section is a stream of pages while a band is a shape on one page.
- **CSS grid in the reader.** Rejected: the composer measures text itself and states every box
  (ADR-0008, `curated-edition-design.md` §13 "no headless browser in the shipped product"); the
  reader draws a plan, so the plan must carry the grid.
- **Keep the constant and let shapes forge frames.** Rejected: `more.py:92` is that, it already
  exists, and it hides a design decision in a model copy where neither the judge nor the style
  file can see it.

## References

- `harness-local/agent-workflow/evidence/news-study/B2-PLAN.md` §1 (census, migration order,
  the arithmetic of §1.4)
- `harness-local/agent-workflow/evidence/news-study/study/index.html` (11 frames, 4 grids)
- `docs/mockups/curated-edition/mixed.html` (`.body`, `.band`, `.band--2`, `.briefs`, `.brief--span`)
- Karl Gerstner, *Designing Programmes* (1964) — the grid as a programme of fields, not a fixed
  count of columns; Josef Müller-Brockmann, *Grid Systems in Graphic Design* (1981) — the grid
  field and the span; Mark Porter's 2005 *Guardian* redesign — one page, several module widths on
  one measure. Every one of them states the grid once and spans it, which is what this ADR makes
  the paper able to say.
- `docs/extension-seams.md` §3 (page-mode geometry is an ADR)
