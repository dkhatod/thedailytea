# The curated edition: implementation plan

**Status:** draft for the owner's review, November 2026 (TASK-DK0363). Not an ADR. No code
exists for it. The design is `docs/curated-edition-design.md`. The pages are specified in
`docs/curated-edition-page-kit.md`. The target is `docs/mockups/curated-edition/magazine.html`.

**How to read the marks.** *(decided)* is the owner's decision. *(proposed)* is this plan's
recommendation and is open to change. *(to verify)* depends on a fact about the code that
has not been confirmed yet.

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
- **Deliver:** the four schemas (§2.5). The mockup's fixture rewritten as an editorial
  plan. An ADR for the new engine. The answers to the open decisions in §8.
- **Proof:** the fixture validates against the editorial plan schema.

### Step 1. The walking skeleton: one article, typeset on the server, drawn by the reader
This step exists to test decision 2.1 before anything is built on it.
- **Deliver:** width tables for the mockup's two faces, made with the existing script; the
  line breaker on top of the existing text measure, with stored breaks; the text-flow and picture
  primitives; the lead section of page kit §7.2 (a head, then its body poured through two
  columns over two pages); a display-list renderer
  on a development route of the reader; a browser test that compares each drawn line with
  its box.
- **Proof:** the long article from the fixture prints across two pages. In the browser
  test no line is wider than its box by more than one pixel, and every block of the text
  prints once, in order.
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
  pages as `edition.html`: the same page count, and the same items on each page. Then the
  defects of page kit §11 are closed one at a time, each with its check, until the browser
  checker (`check.mjs`, moved into the test suite) reports no failure.
- **Exit test:** the owner accepts the engine's pages as equal to or better than `edition.html`.

### Step 3. Facts from real sources
- **Deliver:** reading minutes counted from the body; video length carried through; episode
  number, total and series as fields; creator identity; picture size. A private corpus of
  real days captured from the owner's sources, for tests and review.
- **Proof:** for each source, a test that the facts are present, and a list of what each
  source cannot state.

### Step 4. The editor pass
- **Deliver:** the points selector with reasons; favourites; the lead; the reading order by
  tempo; pairing by creator and by day; the time budget; the rundown groups.
- **Proof:** on the corpus, every item is placed once and every feature has a reason. The
  selector is scored against the owner's answer key for a few real days.

### Step 5. The product path
- **Deliver:** the engine as a third value beside the two old ones; the page plan stored
  with the edition; the reader drawing a page plan inside its existing camera, navigation
  and chrome; a title opening the article reader; the edition colour; print.
- **Proof:** a real edition composed, stored, reopened and printed. An old edition still
  opens until the cut-over.

### Step 6. The reader's choices and the new paper settings
- **Deliver:** presets, time, catch up or read, article mode and colour, set in the reader.
  A changed choice makes a new edition. The four-card paper settings of design §6.4
  (sources, editions, reading, look), with the look card's options generated from what the
  style declares. The old settings screen is not extended; it is removed at step 9.
- **Proof:** the same day cut at two presets gives two different, valid editions.

### Step 7. The phone
- **Deliver:** a narrow frame in the style, and a second page plan for each edition.
- **Proof:** the checker passes at phone size with body text at a readable size.

### Step 8. A second style
- **Deliver:** one more style, for example the newspaper front from the second mockup round.
- **Proof, and the test of the whole design:** it ships with no change to the editor, the
  composer or the reader. If a change is needed, the contracts were wrong, and they are
  fixed here before more is built.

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
4. **A contact sheet for the owner.** One image of every page of a set of real days, made
   for each change to the composer or a style. The owner looks. This is the judge that the
   other three serve.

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

1. **Old editions at the cut-over.** Keep a frozen renderer for them, or drop them. The
   product is in development, so dropping is possible. *(owner)*
2. **Text size.** With lines broken on the server, the reader's text-size control becomes
   zoom of the page, or a small set of sizes that each have their own page plan. *(owner)*
3. **The image's browser.** Whether Chromium stays in the server image for walled sources,
   becomes an optional add-on, or goes. It is not part of this engine either way. *(owner)*
4. **Scripts other than Latin.** Titles from AniList can be Japanese. Wide characters are
   simple to measure. Mixed scripts need a fallback font with known metrics. *(to verify)*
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
| The old direction returns through old code and documents | The engine is built beside the old one, the old documents are archived, and step 9 removes the rest. |

## 10. What this plan does not include

A language model. A learned selector. New sources. Editing or summarising a source's text.
A layout that the reader's browser computes.
