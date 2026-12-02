# The curated edition: implementation plan

**Status:** accepted direction; §0 is current (1 December 2026). §1–§10 are the November plan (TASK-DK0363,
TASK-DK0366) and are kept as its record; where they disagree with §0, an accepted ADR or `art-direction.md`, those win. Not an ADR. The design is `docs/curated-edition-design.md`. The pages are specified in
`docs/curated-edition-page-kit.md`. The target is `docs/mockups/curated-edition/magazine.html`.

**How to read the marks.** *(decided)* is the owner's decision. *(proposed)* is this plan's
recommendation and is open to change. *(to verify)* depends on a fact about the code that
has not been confirmed yet.

## 0. The Edition 1 milestone (owner, 1 December 2026)

Edition 1 is the first edition the paper prints with every section present and correct. Some
sections are plain. It is done when all of these hold:

| Gate | What must be true | Where it is decided |
|---|---|---|
| Sections | Cover, contents, News, Anime, YouTube, the Local agenda, Long reads, More and the colophon print on every real night with no refusal. An item prints once. A News article prints on two pages at most. A desk page prints only its own items, and no desk ends in a half-empty list. | this section, ADR-0117, design §13 |
| News | A calm read: pictures where the author placed them, the opener bleed, a modest pull quote in the flow, the article's accent drawn in ink, a drop cap in its own lines (no letter prints over another), an end mark, no other story on a reading page; neighbouring pages differ in shape. | `art-direction.md` §9, ADR-0113 |
| Anime | The diptych prints at PRINT on paper and on the phone; a poster takes the full width when no native title exists, and prints at its largest sharp rendition. | ADR-0114 (later forms), ADR-0116 am.01 |
| YouTube | The desk prints on the Watching plane: a feature presentation and a wall of screens sized by running time, negotiated against each picture's crop envelope; no screen below the legibility floor; no lettering cut. | design §13, ADR-0121 |
| Colophon | The paper's making-of: its inks, its numbers and its decisions in charts a general reader understands, each under a one-sentence headline. | ADR-0119 |
| Engine | Every form, style and contract change lands with a knob test and a second-consumer test; every taste number is style data; every choice states its reason and knob. | ADR-0121, `harness-local` land gate |
| Pictures | A crop keeps a trusted subject or prints the picture whole; it never cuts burned-in words. | ADR-0116 |
| Text | No source chrome (pointers, credits in captions) reaches the page. | `picture-facts.md` |
| Cover | No hole at the foot. | ADR-0115 |
| Tests | 0 failing tests, slow tests included. | `testing-and-deployment.md` |
| Nightly | The 05:30 edition composes with the current engine; every printed picture is drawn or named, and every broken invariant is named in the morning review. | ADR-0117 |
| Finish line | Three real mornings that the owner marks PRINT with no hand-tuning. | — |

Before the Edition 1 run: a model bake-off on the paper's own pictures (it improves what pictures offer, not layouts), the colophon's charts, and the edition's invariants in one place (ADR-0117). After Edition 1, in order: an anime art source keyed by the AniList id (logos, transparent character
art, key art, episode stills), a model bake-off on the paper's own pictures, the Anime form family
(ADR-0114), the shot list and the upscaler for every desk (ADR-0116), YouTube's lead frame as
material, the News loupe, pair, strip and duotone, reading the words in a picture, then the timeline,
the photo essay, the thread, the mosaic and the collage cover. The work is tracked as harness tasks.

## 1. The problem, stated plainly

The mockup is beautiful because a person placed every block. The product must reach the
same result with no person, on material it has never seen: a day with one item, a day with
sixty, an article of five thousand words with no picture, a video still with text baked
into it.

Four things make that hard:

1. **Text must fit, and the browser is not there when we compose.** A page is composed on
   the server. If the server's idea of where a line breaks differs from the browser's, a
   page clips or leaves a hole. The earlier engine estimated, and its history is a record
   of that mismatch.
2. **"Valid" is not "beautiful".** A page with nothing clipped can still be dull, lopsided
   or repetitive. Beauty needs a measure that the engine can optimise.
3. **Flexibility pulls against quality.** A free layout language becomes a worse CSS. A
   fixed set of templates becomes the same page every day.
4. **Every fact has two authors unless we prevent it.** If the server measures a block one
   way and the reader draws it another way, they will drift apart.

The plan answers each one with a known method from typesetting, not with a new invention.

## 2. Five decisions that shape everything

### 2.1 The composer is the typesetter. The reader is the press. *(proposed)*

The server breaks every line of text itself and stores where each line breaks. The reader
draws those lines and never re-breaks them.

- A small difference in a glyph's width can then only make one line a pixel longer or
  shorter. It cannot change the number of lines, so it cannot clip a page or open a hole.
- An edition looks the same on every device and on every later day, which is what a frozen
  edition means.
- The server needs the font files and their metrics. It does not need a browser. This
  answers the owner's concern about a headless browser in a self-hosted product.

Text is set ragged-right with hyphenation off, so a simple first-fit line breaker gives the
same result as careful typesetting would need for this design. The fonts ship with the
product and are not loaded from a CDN.

### 2.2 The page plan is a display list. *(proposed)*

The composer's output is, for each page, a list of positioned primitives: a run of text
lines, a picture box, a rule, a label, a mark. Each carries its style name, its role (a
heading, a paragraph, a figure) and the item it belongs to.

- The reader becomes one small renderer of primitives. It measures nothing and it knows no
  block.
- **A new block, a new style or a new source needs no change in the reader.** That is the
  strongest form of "modular".
- The server's measure and the reader's drawing come from the same declaration, so they
  cannot drift.
- Print is the same display list with no colour. The phone is a second display list
  composed for a narrow frame.

Blocks stay visible in the plan as named groups, so the checker and "why is this here"
still work.

### 2.3 Boxes, glue and penalties. *(proposed)*

This is how TeX sets a page, and it fits our fill ladder exactly.

- **A box** has a fixed size: a line of text, a picture at one size.
- **Glue** is space or material that can stretch and shrink within limits: a picture's
  size within its aspect, how many paragraphs a preview prints, how many rundown lines a
  page takes, the space around a title. Each glue has a priority. The fill ladder is the
  order of those priorities.
- **A penalty** is a number for something ugly: space left over beyond what glue can take,
  a heading at the foot of a column, a single last line alone, a picture below its useful
  size, a notice alone on a page, two loud pages together, the same page shape twice in a
  row.

The sum of penalties is the **badness** of an edition. Badness is the measure of beauty
that the engine optimises. It is a proxy. The owner's eye stays the judge (§6).

### 2.4 Designers write sections and limits. The engine pours and fits. *(changed 15 November 2026; proved in the browser)*

