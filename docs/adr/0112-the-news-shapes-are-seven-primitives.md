# ADR-0112: The News shapes are seven primitives, and every one is a fact plus a style row

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; DECISIONS-LOG D44). Built in B2 after page-shapes B1b/B1c land.
- **Date:** 2026-12-01
- **Deciders:** owner, art director, page-shapes (flow owner), picture-sourcing (facts owner),
  News N2 study
- **Related:** `docs/art-direction.md` §5 (every picture earns its size), §6 (the page is a
  structure), §7 (borrowed forms), §8 (the midday answers: "a circled frame marks the frame most
  tied to the story"); `docs/curated-edition-design.md` §13 (the NO whole-page quote, the NO
  whole-page number, "Pull quotes … smaller than the headline", "Story threads (future, kept on
  purpose)", "The engine sets no limit on the art"); ADR-0094 + amendments 02–04 (a picture states
  what its pixels are, what it is, why not, and where its subject is); ADR-0088 amendment 08
  (exhibit refusal) and amendment 27 (one front one lead); ADR-0111 (a grid is a row on the
  region); `docs/picture-facts.md` (C1).
- **Evidence:** `harness-local/agent-workflow/evidence/news-study/study/` (the 11 frames, the
  RULING-NEWS verdicts, the gap list), `evidence/news-study/REVIEW-N2.html` §2–§4 (the re-measured
  material, the primitives drawn), `evidence/news-study/B2-PLAN.md` §2 (the sets that build them).

## Context

The News study built ten page shapes on real material and the art director ruled seven PRINT, one
NOT PRINT for a facts gap, one PRINT as a weak-picture case, and named four material failures. The
study also stated the twelve things the engine could not say (`EXIT-STUDY.md` §3b). Read together
with the code, the twelve are not twelve problems: they are **one** problem — the paper has no
vocabulary for *a picture and the words that belong to it* — repeated in eight places, plus two
page-shape nouns the plan cannot carry and two geometries (ADR-0111).

Measured, not asserted:

