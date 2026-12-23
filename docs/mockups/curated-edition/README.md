# Curated-edition mockups

Browser mockups for `docs/archive/curated-edition-design-2026-11.md`. They test a look and a page
structure. They are not the product, and they prove nothing about the composer.

All material is fictional and lives in `material.js`. Every mockup loads it with
`<script src="material.js">` and prints its text unchanged. Open a mockup directly in a
browser; there is no build step.

| file | round | what it is | status |
|---|---|---|---|
| `material.js` | all | The shared fixture: 19 items, two presets, the reasons the selector would return. | current |
| `quiet.html`, `vivid.html` | 1 | Two looks as scrolling web pages. | **rejected**: the edition is pages, not a web page (design §5.4) |
| `paged-front.html` | 2 | A newspaper front: lead, briefs, a rundown rail. | not chosen; the rail idea is kept (design §12.1) |
| `paged-programme.html` | 2 | A programme: an index with every item and its time. | not chosen; the aligned times are kept |
| `paged-notes.html` | 2 | Reasons printed as numbered notes in the margin. | not chosen; the margin note is kept |
| `paged-feature.html` | 2 | A magazine: cover, contents, openers, a back-page rundown. | **chosen as the base**, with known defects (see below) |
| `magazine.html` | 3 | The magazine rebuilt from the page kit in design §12. Desktop only. Every page tuned by hand. | **approved look.** Its type, blocks and colour are what `edition.html` reuses. It is not a layout to copy: a person placed it. |
| `specimens.html`, `specimens.js` | 4 | Sixteen fixed page templates, each drawn three times on hard material (48 pages). | **a failed stress test, kept as a record.** Large holes on 27 pages. Its findings rewrote page kit §7. |
| `days.html`, `days.js` | 4 | Five whole editions placed by hand from the fixed templates (42 pages). `days.js` is good material and is reused. | **failed on space**: holes on 36 pages. The material stays; the pages are replaced by `edition.html`. |
| `edition.html`, `flow.js` | 5 | **The reference.** One layout procedure that fills every page of seven editions from page kit §7, with no hand placement: a two-column flow, notices arranged in pairs with an odd one large, spare space spent on a picture, an end panel that closes the last page. | **approved in direction by the owner, 15 November 2026** ("a lot better"). Not finished: 16 checker failures, listed with causes in page kit §11. |
| `check.mjs` | 3 | The shared checker. `node check.mjs <file.html>`. It states the `data-` attributes it needs at the top. | current; passes on `magazine.html`, reports 16 failures on `edition.html` (page kit §11), fails on `paged-feature.html` as it should |
| `desks.html` | 6 | **Proposed.** One edition as desks (design §14, ADR-0092): contents, News (briefing), Local (agenda), Watching (watch grid), Long reads (feature), More (digest), and a phone agenda. Hand-placed, static, fictional. Not run through `check.mjs`. |
| `settings-v3.html` | 6 | **Superseded by v4.** Two concepts over 10,214 synthetic sources (A paper-first, B search-first), desktop and phone; shared flatplan, desk, source, edition, look and virtualised Library. Static, fictional. Not run through `check.mjs`. |
| `settings-v4.html` | 6 | **Superseded by v5.** One compact concept after the owner's v3 review: when your paper arrives, one-line desks (the paper sorts), a Sources card, the Look gallery; a browse-first Library; a source sheet and the reader tap sheet with three plain treatments. Static, fictional. Not run through `check.mjs`. |
| `settings-v5.html` | 6 | **Historical v5 cutover reference (22 November 2026).** For new work see [Collection and discovery](../../product.md#product-model). The source panel's title is the source's one name, editable, with where it came from (ADR-0088 amendment 10 §8). The v4 concept after the owner's v4 review: the Library opens on the whole account (10,214 sources) with a paper selector that scopes every count, a prominent search box and quick-filter chips (changed by you, needs attention, starred, failing, desk, kind, bundle) and the browse groups under them; arrival and desks sit side by side, a length reads in minutes first (`Weekdays · 07:00 · 20 min`) and the editor offers 10 / 20 / 45 / 60 or custom; each desk row carries a 36 × 48 drawing of the page its format prints and the desk sheet picks a format by picture; sections are generated (News, Local, Watching, Listening, Long reads, then More), one grey hint line for an absent desk, and Add a desk takes kinds, a bundle or chosen sources; the source sheet has one row per paper (checkbox · paper · desk · treatment, treatment per paper); a bundle is one unit, removed with Undo; the reader tap sheet keeps the three plain treatments. Static, fictional. Not run through `check.mjs`. | current |
| `covers.html` | 6 | **Proposed.** Six covers of one fictional day — Friday 13 November 2026, the same twenty-minute day as `desks.html` — each drawn by the day's shape: picture lead, video lead (play mark and length on the still only), type-only lead, a briefing for a news-heavy day, a quiet day (one item, much air), and a contents-led desks cover. The one-line rule above each page says when that shape is used; the edition colour comes from the lead picture. Static, fictional. Not run through `check.mjs`. | current |
| `phone-reader.html` | 7–8 | **Proposed.** The phone as its own design at 390 × 844: the plan's pages scroll vertically, each still a page with visible edges, under a small bar (paper name, page n of N, Aa) that hides on scroll down and shows on scroll up. The bar's contents sheet lists the sections; tapping a source opens the tap sheet (Always feature / Paper decides / List only, Move to section, Unfollow); Aa sets 16, 17 or 20 px of body text. Four pages of the covers.html day: the desks cover, the News briefing, the Watching watch grid and the Long reads feature. Static, fictional. Not run through `check.mjs`. | current |
| `mixed.html`, `mixed-flatplan.html` | 6–7 | **Proposed.** The spread grammar: four A4 pairs and three phone pages from the live day (16 Nov 2026), every spread one dominant piece plus a cast in two or more sizes, sections as light departments with no divider pages. `mixed-flatplan.html` is the wall the pages were drawn from: stamp plans for the live, quiet, heavy and no-pictures corpus days. Real titles, sources, lengths and picture URLs; body copy is the source's own standfirst, one to three sentences. Dev-only captions name each spread's dominant and sizes; "as built now" shows a current-build spread for contrast. Static apart from paging; the judges' numbers live in the lane's shots. Not run through `check.mjs`. | current |
| `type-cover.html` | 11 | **Decided (owner, 22 Nov 2026): option C, the cover opens the lead, plus B's shape line; A is the fallback.** The type cover as a family (ADR-0088 amendment 10 §6, TASK-DK0457): three A4 covers for one fictional day with no strong picture — Wednesday 19 November 2026, sixty minutes for Dhruv, 12 sources, 4 desks, 9 features, 14 briefs, 42 more in the rundown. All three print the same lead and the same numbers, so the owner compares a grammar: (A) **Statement** — one headline at display size, the source's own deck as the standfirst, one designed field, an Inside plate, three small lines; (B) **Index** — the headline smaller, the day's shape stated from counts as a run of display type, the plate, a foot strap; (C) **Opening** — the cover prints the lead's own first paragraphs, so the cover is the first page of the story. Every cover carries an Inside plate: the best picture elsewhere in the edition with its desk and page. A type cover keeps paper and ink, never a green stock. One line under each page says what it says about the day and where it fails. Static, fictional, drawn placeholders. Not run through `check.mjs` (its attributes are for the paged procedure, not a single cover). |
| `picture-shapes.html` | 11 | **Proposed.** The plate fits the picture (TASK-DK0471, lane Shapes): seven A4 specimens and three phone pages, drawn placeholders, for the shapes the corpus actually has — a square with lettering at a column with the type running beside it; the same art whole on a tinted mat; a tall portrait with the body running round it; a 2.5:1 panorama as a full-bleed band; a photograph spending a 12%-an-axis crop budget and one spending none; a 104 px cell and a chart; and one full A4 page where a panorama, a lettered card and a portrait meet, with its phone linearisation. Each page states the shape, the frame and the crop it spent, and the crop budget is stated once in the bar: a photograph loses at most about 12% of either axis; lettered, chart and cover art is never cropped and stands whole on a mat; the picture's own shape chooses the frame, never randomness. The measured cause is in `harness-local/agent-workflow/evidence/shapes/report.md`: only the exhibit plate crops today. Static, fictional, drawn placeholders. Not run through `check.mjs` (its attributes are for the paged procedure, not a specimen sheet). | current |
| `back-more.html` | 11 | **Decided (owner, 22 Nov 2026): option B, story then desk. The full-text pages here are superseded: the back is a jump that resumes after the cut, with no opener page (ADR-0088 a10 §2).** The back of the edition and what More holds (ADR-0088 amendment 10 §2, TASK-DK0455): the front's 42 leftover items, from 12 sources and 4 desks, ordered three ways so the owner compares a grammar on the same material — (A) desk, then source, one page, one line a row; (B) story, then desk, two pages, six stories keep their headlines and their members under a desk label, the 27 items that stand alone follow as rows; (C) a ranked "also worth your time" of eight with their source's own deck, then the rest one line each, two pages. Then the back itself: the full-texts opener (nine articles, 84 min, pp. 13–30, each with the page its text starts on) and one text's first page, with its back-reference "from p. 4" and a plain two-column setting. Every row prints a title, a source and a length from one list, so no number or item differs between the options. One line under each option states its tradeoff. Static, fictional, no script. Not run through `check.mjs`. |
| `watching.html` | 11 | **Decided (owner, 22 Nov 2026): strip A or C chosen by the material; watch front A, hero 2:1; cap in the desk line (ADR-0088 a10 §6b.1).** The "Your shows" strip on the contents spread, in three grammars, and the watch front as a screening room (ADR-0088 amendment 10 §6b, §7, TASK-DK0465): (A) a row of portrait cover-art cards across the foot; (B) a 200 px column of cover art beside the contents list; (C) **my own** — one dominant plate whose top edge breaks the foot rule, with the other two shows as rows, so the episode that just aired is told apart. Plus the same episode as the cover's Inside plate. Then the watch front: (A) one hero still, a 2×3 grid and the two episodes, and (A) again on the 532 × 1151 phone frame; (B) grouped by creator, a channel strip each. Eight videos from five channels, one channel capped from four to three, so seven print and one is in More — the extent states what prints. Fictional Monday 24 November 2026, sixty minutes for Dhruv; drawn placeholders; no text in gold, because the owner finds gold on cream hard to read (measured: ink 13.99:1, sat labels 8.49:1, smallest meta 6.57:1). One line under each option states what it says and where it fails. Static, no script. Not run through `check.mjs` (its attributes are for the paged procedure, not for hand-set pages). Shots: `harness-local/review/shots/watching/` (`tools/shoot-watching.mjs`). |
| `palette.html` | 11 | **Decided (owner, 22 Nov 2026): A, two golds; Paper text gold #876223 (4.77:1).** The accent on cream: the Paper Look's `#e0b26a` sets small type on the inner sheet at 1.69:1 (AA asks 4.5:1). Three options in the same three page types — a desk front, the end page's numbers, the contents — on the Paper cover, the Paper sheet and the Daylight sheet: **A** two golds (`#8a6524` on the cream, the light gold stays on the cover, with a deeper step beside it), **B** ink labels with gold only at 24 px and over, **C** gold drawn and ink read (a gold head rule and desk square, every word in ink). Every colour is measured and the ratio printed under each option; `node harness-local/agent-workflow/tools/shoot-palette.mjs` re-measures what the browser paints. The engine side is `harness-local/agent-workflow/evidence/palette/proposal.md`. |
| `desk-signatures.html` | 11 | **Decided (owner, 23 Nov 2026): B; Daylight sand #e6d8b6 / alabaster #f9f6ef; rules carry tone (ADR-0088 a10 §6d).** Desk colour signatures (ADR-0088 a10 §6c, §6d; TASK-DK0467 step 1): a reader should know which desk they are in before reading a word, the way Monocle and the NYT Magazine do it, without the page becoming a dashboard. One fictional day — News briefing front, Watching front, Long reads front, contents — in both Looks and four options, 32 A4 pages from one set of markup, so an option is only a set of tokens: **0** today (one accent everywhere, every rule at full ink), **A** the signature on the head rule and the folio only, **B** A plus the desk's name and a marker on the contents, **C** B plus Watching always on a near-black cinema stock so the stills glow. Each desk owns a hue and a saturation and its lightness is the smallest step that clears 4.5:1 on the worst ground of its text class, so the token table is desk × Look × ground and News reuses the two golds the owner decided. Daylight is proposed two grounds here, a sand front `#e6d8b6` and an alabaster paper `#f9f6ef` (1.31:1 apart; it ships `stock == paper` today). Four rule tones replace today's single ink: dividers at 1.29–1.89:1 and head rules at 4.05–4.51:1, shown twice side by side. `node harness-local/agent-workflow/tools/shoot-signatures.mjs` shoots 2× lossless PNGs, probes geometry (overflow, clip, text overlap), prints the browser-computed contrast table and checks every painted colour against the token table embedded in the page as JSON (`<script type="application/json" id="desk-signatures-tokens">`, desk × Look × ground); the derivation is `harness-local/agent-workflow/evidence/signatures/`. Static apart from the option stamping; fictional words; not run through `check.mjs` (its attributes are for the paged procedure). |
| `bold-moves.html` | 12 | **Proposed (ADR-0088 amendment 11, DirectionPlan lane).** The four art-direction moves of amendment 10 §6e, drawn once each, plus the colophon: **A** a poster cover (the plate is the page, the lead's title at 72 px under the 88 px masthead, plate 1600 × 1067 at crop 0.47); **B** the day accent, the same opener page twice — the Look's own accent and the accent solved from the lead picture's colour (`#d9a24e` → `#826738` at 4.59:1 on the cream, kept at `#d9a24e` at 6.6:1 on the stock), both ratios printed; **C** a breathing page in both forms, one plate and one pull-quote, between two sections that each print 8 items or more; **D** a quote spread, an essay opening on its own 29-word quote at 40 px; **E** the colophon — today's sources, the sitting, one Tomorrow line from memory, and the moves the paper did and did not make. Every page at A4 794 × 1123 and on the phone at 390 × 844, in the Cover Look's tokens, with the rule each move must pass stated above it. `node harness-local/agent-workflow/tools/shoot-bold-moves.mjs` shoots 2× lossless PNGs into `harness-local/agent-workflow/evidence/direction/` and prints a geometry table per page (past-page, clip, over-folio). Fictional words; drawn placeholders; not run through `check.mjs`. |

## What the owner said

- Round 6, on `settings-v4.html` (16 November): the Library opens with search and quick filters
  as in v3; a length reads as minutes first and the cut's name is optional; arrival and desks
  sit side by side on a wide screen and stack on a phone, both compact; each desk shows what it
  looks like as a small drawing of its format, and a desk appears only when the paper has
  sources for it; a Listening desk joins the defaults; the source sheet is one row per paper.
  Recorded in plan §8.0.
- Round 1: "It's not supposed to be a webpage." Pages that the reader turns, and no airy
  gaps unless they feel intentional.
- Round 2, on `paged-feature.html`: likes the Weekend magazine and its back page of what
  did not fit. The display font is too skinny in places, some small text is too small, and
  whitespace is unused where it could have been curated.

- Round 3, on `magazine.html`: "I like this better", "it looks pretty neat", and the
  magazine "feels right for five minutes". Wants a choice of highlight colour and a print
  option without the colour highlights. The "To read" heading can be a little bigger. The
  deck under some back-page articles confused them as a reader. Recorded in design §12.6.

- Round 5, on `edition.html`: of the first build, the watching day's videos "feel
  randomly assorted", the no-pictures day's pages 5 and 6 are "sparse and oddly laid out
  in a way where it could confuse a reader", and "if there's empty space you can always
  fluff up an album cover … we make artistic statements with the space we have". After
  notices were arranged in pairs with an odd one large, and spare space went to pictures:
  "that's a lot better". The weekend and heavy days "look decent".

## The visual target

**`mixed.html` is the visual target** for the engine (21 November 2026, ADR-0088 amendment
10). It is the newest whole-day design: spreads with one dominant piece, desk fronts that
rank, the screening room, the More rundown and the end. `magazine.html` stays the house
style, `covers.html` the cover families, `settings-v5.html` the settings, and
`phone-reader.html` the phone. `edition.html` and `desks.html` are records of how the
procedure and the desks were found. A review compares a composed live day with `mixed.html`
spread by spread.

## Start here

To understand the product's page, open `edition.html` and switch between the seven
editions. Turn on "Show fit" to see what the procedure did on each page. Then read
`flow.js` from the top: its first comment states the model, and page kit §7 states the
rules in prose. `days.js` and `material.js` are the material. `specimens.*` and
`days.html` are kept only as the record of two models that failed.

## Known defects in `paged-feature.html`

Found by viewing the pages, after its own checks passed: "null" printed as a page number;
the cover and the contents disagree on a page number; a foot panel and the end line print
over the page footer on pages 3, 7 and 8; dates run past the right margin on page 8; empty
blocks beside the episode and video notices. The lesson is in the checker: measure empty
space anywhere on a page, test for overlapping text, and fix the expected numbers in the
check instead of reading them from the page.

## State of `magazine.html`

After five rounds (13 November 2026) the checker reports no failure, and the manager viewed
Weekend pages 1 to 8 and Morning tea pages 1 to 4, the colour options "From the lead" and
"None", and a printed PDF of the Weekend edition (8 sheets). The Morning tea PDF and the
swatches "Oxblood" and "Harbour" were not viewed.

Open points, for the owner to judge:

- The back-page rundown is set to a 520 px measure, so a strip on the right of that page
  is empty. The builder chose this because a full-width row has a wide gap in its middle.
- Weekend page 2 (contents) has a ragged right side.
- "Shortest" in the numbers panel wraps onto a second line.

The specification for these pages is `docs/archive/curated-edition-page-kit-2026-11.md`. It was written
from this file after the fact. It has not yet been tested by giving it to a builder who
has not seen the mockup.

## Rules for a new mockup

1. Read `docs/archive/curated-edition-page-kit-2026-11.md` first. It is the specification. Design §5.4 and §12 say why.
2. Fixed page frames of 794 × 1123 px, scaled to the screen. The document does not scroll.
3. Print the fixture's text unchanged. Write only short interface labels.
4. Run `check.mjs` and report its table. Then look at every page yourself.
5. Add a row to the table above.