The first form of this decision was "designers write page templates". It was tested and it
failed: fixed templates left most pages half empty, and so did full-width strips stacked
down the page (page kit §10, 17 and 18).

What works is a **two-column flow**. A style declares the kinds of section (a head that
spans, a stream of column items), what each column item may do at a column foot, how
notices are arranged (pairs of one shape, an odd one large), and the limits of each move
that closes a short page. The engine pours the reading order through the columns, breaks
text between any two lines, and applies the moves in a fixed order. Page kit §7 states the
rules. `docs/mockups/curated-edition/flow.js` is the reference implementation: about 670
lines that lay out seven very different editions with no hand placement.

**The procedure is code. Its numbers and its blocks are data.** The pour, the notice
arrangement, the fit moves and the end panel are engine code, shared by every style. A
style supplies the frame, the column count, the spacing scale, the limits of each move,
the sections and the blocks. `flow.js` hard-codes two columns of 306 px; the port must
read the column count and widths from the style, or the second style (step 8) cannot
ship without a code change. Step 0 tests this on paper (§5, step 0).

The engine still never invents geometry: every width, limit and order comes from the
style. Variety comes from the material, from the arrangement of notices, and from which
moves a page needed. There is no randomness. The same input gives the same edition.

The reference fills pages greedily, one page at a time, and then tries five settings of
picture and preview size for the whole edition. The engine may replace that with the
whole-edition search of §2.3 once it reproduces the reference's pages. Greedy first: it is
proved, and it is simple to port.

### 2.5 Four parts, four contracts. *(decided in design §13; detail proposed)*

| part | what it holds | who produces it |
|---|---|---|
| **Facts** | For each item: kind, title, creator, length in minutes, series and episode, picture with its size, the body as typed blocks with word counts | sources and ingest |
| **Editorial plan** | The lead, the features with their mode, the reading order, the pairings, the rundown, a reason for each choice, the edition's extent | the editor pass |
| **Style** | Tokens (type, colour, grid), blocks as trees of primitives with glue, page templates, the page order, penalty weights, and the options it offers to the reader | data files, written by a designer |
| **Page plan** | The display list for each page, with the block groups and the recorded reasons | the composer |

Each contract is a versioned schema. Each part is tested alone. The editor pass can be
replaced by a decision model. A style can be added without touching the editor or the
composer.

### 2.6 The fonts are fixed files, measured once. *(proposed, TASK-DK0366)*

Decision 2.1 holds only if the server measures the same font files that the reader draws.
Today that is not true:

- The mockups load Fraunces and Newsreader as **variable** fonts from the Google CDN with
  the optical-size axis on. The browser then changes letter widths with the type size.
- The server's tables cover Source Serif 4 and Inter only. Fraunces is not installed.
  `@fontsource/newsreader` 5.3.0 (OFL-1.1) is installed and ships **static** cuts.

So: the product ships static instances of the two faces (one optical size for each cut),
self-hosted, and the width tables are made from exactly those files with
`scripts/gen_font_metrics.py`. The reader sets `font-optical-sizing: none` and no
`font-variation-settings`. A cut that the style names and that has no table is an error
at style load, not a fallback. Kerning and ligatures are off in the tables; step 1
measures their effect and decides whether the reader also turns them off.

The approved look used variable optical sizes. Static cuts differ a little at the
largest and smallest sizes. The owner judges that in step 1, on the walking skeleton.

### 2.7 The frame is part of the style. *(proposed, TASK-DK0366)*

With lines broken on the server, a phone page is a second page plan, not a scaled page.
The contracts must allow that from step 0, even though the phone is built at step 7:

- A style declares one or more **frames**: size, margins, column count, column width,
  gutter, the line, the type sizes. A4 desktop is one frame. The phone is another.
- A page plan names the frame it was composed for. An edition may store one page plan for
  each frame.
- The reader picks the page plan for its frame. It never re-composes.

### 2.8 Where the engine lives. *(proposed; the ADR decides)*

A new package beside the old engine, `backend/app/curated/`, so no legacy module shapes
it. One module for each job, each under the 700-line ceiling:

| module | job | may import |
|---|---|---|
| `curated.contracts` | the four schemas (facts, editorial plan, style, page plan), Pydantic, versioned | nothing in `curated` |
| `curated.facts` | build facts from an item version | `contracts` |
| `curated.editor` | selector, lead, reading order, pairings, rundown, reasons | `contracts` |
| `curated.typeset` | width tables, line breaking, stored breaks | `contracts` |
| `curated.flow` | the port of `flow.js`: pour, notices, fit moves, end panel, split by job | `contracts`, `typeset` |
| `curated.critic` | the checker's rules and badness, on a page plan | `contracts` |
| `curated/styles/*.json` | style data, no code | nothing |

import-linter enforces the table: `editor` never imports `typeset` or `flow`, and `flow`
reads the editorial plan only through `contracts`. The ADR adds `backend/app/curated/` to
the gated doc triggers in `harness/harness.toml`, as `composition/` is today.

### 2.9 The page plan is accessible text. *(proposed)*

The reader draws a page plan as positioned HTML text, not as an image or a canvas: the
lines stay selectable, a screen reader reads them, and print uses the same markup. The
document order is the reading order, and a heading primitive is a heading element.

### 2.10 Contract rules for step 0. *(proposed, TASK-DK0366, from a cold read)*

- **Input and contracts.** The reader's preset and favourites are inputs to the editor,
  recorded in the editorial plan's `inputs`. A favourite is not a fact. The page plan
  carries only the mark to draw.
- **Sections.** The style declares the kinds of section and the rule that maps an item's
  mode to one. The composer derives the sections from the editorial plan.
- **Columns.** A frame declares its column widths and gutter. A section declares its span.
- **Stored line breaks live in the page plan.** A text primitive holds its lines. There
  is no separate typeset artifact: a page plan is already one for each frame.
- **Units.** Integer px at 96 dpi, origin at the frame's top left. Names end in `_px`.
- **Fit records are structured.** `{step, code, params}`, with the page's slack. Never prose.
  `flow.js` numbers its moves differently from page kit §7.5 and writes prose; the
  contract uses the page kit's steps.
- **Reasons stay structured** in the editorial plan. The style holds each code's sentence
  and its control (`Set by: …`). The composer prints the sentence into the page plan.
- **Pairings are the editor's.** The composer places them; it does not find them.
- **A style maps every body block kind** that facts can carry (paragraph, heading, quote,
  list, image, code). A kind with no mapping is an error when the style loads.
- **Page numbers and references** (contents rows, `Continued on page N`, note numbers) are
  stored in the page plan, for each frame.
- **Provenance.** A page plan records the engine, its version, the style and its version,
  and each contract's version.
- **The cover and the contents** are pages that the composer builds from style blocks,
  with a `role`.