- `facts/body_pictures.py` **already** produces `BodyPicture(picture, caption, credit,
  credit_label, position, dedupe_key)` from a harvested body, and `essay_pictures` has **no
  consumer**: `grep -rn essay_pictures backend/app` returns its definition and its tests, nothing
  else. The facts exist; no block binds them (`B2-PLAN.md` §1's census table).
- On the current real days, 4 of 4 (`live-2026-11-28-harvest`, 29, 30 November, 1 December), the
  count of in-body pictures whose caption states a `photo`/`photograph` label is **0, 0, 0, 5**.
  The study's earning rule (`≥3 column-figure + ≥1 half-page + ≥1 stated photograph`) therefore
  fires on **0 days in 4**. The rule is not wrong about the art; it is reading the one fact the
  corpus does not carry.
- The caption is not missing everywhere: the harvest day states **52 captions on 450 in-body
  pictures** (11.6 %) and 1 December states **29 on 899** (3.2 %), with real credits ("Jeremy
  Hsu/Ars Technica"). A shape that prints a cutline is buildable today on some days and not on
  others. The engine must say which.
- `payload.image.caption` (the lead picture's own cutline) is **absent on every item of the three
  current real days** and present on 9 items of the harvest day. The lead picture's cutline is an
  ingest fact, not a shape fact (GAP 10 is at the harvest, not at the page).

The consequence for the build: a page must never invent words and must never silently print a
plate with no words either. It states the absence as a reason, and the shape steps down only when
the *picture* fails, not when the *words* fail.

## Decision

**We will build the News family from seven primitives. Each is a contract, a style row, a closed
set of reason codes, one judge rule and one falsifier. No shape names a section; no primitive names
a story.**

The seven, in the order they are built (full contracts, style rows, codes, judge rules and
falsifiers in `B2-PLAN.md` §2):

| # | primitive | the fact it reads (exists?) | the style row it takes | the reason it emits |
|---|---|---|---|---|
| P1 | **plate + cutline** — a picture that knows its own caption and credit | `BodyPicture.caption/.credit/.credit_label` ✅ (`essay_pictures`, no consumer) | caption ladder (10.5/14 · 9.5/13 · 8.5/11.5; credit 8.5/12 caps), `cutline.max_lines`, `cutline.absent` policy | `plate.cutline {picture, words, credit_label}`; `plate.unworded {picture, why: "no_caption"}` — printed, never filled |
| P2 | **justified sheet** — a row of equal-height frames at their own ratios, one circled | C1 pixels, `photo_key` (dedupe), the dimensions | `sheet.row_height_px`, `sheet.gutter_px`, `sheet.rows`, `sheet.circle_code` | `sheet.circled {code, picture, w_px}`, `sheet.row {n, height_px, cells}`, `sheet.refused {picture, why}` (no stated pixels) |
| P3 | **column pull** — one sentence lifted into the flow, smaller than the head | the story's own quoted sentence (`quote` block; today `quote-block` prints a *body* quote) | `pull.size_ratio` (**0.50** of the display size, the study's 26/52), `pull.max_per_page` (1), `pull.min_words`/`max_words` | `pull.placed {words, size_px, ratio}`, `pull.refused {why: "short_page" \| "no_quote"}` |
| P4 | **figure callout** — one number with a label, in a column, on a rule | the editorial ledger's numeral (`numeral` is a numeral *as image*; this is not that) | `callout.size_px` (30/30), `callout.label_px` (9.5/13), `callout.max_per_page` (**≤3**, owner), `callout.max_per_spread` (**1**) so it never collides with the signature numeral | `callout.placed {key, value}`; today's collision is `numeral.unstated` — the study proved it |
| P5 | **thread route** — one story across days, dated by the sources' own times | `published_at`; **no grouping key exists** (measured: `B2-PLAN.md` §2.5) | `route.date_column_px` (96), `route.node_px` (9), `route.pitch_px` (106), `route.max_days` | `thread.grouped {members, span_days, key}`, `thread.candidate {shared, why}` |
| P6 | **strip rung** — a picture too wide for any rung prints as a band at its own size | C1 pixels; `picture_floors.rungs` are (long, short) pairs, so a 594 × 136 strip earns **no rung** and "no page may fill a box with it" | `picture_floors.rungs` gains a **strip** row `{long_px, short_px, aspect_min}`; `picture_tolerances.detail.treatments` gains `duotone` (it is an **empty list** today, so no tint can be declared) | `strip.placed {picture, w_px, h_px, treatment}` |
| P7 | **front** — one dominant, one rail, one page | the day's lead, the rail's briefs (`desk_plan` briefs) | `front.plate_ratio` (**412:202**, the study's row), `front.rail_briefs` (6), `front.standfirst_lines` | `front.placed {plate, rail_briefs}`, `front.no_rail {why}` |

Two page-shape nouns ride on them and are **not** primitives: `Page.shape_id` (a name the plan can
carry: `front`, `essay`, `sheet`, `floor`, `mosaic`, `thread`, `longread`) and the mosaic's cell
count. `Page.role` stays what it is; `shape_id` is the string the morning review and the judge's
`dominant` rule can both read (EXIT-STUDY §7.2's complaint).

### The rule the whole family obeys, in one sentence

**A shape is earned by the day's own facts; a picture is printed at a size its pixels hold; the
words beside a picture belong to that picture; and where a fact is absent the page prints the
absence as a structured reason and prints fewer words, never invented ones.**

### The essay's rule, corrected on the measurement

The study's earning rule is kept, with its third clause replaced by measured facts:

```
essay earned when   pictures at column_figure or above  >= 3
              AND   pictures at half_page or above      >= 1
              AND   at least one of those pictures has a stated caption, whose
                    credit states its medium (label photo/photograph/©)
                    OR the story carries >= 3 captioned in-body pictures
essay printed with a plate that has no cutline when   no picture states one
              → the page prints `plate.unworded` and the shape still prints
```

Measured effect on the four current days (`REVIEW-N2.html` §2.3): the study's strict rule admits
**0 of 4 days**; the corrected rule admits **1 of 4 days** (1 December, the Ars home-office feature:
35 in-body pictures, 5 at half-page or above, 29 captions, 22 credits) and the *pixel* clause alone
admits 25–36 stories a day — so the corrected rule is `pixels AND words`, which is what makes it
one story and not a list.

## Consequences

### Positive

- The four RULING-NEWS material failures close in one place each: chrome at `facts/chrome_cut.py`,
  a doubled caption at `facts/body_pictures.bound_captions`, the raw source id at
  `facts/source_names.py`, the lead's words at `facts/pictures.lead_words`. Three of the four
  already **landed** on 1 December (commit 39b9699d, "FX1"); this ADR adds the fifth consumer and
  the missing readers (a bare `Name/Outlet` caption tail, and "Read the full story at" — 8 to 11
  paragraphs a day still print it; `B2-PLAN.md` §1.6).
- Every primitive is a fact the paper already measures, so B2 adds no ingest, no model and no
  network read.
- The shape family becomes style rows: a second look can print a contacted sheet with a 12 px
  gutter and an 8 px ring without a Python edit.

### Negative

- `essay_pictures` gains its first consumer, and its output shape becomes a contract other shapes
  read. A change to `BodyPicture` is now a contract change (the pydantic model is in
  `contracts/blocks.py:276`; it is already exported, so this is a widening, not a break).
- Two new reason families (`plate.*`, `sheet.*`, `pull.*`, `callout.*`, `route.*`, `strip.*`,
  `front.*`) enter the closed set. A reason nobody reads is noise; the judge reads each one
  (below) or it is not added — that is the acceptance test for every row in the table.
- The mosaic's 2 × 7 grid and the long read's 3 × 202 columns are two more grids to state
  (ADR-0111) — the primitives depend on that ADR landing first, which is why B2 orders it first.

### Neutral

- The seven are not a page-shape catalogue. `mixed.html`'s preview rows, the contents and More stay
  what they are; the family is what News prints *between* them.
- One number changes a day at most: at most one essay, one strip, one thread, three callouts, one
  pull per page. The paper stays a paper.

## Alternatives considered

- **Build the shapes as section code** (a `photo_essay.py` beside `watch_continuation.py`).
  Rejected: `EXTENSIBILITY-GAPS.md` G2–G5, G15 and G16 are five recorded places where section code
  is being deleted for exactly this reason, and `EXTENSIBILITY-GAPS.md` G17 shows a second form
  cannot compose today.
- **Keep the strict essay rule and wait for the harvest to fill the corpus.** Rejected: the rule is
  the *page's* gate and the corpus is the *ingest's* state; a page that cannot print on 3 of 4 days
  is a page that will never be seen, and the measurement shows the caption is a *words* fact the
  page can print or state as absent. Waiting also blocks B2 on a re-ingest the owner has not
  scheduled.
- **Make the contact sheet equal frames of 315 × 210 (the study's own drawing).** Rejected after
  looking at it: the sheet's subject is a staffer in a portrait frame (640 × 850), and equal
  landscape cells cut him. A contact sheet whose film is not equal cannot have equal cells; the
  justified row keeps one rhythm (the row height) and never crops a subject, which is what
  art-direction §5 demands of a journalism picture and §6 demands of a rhythm.
- **A whole-page quote or a whole-page number** (the study's EXPLORATION frame). Rejected by the
  owner on 30 November, verbatim: *"I don't want a whole page wasted for a quote."* P3 and P4 are
  in-text for that reason.
- **Group the thread by title similarity.** Rejected on the measurement: at ≥0.85 similarity across
  29 → 30 November → 1 December there are **1 587 same-address repeats** (the same item re-listed
  by a window that overlaps, already one item) and **72 different-address pairs**, of which the
  dominant class is a numbered recurring column ("Open Thread 455 … 461"). Precision for *a story
  continuing* is unacceptable. The thread is therefore an **editor's grouping** (`Thread(members,
  key, reasons)`), with a proposing rule that can only propose — exactly what
  `curated-edition-design.md` §13 already reserved ("grouping stays a fact the editor states").

## References

- `harness-local/agent-workflow/evidence/news-study/study/RULING-NEWS.md` (the verdicts and the
  adopted parameters)
- `harness-local/agent-workflow/evidence/news-study/study/EXIT-STUDY.md` §3 (the twelve gaps),
  §4 (the measured table), §5 (not proved)
- `harness-local/agent-workflow/evidence/news-study/B2-PLAN.md` §2 (each primitive's contract,
  style rows, codes, judge rule, falsifier, and the set that owns it)
- `harness-local/agent-workflow/evidence/news-study/REVIEW-N2.html` (the primitives drawn, the
  material re-measured, the honest PRINT/NOT per page)
- `docs/picture-facts.md` (C1), `docs/adr/0094-*` (a picture states what its pixels are)
- Photography: the contact sheet as a form (Magnum's *Contact Sheets*, 2011) — one rhythm, one
  circled frame; Life's photo essay (dominant plate + supporting frames + a caption a photo editor
  wrote); the newspaper broadsheet front (one dominant, a rail of one-line briefs, a hairline rule
  per row)

## Decisions on the open questions (manager, 1 December 2026, D44)
1. The circled frame is an editorial pick (`story_axis_end`), stated as a typed fact in the plan. When the editor states no pick,
   the sheet rings no frame; it never falls back to `largest_printed`.
2. A contact sheet over mixed aspects uses equal cells, and each picture is fitted whole. The stock strip in a cell reads as the
   film rebate of a real contact sheet. No cell crops a journalism subject.
3. A caption must describe what its frame shows. When the caption names a subject that the frame does not show
   (`plate.subject_absent`), the plate does not take the caption's lead position.
4. A soft feature may hold the photo essay. The reason states the kind: `essay.placed {kind: "feature"}`.
5. The band grids need not share one base grid. The frame's grid is the house hand; a band's grid is the shape's own voice,
   and its edges are checked against the frame.
6. A callout prints only a fact that the reader would quote: a number from the story's own words, never a count of our own
   assets ("35 pictures in this story" is not a callout).
