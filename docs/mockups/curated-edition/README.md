# Curated-edition mockups

Browser mockups for `docs/curated-edition-design.md`. They test a look and a page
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
| `magazine.html` | 3 | The magazine rebuilt from the page kit in design §12. Desktop only. | **current candidate**, awaiting the owner's review |
| `check.mjs` | 3 | The shared checker. `node check.mjs <file.html>`. It states the `data-` attributes it needs at the top. | current; passes on `magazine.html`, fails on `paged-feature.html` as it should |

## What the owner said

- Round 1: "It's not supposed to be a webpage." Pages that the reader turns, and no airy
  gaps unless they feel intentional.
- Round 2, on `paged-feature.html`: likes the Weekend magazine and its back page of what
  did not fit. The display font is too skinny in places, some small text is too small, and
  whitespace is unused where it could have been curated.

- Round 3, on `magazine.html`: "I like this better", "it looks pretty neat", and the
  magazine "feels right for five minutes". Wants a choice of highlight colour and a print
  option without the colour highlights. The "To read" heading can be a little bigger. The
  deck under some back-page articles confused them as a reader. Recorded in design §12.6.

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

The specification for these pages is `docs/curated-edition-page-kit.md`. It was written
from this file after the fact. It has not yet been tested by giving it to a builder who
has not seen the mockup.

## Rules for a new mockup

1. Read `docs/curated-edition-page-kit.md` first. It is the specification. Design §5.4 and §12 say why.
2. Fixed page frames of 794 × 1123 px, scaled to the screen. The document does not scroll.
3. Print the fixture's text unchanged. Write only short interface labels.
4. Run `check.mjs` and report its table. Then look at every page yourself.
5. Add a row to the table above.