- **The page plan holds resolved values**: sizes, cuts, colours. The reader never loads a
  style. The palette carries its print form (None).
- **Penalty weights** are optional in the style until step 2 uses them.
- **The step-2 oracle.** The hand placements in `days.js` (`pages`, `CHECK_EXPECT`) move to
  a test expectation file; they are not part of any contract.

## 3. What a block is, in the engine

A block is data in a style file: a tree of primitives with glue.

```
episode notice
  picture      aspect 2:3, width: min 180, ideal 300, max 320      glue priority 1
  label        text: series                 style: label
  title        text: title                  style: band-title
  marks        count: total, filled: episode
  line         "Episode {n} of {total}"     style: meta
  line         "Part {prev} printed {date}" style: meta-italic    when: continuity reason
  line         creator, when, length        style: meta
  notes        this feature's reasons       style: note
needs: title, series, episode, total
```

Six primitives cover the whole page kit: text flow, single line, picture, rule, marks, and
a list of rows. A stack and a row arrange them. A new block of an existing shape is a new
entry in the style file. A new primitive is rare, and it is the only thing that needs code
on both sides.

The exact words a block may print are the labels in page kit §4. They live in the style
file, in one place, so a label cannot be invented in code.

## 4. Pictures

A picture is the least controllable material, so its rules are strict.

- **Know its size.** Ingest records the pixel width and height. A block chooses a slot by
  the picture's shape: portrait, square, landscape, wide.
- **Stretch by kind.** An article's picture may go up or down by a small share. Key art, a
  sleeve and a video still may be sized up much more, and may carry a page (page kit §5a).
  *(decided by the owner; the numbers are proposals)*
- **Mind the pixels.** How far a picture may be drawn beyond its own pixel size is to be
  settled with real pictures at step 3.
- **Crop little.** A slot may trim a small, fixed share of a picture and no more. If the
  shape does not fit, the engine picks another slot or another template.
- **A picture below a size floor is not drawn**, and the block prints its text form.
- **Colour from the lead** is computed when the item is ingested, and stored as a fact.

## 5. Steps

Each step ends with something that runs and a proof. A step does not start until the one
before it has met its exit test.

### Step 0a. The specimen book: the creative work, before any engine *(owner: do the heavy creative work first)*
- **Deliver:** every template of page kit §7.1 drawn in the browser with hard material: a
  very long title, no deck, no picture, each picture shape, a title in Japanese, one notice
  and four, a rundown of four rows and of forty. Then whole editions for five kinds of day:
  a reading day, a watching day, a quiet day with two items, a heavy day with forty-five,
  and a day with no pictures.
- **Proof:** the shared checker passes on every specimen page, and the owner approves each
  template and each day by eye. A template that fails a hard case is redrawn or given a
  rule, in the page kit, before it is built.
- **Done, 15 November 2026.** Three rounds. Sixteen fixed templates drawn by hand (90
  pages, 63 with large holes). Then a strip stacker, twice, which did not fill. Then the
  two-column flow in `flow.js`, which the owner approved by eye on the weekend, heavy,
  watching and no-pictures days ("a lot better"). `edition.html` shows seven editions:
  3 to 10 pages, no page more than 144 px short against a limit of 152.
- **Not done:** the checker reports 16 failures on `edition.html`. Page kit §11 lists each
  cause. They are the first engine tasks and are not a reason to keep tuning the mockup.
- **What moves to the server:** all of `flow.js` except its measuring. Measuring is two
  functions, `measure` and `splitLines`, and they are the seam for decision 2.1.
- **Why first:** the engine can only choose among shapes that exist. Every shape and every
  limit that is decided here is one that the engine does not have to discover.

### Step 0. Contracts and the ADR
- **Deliver:**
  - An ADR for the new engine: §2.1 to §2.9, the package of §2.8, the import contracts,
    the doc trigger for the new path, and how an edition records which engine made it.
  - The four schemas of §2.5 as Pydantic models in `curated.contracts`, each with a
    version, and their JSON Schema exported for the reader.
  - The magazine style as a draft data file that validates: one A4 frame, the tokens, the
    sections and column items of page kit §7, the limits of §7.5, the labels of §4.
  - **A paper test of a second style:** the newspaper front of `paged-front.html`, written
    in the same schema, with six columns. Not drawn, not composed. Every field it needs
    and the schema lacks is a defect in the schema, fixed in this step.
  - A phone frame in the magazine style, as data only (§2.7).
  - The fixture (`material.js`, `days.js`) converted to facts and editorial plans.
  - Answers to §8, or the owner's acceptance of its recommendations.
- **Proof:** the seven editions' editorial plans and both styles validate. A schema test
  has a negative control for each contract (a reason without a code, a block that needs a
  fact the facts lack, a style that names a font with no table). import-linter passes
  with the contracts of §2.8 in place on an empty package.
- **Exit test:** the real days of step 3 are poured through `flow.js` (converted to its
  material format), and every fact they needed is in the facts contract. Then the owner
  accepts the ADR. No code under `backend/app/curated/` beyond `contracts` lands before that.

### Step 1. The walking skeleton: one article, typeset on the server, drawn by the reader
This step exists to test decision 2.1 before anything is built on it.
- **Deliver:** the static font files of §2.6, self-hosted in the frontend; the mockups
  switched from the CDN to those files, and `edition.html` re-run so its page membership
  and `FIT_REPORT` are recorded on the fonts the engine will use (the baseline for step
  2); width tables for the cuts, made with the existing script; the
  line breaker on top of the existing text measure, with stored breaks; the text-flow and picture
  primitives; the lead section of page kit §7.2 (a head, then its body poured through two
  columns over two pages); a display-list renderer
  on a development route of the reader; a browser test that compares each drawn line with
  its box.
- **Proof:** the long article from the fixture prints across two pages. In the browser
  test no line is wider than its box by more than one pixel, and every block of the text
  prints once, in order. The test also runs the 200 longest paragraphs of the step-3
  corpus when it exists, and a negative control: a table for the wrong cut must fail it.
- **Also deliver:** the contact-sheet tool of §6 item 4, in its first form: one image of
  every page of a page plan, made in development with the existing Playwright. The owner
  judges the static fonts on it.
- **Exit test, and the fallback:** if a drawn line is wider than its box by more than one
  pixel on more than one line in two hundred, stop. The first fallback is to add kerning to
  the width tables. The second is a shaping library on the server (the same kind that
  browsers use). Neither needs a browser. The plan does not go on until this holds.

### Step 2. The magazine style as data
- **Deliver:** the six primitives; all the blocks of the page kit as data; the sections,
  column items and moves of page kit §7 as data; a port of `flow.js` that uses the
  server's line breaker in place of the browser; the checker's rules computed on the page
  plan itself, with `slack` and `balance` rewritten for columns.
- **Proof:** from the editorial plans of the seven editions, the engine produces the same
  pages as `edition.html` re-run on the static fonts (step 1): the same page count, and
  the same items on each page. A difference is listed and explained, not tuned away. Then the
  defects of page kit §11 are closed one at a time, each with its check, until the browser
  checker (`check.mjs`, moved into the test suite) reports no failure.
- **Also deliver:** the one-column phone proof of §8.0: the same engine and the same
  editorial plans, with a narrow frame and no design polish.
- **Exit test:** the owner accepts the engine's pages as equal to or better than `edition.html`.

### Step 3. Facts from real sources
Step 3 starts at the same time as step 0 (lane B). Its first part, the corpus, is the
material that every later proof is judged on, so it comes first.

- **Deliver first, the corpus:** real days captured from the owner's sources (YouTube,
  Substack, AniList, feeds): at least a light day, a heavy day, a watching day and a day
  with no pictures, frozen as item versions. It is private: it lives under
  `harness-local/`, is never committed, and no log carries its content.
- **Then deliver:** reading minutes counted from the body; video length carried through; episode
  number, total and series as fields; creator identity; picture size. A private corpus of
  real days captured from the owner's sources, for tests and review.
- **Proof:** for each source, a test that the facts are present, and a list of what each
  source cannot state. The facts of the corpus validate against the facts contract of
  step 0. A fact that a plugin must newly emit touches the plugin boundary (gated).

### Step 4. The editor pass
- **Deliver:** the points selector with reasons; favourites; the lead; the reading order by
  tempo; pairing by creator and by day; the time budget; the rundown groups.
- **Proof:** on the corpus, every item is placed once and every feature has a reason. The
  owner judges the selector's features in the review station (one tap each: right to
  feature, or would not have); the selector's numbers are not tuned to that small sample.

### Step 5. The product path *(revised 15 November 2026, ADR-0089)*
Tasks in order, each with its proof:
1. **ADR-0089 accepted** (15 November 2026).
2. **Migration:** `profiles.composer` accepts `curated`; the `edition_page_plans` table. Proof: upgrade on a
   copy; the CHECK refuses an unknown engine; a legacy paper composes byte-identical.
3. **The curated compose service:** pool, facts, editor, flow for each frame, critic. Proof: the seven fixture
   editions compose twice to identical bytes; a one-item and a sixty-item pool both compose; import-linter
   shows `curated` importing no legacy module.
4. **Dispatch, binding and the write** (`composer_plan`, the page-plan rows, placement-less `edition_items`).
   Proof: a curated paper stores its plans and `curated/<schema>`; a legacy paper stores none; a curated
   failure fails the job with a structured reason; every feature once; `item_reads.mark` succeeds.
5. **API:** `GET /v1/editions/{id}/plan?frame=` with a response model. Proof: another user's edition is a 404;
   `openapi.json` has no drift.
6. **SvelteKit and the reader:** one page-plan sheet mounted where a page is mounted; a title opens the
   article reader. Proof: a Playwright test draws a real edition and opens an article; a legacy edition still
   renders.
7. **Print and documents:** one plan page per A4 sheet in the print palette; `docs/data-model.md`,
   `docs/auth-and-api.md`. Proof: a PDF of a real edition, one page per sheet, no colour.

### Step 6. The reader's choices and the new paper settings
- **Deliver:** presets, time, catch up or read, article mode and colour, set in the reader.
  The sources card offers suggestion groups (News, Tech, Video and so on) that the reader taps
  to follow; nothing is followed automatically. News starts with BBC News and Ars Technica
  *(owner, 16 November)*.
  A changed choice makes a new edition. The four-card paper settings of design §6.4
  (sources, editions, reading, look), with the look card's options generated from what the
  style declares. The old settings screen is not extended; it is removed at step 9.
- **Proof:** the same day cut at two presets gives two different, valid editions.

### Steps 7 and 8. The phone, as the second style *(owner, 15 November 2026)*
- **The reader on a phone is its own design** *(owner, 16 November)*: the reader today is
  built for a laptop. On a phone it should be easy to use: the phone frame's pages scroll
  (vertically, each page still a page of the plan), with a smaller bar. To be designed with
  the owner before it is built; the desktop spread stays as it is.
- **Deliver:** the phone as a designed style of its own, grown from the one-column proof of
  step 2, and a second page plan for each edition.
- **Proof, and the test of the whole design:** it ships with no change to the editor, the
  composer or the reader, and the checker passes at phone size with body text at a
  readable size. If a change is needed, the contracts were wrong, and they are fixed here
  before more is built. The newspaper front is not built; it was the paper test of step 0.

### Removal can start early *(decided: larger removals are allowed on this branch)*
Code that the running product does not use can go before the cut-over, as its own tasks,
each proven by the fast gate passing with the code gone. The first candidate is the second
of the two old composers with its stance files, its adapter, its development route, the
workbench scripts and their tests: the code scan found that nothing in the product selects
it. The first old composer, the old page renderer and the old settings screen stay until
step 9, because they are what runs today. Each removal also lets the expired documents
that the removed code cites move to the archive.

### Step 9. Cut-over and removal
- **Deliver:** the new engine as the default. Then removal of the old composers, the
  structural settings and their screen, the old page renderer, and their tests and
  documents.
- **Proof:** the test suite and the gates pass with the old code gone.

### Step 10. Learning
- **Deliver:** outcome records read by the editor pass; the seam for a decision model.

Steps 3 and 4 do not depend on steps 1 and 2, so two lanes can run at once.

## 6. How we know it is beautiful

No single test can say so. Four instruments together can.

1. **Hard rules, as property tests over the corpus.** Every item once. Every full text
   whole. Nothing outside its frame. No overlap. No hole without a recorded reason. These
   must hold for every day in the corpus, including a day with one item and a day with sixty.
2. **Server and browser parity, in the test suite.** The drawn page matches the page plan.
3. **Badness, tracked.** The total and the worst page for each corpus day, compared with
   the last accepted run. A change that raises badness must say why.
4. **A contact sheet for the owner.** One image of every page of the seven fixture
   editions and of the real days, made for each change to the composer or a style. It
   carries the checker's result and names every page that the manager did not view. The
   owner looks. This is the judge that the other three serve.

## 7. What the reader can change

| level | the reader does | where it lives |
|---|---|---|
| 0 | nothing | the default preset and the house style |
| 1 | picks a preset | in the reader |
| 2 | changes time, catch up or read, article mode, colour | in the reader |
| 3 | marks favourites, edits a preset, picks a style, sets a style's own options | one options screen, generated from the style |

A style declares each option with a default and one sentence. An option that cannot be
explained in one sentence is not an option. Penalty weights and thresholds are never
options.

## 7a. What the code already gives this plan

From a scan of the code at `dd9c10d3`. The first three rows were confirmed a second time.

| fact | what it means for the plan |
|---|---|
| The backend already measures text from committed tables of glyph widths, in whole-number arithmetic, with no kerning. A script builds a table from a font file. Four faces have tables. | Decision 2.1 extends something that exists. Step 1 adds the mockup's two faces as tables and adds stored line breaks. No font file and no font library is needed on the server. |
| The widths ignore kerning. | A measured line can be slightly wider or narrower than the drawn line. With stored breaks that changes a line's length by a little, never the line count. Step 1 measures how much. |
| A headless Chromium is already in the shared server image, for sources behind a wall. It is optional when the worker runs. | The owner's concern about weight applies to something that already ships. This plan still keeps it out of composing. Whether it stays in the image at all is a separate question for the owner. |
| The reader has no field that says how to draw an edition. One page component is mounted in four places. A page gives the camera only a key, a count and a size. | Step 5 adds a kind to the edition and one switch where the page component is mounted. The camera and navigation do not need to change. *(the last point is inferred, not read)* |
| A stored plan never leaves the server today, and nothing in the product sets which engine a paper uses. | Step 5 must add both to the API. Nothing existing is in the way. |
| A source already has a priority from 1 to 5 for each paper, and a ranker reads it. | Favourites may be this value given a clearer name, not a new table. To decide at step 0. |
| Reads and fetch counts are stored and no composer reads them. | Rarity and outcomes have data waiting (step 4, step 10). |

## 8. Decisions to make at step 0

### 8.0 The owner's answers, 15 November 2026 *(owner)*

- **Faces:** Fraunces and Newsreader, as static cuts. The display cut is made at the
  optical size that the titles use, because a wrong cut shows there first.
- **Text size:** zoom of the page. The article reader view is ordinary reflowing text and
  honours a real text-size setting: that is where long reading happens.
- **Kerning:** on in the reader, and measured. Step 1 reports the drift for titles and for
  body text separately.
- **Pictures:** pixel size now, from file headers with the standard library. Colour from
  the lead waits for an image library; until then the colour picker does not offer it.
- **Sittings:** 5, 20 and 60 minutes as a start. Watching and listening time do not count
  against the sitting.
- **Real days:** captured from a dev account set up with real sources, and poured through
  `flow.js` before the facts contract is frozen (step 0 exit test), not only used for tests
  afterwards.
- **Old editions:** dropped at the cut-over. **Chromium:** left as it is.
- **The phone:** a cheap one-column proof at step 2: the same engine with a narrow frame and
  no design polish. The phone frame is the second style of step 8 (a real second layout
  that the product needs). The newspaper front stays a paper test of the schema only.
- **Favourites and source states:** replace the 1–5 priority. The dev data has all 410
  sources at the default 3, so no mapping demotes anything. *(proposed, after two checks)*
  A favourite is a **creator or a series**, as the reasons print it ("You marked Iris
  Okafor as a favourite"). A source has two states, normal or rundown only. Marking a
  source as a favourite marks its creator.
- **Video length:** the YouTube plugin already reads the length from the watch page with
  no key (`duration_limit`, off by default). Step 3 turns it on for the corpus sources and
  decides its default. A video with no length prints without one.
- **Sign-off:** every contact sheet shows every page of the seven fixture editions and the
  real days, carries the checker's result, and names the pages the manager did not view.
- **ADR-0088 is accepted** (15 November 2026). Steps 1 and 3 may build under
  `backend/app/curated/`.
- **Titles:** the facts builder removes a trailing segment that equals the outlet's name
  ("… | BBC News") and trailing hashtags, and records each removal as a structured fact.
  It changes no other word.
- **Excerpts:** an item with `text_extent` `excerpt` never prints as a full article or a
  preview. It is a rundown line, or a notice when its picture earns room.
- **No answer key** *(owner, 15 November 2026, replacing the earlier decision)*: a tick list
  over a few days is too small and too cold to tune against, and taste differs by mood. The
  selector is judged in three ways instead: the owner's one-tap verdict on each feature in the
  review station (it catches gross errors); what the reader actually opens once step 5 ships
  (`item_reads`, the long-term measure, step 10); and the reader's own controls (favourites,
  rundown-only sources, presets). The selector's numbers stay explainable defaults.
- **The default preset** is Weekend for now.
- **Carry-over:** an item from the last 7 days that was never featured and never opened may
  be featured once.
- **Shipping:** commits on the branch; one pull request at the cut-over (step 9).
- **Step 1's look is accepted** (static Fraunces at optical size 44 and 96, Newsreader at
  16). fontTools and brotli are a dev-only dependency group; the product image never
  installs them.
- **Title trims, widened:** a trailing segment exactly equal to the outlet **or the creator**
  that the payload states, and trailing hashtags. An episode's title that begins with exactly
  its series name and a separator prints without that prefix under the series label. Each
  removal is recorded; no other word changes.
- **Features and notices** *(owner: video and music cost space, not time; the manager's
  call)*: reading features fill the sitting's minutes up to the feature count; notices
  (video, episode, album) have their own cap of about a third of the feature count (1, 2
  and 4 for short, medium, long) and cost no minutes. A notice may lead only as a favourite
  or the next part of a followed series. A preview costs the minutes it prints.
- **Step 5** (ADR-0089, accepted): page plans in their own table `edition_page_plans`; the
  editorial plan and the critic's summary in `editions.composer_plan`; a paper opts in through
  `profiles.composer = 'curated'` and the default flips at step 9; a curated failure fails the
  job with a structured reason, never a fallback to the legacy engine.
- **A day with nothing to feature** *(owner, 16 November)*: when every item is an excerpt or
  a notice that may not lead, the edition is a rundown edition: the cover and a rundown of
  every item (title, source, a line of the source's own excerpt), each opening its article. No
  lead. The editorial plan's lead is optional for that case only.
- **Unsized pictures** *(owner, 16 November)*: a picture whose facts state no shape prints at
  3:2 until ingest records its real size from the file header (standard library).
- **The lead's picture appears once on a spread** *(owner, 16 November)*: when the cover
  shows the lead's picture, the lead's opener uses the item's second picture, or prints with
  none.
- **Pictures are resized for the page** *(owner, 16 November)*: the backend fetches each
  picture once, resizes it with Pillow to a few fixed widths, caches it, and SvelteKit serves
  it; only pictures from the reader's own items. ADR to follow.
- **The phone masthead** *(owner, 16 November)*: a frame narrower than 400 px sets the
  masthead smaller (48 px), so the cover fits its page. This is the first rule of the phone
  style (steps 7 and 8).
- **No jump lines** *(owner, 16 November)*: a magazine reads straight on, so a body that
  runs onto the next page prints no `Continued on page N` or `Continued from page N`.
- **A video looks like a video** *(owner, 16 November)*: an item that is only a video (no
  text of its own) never prints as an article. It prints as a watch page: the still with a
  play mark and its length, the title, the source, one line of the description at most, and
  `Watch on <platform>`. The same holds for a video lead.
- **The phone's type scale** *(owner, 16 November)*: on the phone, reading text is set at
  93% and display type at 75% of the A4 sizes (measured: 127 to 111 phone pages over eleven
  editions; titles wrap to three lines at most; body about 43 characters a line).
- **A feed fetches the full story** *(owner, 16 November)*: when a feed item is an excerpt,
  the source fetches the linked page and extracts the story, on by default for every feed
  source, with a per-source switch off. It respects robots.txt, stops at a paywall and keeps
  the excerpt then. ADR to follow (plugin boundary, gated).
- **A video's length prints once** *(owner, 16 November)*: the still's badge carries it, so
  no `N min to watch` line repeats it beside the still, and a video's notice prints no
  `Continues in the reader view` tail.
- **A video lead is not repeated** *(owner, 16 November)*: when a video leads, the cover is its
  page. The body does not print the same video again as a watch page; it starts with the next
  section.
- **The rundown is set like the mockup** *(owner, 16 November)*: group heads (`To read`,
  `To watch`, ...), their counts, and the rows align to the column grid and the type of
  `docs/mockups/curated-edition/magazine.html`'s rundown, not a looser approximation.
- **The rundown's size** *(owner, 16 November)*: the rundown prints the best rows by weight,
  about two pages' worth (a provisional number), then one line per source for the rest
  (`BBC News, 31 more`), each opening that source's items in the reader. Every item stays
  reachable; none is printed twice.
- **A video lead's pairing is on the cover** *(owner, 16 November)*: under a video that leads,
  the cover prints its pairing (`Also from BBC News` and its items) beneath the still. When
  the cover cannot fit it, those items become rundown rows; they never open page 2.
- **Print a fact once** *(owner, 16 November)*: every label, line and number prints once, in
  the place a reader looks for it. A label that repeats a fact the page already shows goes.
- **Direction** *(owner, 16 November)*: emphasis is the product (a few things get much more
  room, and the reader can see why); the paper has tempo (after a long read, something light;
  never two dense notice pages in a row); one grid, matched to the mockup exactly; the
  source's words cleaned, never rewritten; decisions shown quietly. Covers that vary with the
  day (one picture, a typographic cover, a grid) come after step 6.
- **The rundown's block costs a page, accepted** *(owner, 16 November)*: one 520 px block as in
  the mockup; heavy, morning and weekend run one page over the reference's count. Do not
  restore two columns to reach parity.
- **A video's credit carries no length** *(owner, 16 November)*: the still's badge prints it.
- **The edition read drops the legacy placement fields now** *(owner, 16 November)*: an OpenAPI
  change for curated editions, ahead of the step 9 removal.
- **Step 6, how a reader shapes the paper** *(owner, 16 November)*:
  - **Source control is layered.** A casual reader sets nothing. In the paper, a tap on a
    source or a byline offers More room, Less room, Rundown only, and a star for a writer or a
    series: one tap, undoable, and the page later says why (`More room: you asked`). The
    Sources card is the record of everything the reader told the paper, editable, with More /
    Normal / Less per source. Behind `More options`: a per-source cap per edition and muted
    topics or keywords (later). At most one nudge per edition on the end page, from opens and
    verdicts, changing nothing until the reader taps (step 10).
  - **Reader-bar choices last one sitting**; colour is saved to the paper.
  - **Printing**: any edition prints; an edition row may use the Print preset (e.g. `Saturday
    09:00, Print`). No separate screen or print setting.
  - **Suggestions**: a small static list in the repo, grouped (News, Tech, Video, Podcasts,
    Writing); tap to follow; nothing followed automatically. Ars Technica is under Tech.
- **Desks** *(owner, 16 November)*: the paper is organized into desks (News, Local, Watching,
  Long reads, or one the reader makes). Three separate axes: **kinds** (what an item is;
  plugins supply them), **desks** (how the paper is organized: a data rule naming which items
  belong, the desk's room and its place), **formats** (how a desk is presented: feature,
  briefing, agenda, watch grid, digest; section templates in the style). Default desks are
  derived from the reader's source groups and are editable (rename, reorder, hide, make one).
  The order is stable from edition to edition; the room adapts to the day, and the lead may
  come from any desk. A desk with nothing new prints one line on the contents page. Today's
  edition becomes one desk in the feature format, so nothing breaks. Design and ADR now; build
  desks and the agenda format (events) before step 6's build.
- **Desks, decided** *(owner, 16 November, ADR-0092 accepted)*: a desk front names its desk
  once in the page and once in the running head (no `Desk N · format` eyebrow). An excerpt may
  print as a brief inside a briefing (title, one line of the source's summary, source); it is
  still never a feature or a preview. The reader may state a place (a town or a postcode) in
  the Local desk's settings, stored on the paper only; with no place, the agenda shows no
  distance and filters nothing by it. **A source's desk is a source tag** (the existing
  `sources.tags`): a suggested source ships its tag, another source's is guessed from its kind
  (video to Watching, events to Local, otherwise Reading), and the reader moves a source by
  changing it, on the Sources card or from the tap sheet. No new table.
- **A paper with many sources** *(owner, 16 November)*: settings are desks first (one line
  each: name, source count, room, format), then the record of only the sources the reader
  told the paper about (`You told the paper about 14 of 10,214 sources`), then a search-first
  index of every source (filter chips: desk, kind, room, starred, quiet, failing; only the
  visible rows drawn; bulk actions on a filter or a tag), and one health line (`9 sources
  silent 90 days · 3 failing`). Labels, not sentences; help behind an (i). At most two levels:
  desk, then source. **Bundles** (an OPML import or a curated list) stay one unit, a tag over
  their sources, given room or removed at once; one source inside can still be changed.
  **The engine scales with the desks build**: the rundown's remainder collapses per desk
  (`News: 2,104 more from 290 sources`, the largest sources named); each desk's pool is
  narrowed by recency and weight before full facts; a synthetic 10,000-source pool is a
  standing test (compose time, pages, memory; the settings index's search time and rows drawn).
  *(The 16 November standing-test requirement stays here as history. ADR-0108 supersedes it on
  28 November 2026.)*
- **Scale and the fast suite, decided** *(owner, 28 November 2026; ADR-0108 accepted)*: Design
  for scale in the engine. Do not repeat whole-pool cadence work in one edit. The fast suite
  tests ordinary-size exact-once invariants: every item is placed once, two items from one
  source stay two items, caps keep their remainder, reasons stay truthful, and cases do not
  share state. Large synthetic pools belong to a separate harness or to a redesign that changes
  the scaling model. See ADR-0108.
- **Settings at scale, decided** *(owner, 16 November)*: **a source's desk is per paper**, held
  on the paper's link to the source (`profile_sources`), not on the account-wide tag; tags stay
  as bundles and suggestions (ADR-0092 needs an amendment). **A Library** at account level
  holds every source (search-first index, filter chips, bundles, health, bulk actions);
  **each paper's settings stay lean**: a live flatplan of today's paper, its desks, its
  editions, its look. Starred, More, Less and failing are filters, never repeated lists. One
  place per concept: an edition row is "when -> which cut", and the cut is edited from the row
  (no separate Reading card). Show, not tell: a changed choice redraws the flatplan with its
  cost (`+2 pages, +8 min`); the Look card shows today's lead page in each style. No blurb
  that states the obvious. A title is read first: a picture never sits left of its title in
  the same row. Design: two contrasting concepts over a synthetic 10,000-source set, then the
  owner picks (step 6 mockup v3).
- **Settings v3 review** *(owner, 16 November)*: **the paper sorts; the reader overrides.**
  Desk membership is a rule over each item's facts (kind, measured length, the source's
  stated desk; later, signals from the reader's own accounts, such as an AniList or IMDb
  watching list), so one source's items may land on different desks; a per-paper desk on a
  source is an override, not a chore. **No Off / Less / Usual / More** in settings: the
  paper curates. A source's treatment is chosen in the reader, in plain words
  (`Always feature`, `Paper decides` (default), `List only`), and shown in the Library only
  when changed. **No page strip** in settings (it confused; pages vary, an edition may run to
  30): a changed choice states its cost in one line (`about 20 min · 8 pages`), and `Preview`
  opens the paper. The Look gallery stays. **Editions read as a schedule** a new reader
  understands (`When your paper arrives`). **The Library is a prominent destination** (in the
  main navigation and as a Sources card on each paper), browsed by desk, kind and bundle;
  search is present but not its main purpose. Labels a newcomer understands: no `told this
  paper` / `in this paper` pair. Layout as compact as concept B. **No Claude implementers**
  (usage): Terra, then DeepSeek; the manager directs taste.
- **Tempo, decided** *(manager, owner delegated the call, 16 November)*: **keep** the rule
  that a notice run longer than a page yields to the next section of another kind
  (`flow/tempo.py`, `fit.tempo_yield`). Why: it serves design §2's tempo directly; it moves
  only page breaks between sections, never the editor's order or an item; it costs no page
  (watching a4 6 -> 5, fullstory phone 180 -> 179, others equal); it records its reason; it is
  48 lines. Two limits: **with desks, it never moves a section across a desk boundary** (a desk
  is a unit in a stable order; inside a desk its format owns the rhythm, and a briefing is
  dense on purpose); and it stays a constant until a second style needs another tempo, then
  it becomes style data. `pour.py` stays at its ceiling: any growth there first moves the
  driver loop out.
- **Settings v4 review** *(owner, 16 November)*: the **Library opens with search and quick
  filters** as in v3 (chips: changed by you, needs attention, starred, failing, desk, kind,
  bundle), with the browse groups under them when nothing is typed. **A length reads as
  minutes first** (`Weekdays 07:00 · 20 min`); a cut's name (Morning tea) is optional and
  secondary. **Arrival and desks sit side by side** on a wide screen, stacked on a phone,
  each compact. **Each desk shows what it looks like**: a small drawing of its format
  (briefing, agenda, watch grid, feature, digest), not a page strip. **Desks are generated**
  to cover the basics, so every source lands somewhere: a desk appears when the reader has
  sources for it (News, Local, Watching, Listening, Long reads; More takes the rest); a desk
  with nothing today is skipped quickly in the paper (one contents line at most). The reader
  can add a desk (name, which items, format). **A Listening desk** joins the defaults
  (podcasts, albums, tracks).
- **Many kinds of data** *(owner, 16 November)*: expect marketplace finds (eBay, Facebook
  Marketplace), today's package deliveries (Amazon), local events near the reader (Partiful:
  what is on in the area, as `event` items for the Local desk's agenda; no RSVP), and more
  (Hacker News: not wanted for now, owner). The engine must not need a change for each. Direction (ADR to draft): **an item is a
  kind over facets.** The engine understands a small closed set of facets (text and length,
  media, when and where, price, status and its time, people and RSVP, score and discussion);
  a plugin's kind is open and maps to facets. Desk rules and formats select on facets, never
  on a plugin's name. **Any plugin prints without an adapter**: a generic adapter builds facts
  from the item envelope (title, url, time, summary, picture, `length_hint`) so a new kind
  prints as a row or notice at worst; today the facts builder refuses an unknown plugin, and
  that refusal goes. **State is not reading**: a delivery or a reservation is a
  status with a time, printed at a glance (an "At a glance" desk in a briefing-like
  format), never a feature.
- **Covers, approved** *(owner, 16 November)*: the six covers of
  `docs/mockups/curated-edition/covers.html` (picture lead, video lead, type-only, briefing
  for a news-heavy day, quiet day, desks contents-led), each chosen by a one-line rule from
  the day's shape, are the direction. Build them after desks print; the variety measure
  (`critic/variety.py`) must show the cover part's distance rise.
- **Settings v5 review** *(owner, 16 November)*: ADR-0093 accepted. **No Sources card on a
  paper's page** (it drew too much attention); **the Library is a tab beside the paper**
  (`Papers · Library` at the top), the one way in. **"Desks" must explain itself to a new
  reader**: name the idea in the reader's words (sections of your paper), with a one-line
  subtitle and each desk showing what goes in it; consider calling them **Sections** in the
  interface (the engine keeps `desk`).
- **Each device its own gestures** *(owner, 16 November)*: the phone reader mockup is
  approved. Do not force one gesture set on both devices. On a **laptop**, a section opens
  **in place** (the row expands inline, or a side panel), never a sheet rising from the
  bottom; sections **reorder by drag** (with a handle, and keyboard move up/down for access).
  On a **phone**, bottom sheets and a long-press drag stay. Hover, right-click and keyboard
  shortcuts are laptop affordances; swipe and sheets are phone ones.
- **The sections paper** *(owner, 16 November)*: **why notes go behind a tap** (not printed on
  the page; the reader asks an item why it is here). **A section opens with a full section
  front**: a designed page like a magazine divider (the section's name, what is inside today
  with counts and the top titles, a picture from the section), never an empty page.
  **Empty sections** print one quiet contents line when the contents page has room; when
  it would cost paper, they are hidden. **A briefing holds about 8 to 12 briefs**; the rest
  go to the section's "N more" line.
- **One Library, opened in the paper's scope** *(owner, 16 November)*: the Library is global
  (sources are the user's, fetched once, shared by papers); opened from a paper it shows that
  paper's sources, with a switch `In <paper> (n) · All sources (N)`. In All sources each row
  shows the papers it feeds (`Not in a paper` when none); a selection, a bundle or one source
  can be **added to the current paper** (undo). A new source joins the Library and the current
  paper by default. Removing a source from a paper never deletes it; deleting is separate and
  names the papers that lose it. No per-paper libraries.
- **Sections print as light departments; spreads mix** *(owner, 16 November, night; replaces
  "a section opens with a full section front")*: the sections build printed each section as
  one format repeated (twelve identical video tiles, ten brief rows, a divider page) and read
  as monotonous blocks; the magazine mockup reads as curated because every spread mixes one
  big piece with smaller ones. Sections keep their job in the data and the settings (where an
  item goes, its minutes, a stable order). In print a section is a **small opener** (name,
  today's count, minutes) at the top of the page where it starts, plus the running head; **no
  divider page**. **Every spread has one dominant piece and a supporting cast in at least two
  sizes**; no three same blocks in a row; a short section may share a spread with the next;
  Watching prints one large video and a list, not a grid of many tiles. **Proof first**: a
  mockup of 4 to 6 spreads built from the real live day (16 November), approved by the owner,
  before the engine changes.
- **The mixed spreads, reviewed** *(owner, 16 November, night)*: the mixed mockup looks better
  and is the direction, but **it wastes too much white space**. Air is a deliberate choice, not
  what is left over: a page ends full (each column filled to its foot, within a line or two),
  and an empty band is a defect the judge flags. At the real volume (about 35 News items on the
  live day), the space fills with the day's own material: more briefs, longer excerpts, a deck
  under a second, a "more in News" band; never with invented copy or blown-up pictures.
- **The grid holds, whatever the lengths** *(owner, 16 November, night; the mixed spreads
  approved as the direction)*: a quarter-page cell must look like a quarter. Unequal titles and
  decks warped the "Also in News" grid: rules at different heights, a byline floating, three
  items in a 2x2 grid leaving an empty cell. Rules: cells in one row share one height and their
  rules align; the byline sits at the cell's foot; a grid is filled completely (the item count
  fits the cells, or one item spans the row, or the editor picks another arrangement); text is
  fitted to the cell (title and brief cut by lines, never the cell stretched). The judge checks
  alignment, not only overflow.
- **Parity rule:** no line over 1 px on a frozen fixture; at most one line in 200 over 1 px
  on real corpus text.
- **Caps and tracking are the style's to state** *(owner, 17 November)*: `TypeSpec` gains
  optional `caps` and `tracking_px` fields, validated by the style fixture. The cover date
  labels and the folio print as tracked small caps because the block says so, not because the
  reader guesses by role. Keep the schema minimal: no other text properties follow without an
  owner decision.
- **The pairing contract stands** *(owner, 17 November)*: a cover that cannot fit the pairing
  still sends its items to the rundown. The tighter row glue changed which fixture overflows;
  the test finds a case that truly overflows rather than re-pinning the contract away.
- **Fill like an artist, not a filler** *(owner, 17 November)*: when a page has room, the
  engine may give it to a piece that earns it — an album with its tracklist printed large as an
  art piece, a notice scaled up to be the spread's dominant. Space is spent on the day's own
  material at full voice, never padded or invented. Bold scale-up is preferred to timid even
  fill; the owner checks the result.

### 8.1 The questions as first asked

The owner has not answered 1, 2 and 4 yet. Each has a recommendation, chosen as the most
reversible; step 0 builds to it unless the owner says otherwise.

1. **Old editions at the cut-over.** Keep a frozen renderer for them, or drop them. The
   product is in development, so dropping is possible. *(owner)* **Recommended: drop.**
   Nothing before step 9 depends on the answer.
2. **Text size.** With lines broken on the server, the reader's text-size control becomes
   zoom of the page, or a small set of sizes that each have their own page plan. *(owner)*
   **Recommended: zoom of the page**, with the phone frame (§2.7) as the answer for small
   screens. More sizes stay possible later, because a page plan already names its frame.
2a. **The faces.** The approved look's Fraunces and Newsreader as static cuts (§2.6), or
   the Source Serif 4 and Inter that are measured today. *(owner)* **Recommended: Fraunces
   and Newsreader**, judged again on the step-1 contact sheet.
3. **The image's browser.** Whether Chromium stays in the server image for walled sources,
   becomes an optional add-on, or goes. It is not part of this engine either way. *(owner)*
4. **Scripts other than Latin.** Titles from AniList can be Japanese. Wide characters are
   simple to measure. Mixed scripts need a fallback font with known metrics. *(to verify)*
   **Recommended:** measure a character in the CJK ranges as one em, draw it in the
   system's CJK face, and test the drift on the corpus's Japanese titles at step 1. A
   bundled CJK font is large and is a last resort.
5. **Where a picture's size and colour are computed**, and with which library. *(to verify)*
6. **How much of the old code is reused.** The text measure and its tables, the page frame
   arithmetic, the camera, the pool and the edition store are candidates. Each is reused
   only if it has no tie to the old page model.

## 9. Risks

| risk | how the plan meets it |
|---|---|
| Server and browser break lines differently | Step 1 tests it first, with a stated fallback. Stored line breaks remove the worst outcome. |
| The style language grows into a bad CSS | Six primitives, a stack and a row. A new primitive needs a written reason. Step 8 tests the limit. |
| The engine's pages are valid but dull | Badness includes repetition and rhythm. The contact sheet shows it. Step 2 does not close without the owner. |
| Real pictures break the look | Strict picture rules (§4) and the real corpus at step 3. |
| The work stalls in the middle | Every step ends in something that runs. Two lanes are independent. |
| The server's fonts differ from the reader's | §2.6: one set of static files, tables made from them, a style that names a cut with no table is refused. |
| A character the faces lack (the euro sign is missing from both; CJK titles) | The typesetter refuses an uncovered character by name. Step 2 adds a fallback cut with its own table, drawn by the reader in the same font stack. |
| The style schema fits only the magazine | The paper test of a second style in step 0, before any code depends on the schema. |
| The engine is judged only on the fixture | The corpus is the first part of step 3 and starts with step 0. |
| The old direction returns through old code and documents | The engine is built beside the old one, the old documents are archived, and step 9 removes the rest. |

## 10. What this plan does not include

A language model. A learned selector. New sources. Editing or summarising a source's text.
A layout that the reader's browser computes.
