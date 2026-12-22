---
governs: backend/app/curated/critic/art/ backend/app/curated/contracts/art.py backend/app/curated/contracts/type_ground.py
verified: 2026-12-22
---

# Art direction: one paper, many voices

**TL;DR:** the one direction every paper follows: §1 the house hand and where each material's
voice enters, §2–§6 type, colour, numerals, movement, picture size and page structure, and
§10–§12 the artist's process and how this becomes the engine. The art is free; type and
furniture are strict.

| | |
|---|---|
| **Status** | Proposed, 30 November 2026. Approved by the owner on 30 November 2026: all of it. §1 is strict for type and furniture; the art is free. |
| **Source of truth for** | What makes every page of an edition the same paper, and what lets each page be different. The measurable checks for both. |
| **Builds on** | `curated-edition-design.md` §13 and §15 (the spread grammar), `curated-edition-page-kit.md` §3, §6, §7.7, ADR-0107 (one token sheet is the house style). |

The Daily Tea prints the news, a cinema and a catalogue in one edition. Without one direction
these become three products stapled together. This file states the one direction. A page that
breaks a rule here is not the paper, however good it looks alone.

## 1. The house hand and the material's voice

Every page has two layers.

- **The house hand is constant.** The grid and its margins, the baseline, the type pair and its
  scale, the rule weight, the running head, the folio, the caption style and the reason marks.
  The house hand never changes with the material. It lives only in the token sheet (ADR-0107).
- **The material's voice is variable.** The shape family, the picture's scale and crop, the
  stock (paper or dark), and the colour. The material chooses these from its measured facts, and
  each choice states its reason.

Two tests follow, and both are measured, not judged:

1. **The ghost test.** Remove every picture and every word. The skeleton that remains (margins,
   baseline, running head, folio) is the same on every page that prints a running head, in every
   section, on the paper stock and on the dark stock. Tolerance: zero. A page may instead state
   that it prints no thin head — a back room (the contents, More) or a whole sheet the style names
   in `beat.sheet_sections` (a rest, a desk's cinema or its wall) — and the test reads that
   statement rather than charging the page: §4's opener rule is what a page states, not what a
   reader assumes. The test reads type and furniture only: a picture may bleed, crop and cross
   anything, and a poster's title still sits on the grid line nearest the art's quiet region. A
   grid is what makes a bold crop look intended.
2. **The cover test.** Remove the house hand. No two pages in the edition have the same
   composition. This is "no page feels reused" (§13), measured as the shape fingerprint.

The house hand gives the cohesion. The material gives the variety. Neither borrows the other's
job: a section never invents a margin, and a page never repeats a composition to look
consistent.

## 2. The picture lends its colour; the type keeps its own

The paper has no decorative colour. Every colour on a page that is not the house ink or the
house stock comes from one of two places:

- **a picture on that page**, from its measured palette (the koma field, the scrim, the tint of
  a poster page, the numeral's fill);
- **the section's own colour** (§13, per-section colour), used as an accent only.

The type keeps the house ink, or the paper colour on dark stock. A title on art takes the scrim
from that art's palette, and one page uses one type treatment for all its bands (§13, "Type on
art").

Type on art is always readable: text reaches 4.5 to 1 against the pixels under every glyph, and
display type 3 to 1. White type on a white sky is an error, whatever the page looks like at a
glance. The engine chooses among the moves poster artists use, in this order, by the measured
ground under the run:

1. **Negative space.** The title sits in the art's quiet region (the film poster and the
   Criterion cover).
2. **Behind the figure.** The title or numeral sits between the sky and the subject (the
   magazine cover over its masthead).
3. **A colour block.** A solid band from the art's palette carries the title (the Swiss poster and
   the Japanese theatre bill).
4. **A palette scrim.** A gradient from the art's dark tone darkens the ground behind the type and
   avoids the subject (key art).
5. **Duotone.** The art is printed in two of its own tones and the type takes a third (the jazz
   record sleeve).
6. **Fitted ink.** The ink is chosen from the local ground, the last resort.

One page uses one move for all its titles (§13, "Type on art").

*Check (colour lineage):* `lineage.untraceable` — every fill on a composed page traces to a picture
palette on the same page, a section token or a house token. A colour with no lineage is an error.
The readable run is the other half: `legible.below_floor` measures every glyph run on the ground
actually under it, 4.5 to 1 for text and 3 to 1 at display size.

## 3. One signature: the numeral

The paper has one signature device: **the numeral as image**. A large numeral in the display
face, filled with the art of the thing it counts, its foot crossed by the subject. It was born on
the anime poster (the episode number). It belongs wherever a number *is* the story:

- the episode of tonight's show;
- the day of a continuing story ("Day 3" of a thread);
- a finale's last episode, on the black page;
- the date on the cover of a Sunday magazine.

It is rationed: at most one per spread, and never where the number is only a count. A signature
used everywhere is a pattern; used once a spread it is a voice.

*Check:* `numeral.over_ration` (at most 1 per spread) and `numeral.unstated` (a numeral prints
with no fact it counts).

## 4. The edition is in movements

An edition reads like a piece of music in movements, not a feed with pages.

| Movement | Tempo | Stock | Character |
|---|---|---|---|
| Cover | the overture | stock colour | one lead, one picture or the type alone |
| News | allegro | paper | dense, the shape family chooses by the material |
| The main article | adagio | paper | long reading, one opener, the column figure |
| Watching | the cinema | dark | the poster, the koma wall, the filmstrip, the programme |
| More | the coda | paper | the catalogue, quiet |
| A finale (when one exists) | the rest | black | one still, one number |

Rules:

- A dark-stock run is one movement. It does not interleave with paper pages. This replaces the
  page kit §7.7 rule that only the cover, the lead and the back cover take stock.
- Density alternates: no two consecutive spreads have the same density class (dense, open,
  picture-led).
- Each movement opens on a page that states it: the section flag on the first page, a thin
  running head after (§13, masthead on the cover only).

*Check:* `movements.stock_breaks` (a page of a movement on another ground) and
`movements.interrupted` (another movement's page inside the run); `rhythm.density_alternates`
still measures the pacing.

## 5. Every picture earns its size

The picture's scale is set by what it can bear, not by the space it is given:

- **Measured sharpness and pixels set the ceiling.** A picture never prints larger than its
  pixels hold at print density.
- **Kind sets the role** (ADR-0094 amendment 02). An avatar or a logo never leads. A title card
  is framed as an object and never sits beside its own headline. A video still with text baked
  in is cropped to its clean part or framed as an object.
- **The subject sets the crop.** The measured subject stays whole; the crop never cuts it at an
  edge.
- **The best picture for the box is chosen, not taken.** A show or story can offer several
  pictures (a cover, a banner, a still). The engine scores each against the box: is the subject
  whole inside the crop, is there a quiet region for the type, do the pixels hold the size. The best
  fit wins, and across days a near tie varies the choice. A crop that cuts the figure at an edge and
  keeps the background is refused.
- **Nothing hides the subject.** A scrim or a vignette avoids the measured subject. It darkens the
  sky behind the type, never the figure.
- **Full bleed is earned.** Only a picture that passes the poster floor bleeds. A picture that
  does not earn its size steps down to a column figure, then to a small mark, then to type.
- **A contact sheet keeps its row floor.** A row the page would squeeze below `WallSpec.row_floor_share` (default 0.62) of its wanted height does not print as postage stamps; its frames go to the band at the foot, with their captions. The row floor is separate from `size_floor`, which bounds the shortest screen against the tallest.

## 6. The page is a structure

Space is the paper's first material. The model is `mockups/curated-edition/mixed.html`.

- **One dominant per spread**, and everything else in two smaller sizes (§15 of the design).
- **A strict grid with hairline rules.** Columns end on one baseline. A list of previews is a
  numbered column: the title on the left, the section and the minutes at the right, a hairline
  between rows.
- **Air is designed or it is waste.** White space is allowed only where the shape states it (the
  cover's breath under its list). A column that stops short, a band of empty paper at a page foot
  or a picture floating in a field is an error, not air.
- **The eye has one path.** Each page has one entry point (the dominant), then a reading order the
  grid makes plain.

*Check:* `ma.unplanned` (one empty region over its share of the page, on a page that declares no
air) and `dominant.split` (two pieces at one size, so no entry point); the column foot baseline.

## 7. Borrowed forms

The paper borrows from every art form, not from newspapers alone. A borrowing is used when it fits
the material, and it is named in the shape's reason so a reader can see the idea.

| Art form | What we borrow | Where it lives |
|---|---|---|
| Cinema | the title card, the letterbox, the opening and closing credits, the intermission | the Watching run, the finale page, the billing block |
| Manga | the koma panel, the gutter as timing, the panel that breaks its frame, vertical type | the koma wall, the native title |
| Music | movements, tempo, rest, the record sleeve | the order of the edition, density, duotone |
| Photography | the photo essay, the contact sheet, the decisive moment, the caption | News picture runs, the filmstrip, the choice of the still |
| The gallery | the hung print with a wall label, the white cube, one work per wall | a picture page that earns it; the caption as a label |
| Architecture | the grid, proportion, the rhythm of a facade | the house hand, the spread's proportions |
| Japanese aesthetics | ma (designed emptiness), restraint, the seasonal motif | designed air; Sunday's seasonal cover |
| Cartography and timetables | the legend, the railway timetable, the route | the programme strip, the calendar, a continuing story's route |
| Theatre | the playbill, the cast list, the act break | the contents, the section flag, the movement's opener |
| Print ephemera | the stamp series, the ticket, the collage strip | numbered threads, the time a show aired, a type strip on art |
| Science and reference | the figure and its legend, the plate, the index | the column figure, the More catalogue |

A study explores a borrowing first; a borrowing the paper keeps becomes a shape, a block or a
style row, so every section may use it.

## 8. Frames, type, mood, voice and the author (owner, 1 December 2026)

- **Frames.** Each frame is composed natively, never shrunk from another. When A4 and the phone pull
  against each other, A4 wins the tie, and the phone must still pass the bar on its own. Later, the
  reader's context (the frame, the time they have) may become a fact the composition reads.
- **Type is diverse.** The house hand keeps one type pair for the running head, the folio, captions
  and body text. A movement may bring its own display faces for titles, numerals and credits (a
  condensed face for the cinema's billing block, for example). Every face is open-licence and is a
  style row of that movement.
- **The day has a mood.** The engine measures the day: the tone of the lead, the density, the events
  (a premiere, a grave story). It sets a mood row for saturation, density and how playful the moves
  may be. A grave news day goes quiet; a premiere night gets louder. The mood is stated as a reason.
- **The paper has a short voice.** The paper may write short lines of its own: an editor's line on the
  cover, a section's opener, why the order is as it is. Each line is a `words.json` template filled
  by measured facts. It never states a claim about the content that the facts do not hold.
- **The author's work is respected.** Cropping, enlarging, tinting and masking are the paper's
  tools. Generating pixels (removing baked-in text, extending a background) is possible but held in
  tension with the work's purpose and its author's intent. It is never used on journalism, never
  changes a subject or its meaning, always keeps the original, and is always stated in the
  picture's facts. Each such use is decided per kind of picture in a later ADR.
- **Inspiration is plural.** No single publication is the model. The paper borrows from many art
  forms (§7), and each study names what it borrows.

### What the poster study proved (1 December 2026)

The poster study (one poster, diptych, triptych, five, nine, twelve, premiere, finale) set these rules:

- **A title fits.** A title fits its cell by size, by wrapping or by the cell's weight. It never ends in an ellipsis.
- **A still obeys the subject rule.** A banner printed as a still shows its subject whole. A crop that keeps only legs
  or a corner is refused.
- **A veil covers only the type's band.** A wall cell keeps its art's light. Only the band under the name is darkened.
- **One native title per page.** The vertical Japanese title is a signature, like the numeral.
- **The stock comes from the art.** The page's dark ground is the art's darkest palette tone, mixed toward night, and
  it keeps 12:1 against the paper colour. An accent colour that carries type has a lightness of at least 0.32.
- **A move is legal on its real type.** Whether a move (§2) makes type readable depends on the type's size and the
  measured ground under it, so the judge tests the move on the real run.

## 9. The picture is material, not a rectangle (owner, 1 December 2026)

A picture is not only placed. It is cut, layered, cropped and toned so that a page becomes one art
piece. The owner chose this direction after a comp that made one 460 px anime cover into a manga
page: the figure broke out of its panel, the numeral sat behind her, the native title ran the full
height of the page as its spine, and one cover gave four camera shots. Each move below is a general
building block, so every desk can use it. Each move is stated in the shape's reason.

| Move | What it does | What it needs |
|---|---|---|
| Break-out | The figure leaves its frame and overlaps the gutter, the headline or the next panel. | the subject mask |
| Type in depth | A title or numeral stands behind the figure and in front of the art. | the subject mask, layer order |
| Camera shots | One picture gives an establishing shot, a close-up, an insert and a profile. Each crop is chosen from the subject mask and the picture's detail, and keeps a subject whole. | subject boxes, print capacity |
| Contour wrap | Text columns follow the outline of a cut-out figure. | the subject mask, the pour |
| Tone | Screentone, duotone or a one-colour world for a spread, drawn from the art's own palette. | the palette facts |
| Loupe | A circle enlarges one detail of a picture and states why that detail matters. | a stated pick |
| Strip and slant | Banners cut into strips and slanted bands, so many works share one page (study r7). | banners, print capacity |
| Art as fill | A numeral or a title is filled with the art itself. | the type as a clip |

**Be scrappy with sources.** Use every work of art a source offers: covers, banners, stills, key
visuals, thumbnails, the pictures inside an article. A source that offers more art at no cost is
asked for it (ADR-0110). Soft pixels may be used as texture (tone, a background, a slant), never as
a sharp close-up that they cannot hold.

**Dynamic and diverse.** The material chooses the move. Two days with different art get different
pages. A layout is curated to its source: a manga's page speaks manga, a film's page speaks cinema,
a photograph speaks photography. The house hand (the folio, the running head, the body type) stays.

**News is a calm reading experience.** The text is the spine. A picture in an article prints where its
author placed it, sized by its role: a picture that a paragraph points at takes the column; a strong
photograph at a natural break may take both columns as a pause; a minor picture may sit small in the
margin with its caption. A pull quote comes from the story's own words and stands at a break, and a story shows at most two of its own quotations large: the ruled band is the page's voice, and a page that shouts three of them has stopped speaking and started quoting (owner, 14 December 2026; [page kit](curated-edition-page-kit.md#73a-how-many-of-a-storys-quotations-print-large) owns the number). The rest of the author's quotations are read in the measure. A
figure prints only a number the story states, at most one per spread, and only when that number is the story's point; the text already carries the other numbers. A pull quote stands inside the article's own flow, as magazines set it: in the column, or across the columns at a break. A story may be visualized once, as one figure at the moment it happens (a timeline across the columns when time is the story), so the figure adds immersion and does not repeat the text beside it. No page keeps an empty margin rail. A long read is not set at the highest density the page allows: it uses one measure per page (one or two columns, each 45 to 65 characters, so the page width is used) and generous leading, and its details give the article depth, so the read is remembered. Cohesion comes from one structure: the measure never changes on a page; every detail (a modest pull quote, a chapter plate) stands between paragraphs, after the paragraph it belongs to, never inside one; all details share one treatment (a ruled band); and the page has two widths only, the reading column and the page frame. Boldness lives in the opener (a hero picture, or a
type-led opener when no picture is strong) and in at most one chapter plate at a section break. The
opener may bring a picture forward from later in the article for immersion, and its reason says so.
A page of all an article's photographs is not a reading page: the photo essay and the contact sheet
are for stories that are told in pictures, and they keep the author's order.
A reading page carries only its own article. Another story's card, row or preview does not share
it, because it reads like an advertisement and breaks the read. When an article ends part-way down a
page, the article first closes with its own furniture (the end mark, the source, why it is here).
The space below it is then offered to the article's own material (an unused picture, its pull quote)
and to one spotlight band of stories that did not make the paper's pages (items that would otherwise
only be listed in More, from any desk), set as `mockups/curated-edition/mixed.html` sets its
"Also today" rows: a hairline rule, a kicker from `words.json` that says these are from More, and
for each story its headline, a blurb of two or three lines from its own standfirst or description,
and its source and minutes. The band is a small family of candidate forms (ADR-0114), not one rule,
and the material chooses among them and states why: rows in type only, compact like More itself; a
spotlight and rows, as the Long reads page of `mixed.html` sets it (one story with its own clean
picture, headline, byline and blurb, then rows with a one-line excerpt), which an imageless page earns
for variety; and short briefs side by side when the space is wide and low. A band carries at most one
picture, only one that passes the crop rules (no picture whose words are its subject), and
neighbouring bands do not repeat a form. The band is rationed, like the numeral, because a crowded or
frequent band reads like advertising: it prints only where a large space would otherwise be empty
(the article's own material and designed air come first for a small space), a few times an edition at
most, never on two neighbouring spreads, and the spotlight form at most once an edition. It never
looks like an advertisement: no box, no tint, no call to action, the paper's own type and rules.
The ration and its limits are style rows. The band
is structured, never a filler: it prints only on a read's last page, at most once per read, only below
the end mark; a story without a real blurb cannot join it; its height has a ceiling; a story it
spotlights leaves the More list; and two bands in one edition do not repeat a story. Among More's
stories the editor's rank chooses, and a story close to the read's topic wins a near tie. Its limits are style rows. When nothing fits, the space is designed air and says why
(owner, 2 December 2026).

**Generated pixels** stay under §8: the moves above cut, layer, crop and tone the author's pixels.
They do not invent pixels.

## 10. How we design: the artist's process

The paper is designed the way an artist works, not the way a ticket is closed.

1. **References first.** Before a new page type, collect a board of references from many art forms
   (§7) and name what each one teaches.
2. **Thumbnails, many.** Make at least twelve rough compositions on the real material. Explore
   widely; do not refine.
3. **Choose three, finish one.** Take three thumbnails to full size on the real day. Finish the
   strongest one. Keep the others as evidence.
4. **An outside eye.** A separate critic looks at the pages at 100 % and answers one question first:
   "Does this page stop you?" The checks of §12 come after.
5. **Then the engine.** The finished page names the building blocks that it needed. The engine
   builds those blocks, not the page. A brief to a builder states the IDEA ("the figure escapes the
   frame; her eyes outrank the numeral"), never only coordinates.

A page that passes every check and does not stop the reader is NOT PRINT.

## 11. The bar

A magazine art director would publish the page unchanged: one curated piece, every picture
earns its size, no space wasted, the reader wants to read it, and the page surprises. A Watching
page can hang on a wall. The checks above are necessary, not enough: the owner marks each page
PRINT or NOT, and that mark wins.

## 12. How this becomes the engine

| Direction | Where it lives | Its check |
|---|---|---|
| The house hand | the token sheet only (ADR-0107) | `ghost` (`critic/art/ghost.py`) |
| The material's voice | shape families as style rows, chosen by facts | cover test, reasons |
| Colour lineage | palettes as picture facts; section tokens | `lineage` (`critic/art/lineage.py`) |
| The readable run | the one sampler, `contracts/type_ground.py` | `legible` (`critic/art/legible.py`) |
| The signature numeral | one building block | `numeral` (`critic/art/ration.py`) |
| Movements | the edition plan's order and stock per section | `movements` (`critic/art/movements.py`), `rhythm.density_alternates` |
| Picture earns its size | picture facts and kind; per-kind floors; fit scoring across candidates | the picture floor rows, `stills`, `hidden` (`critic/art/subject.py`) |
| The page is a structure | shape regions on the one grid | `ma` (`critic/art/ma.py`), `dominant`, column foot |
| The picture lends its accent | two tones per picture and one accent resolver (ADR-0113) | `accent.*` reasons, the folio states the source |
| A treatment is earned | treatments as style rows over picture facts (ADR-0113) | the chosen treatment's reason |
| Pages differ | a shape signature per page (ADR-0113) | `rhythm.repeat` |
| A night chooses its form | candidate forms per count band (ADR-0114) | `form.chosen`, `form.needs_unmet`, `form.recent` |
| A crop is a shot | the shot list a picture offers (ADR-0116) | `crop.subject`, `crop.subject_untrusted`, `crop.fit_whole`, `art.picture.whole_fit` (built: SC1, SC1b; the shot list itself is SH1) |
| The edition holds | one check of the whole edition, last (ADR-0117, accepted — the check is unbuilt: `flow/invariants.py` is absent) | only `edition.folio_mismatch` exists (`flow/folios.py`); proposed: `edition.item_twice`, `edition.reading_page_foreign`, `edition.picture_missing`, `edition.dead_page`, `edition.glyph_overlap`, `edition.word_cut` (the typesetter's word cut is `fit.word_wider_than_measure`, `typeset/lines.py`) |

Every built check above is one rule in the module its row names, run by the critic (the flow,
for `edition.folio_mismatch`) and stated as a structured reason. Its limits are style rows
(`contracts/art.py`, `styles/magazine/art.json`) and each rule states a severity, so a finding
reports before a later ruling decides whether it refuses (ADR-0088 amendment 32).

A new section inherits the house hand for free and states only its voice. That is what makes the
paper extensible without losing its look.

## 13. The quality rubric: eight axes, 0-5

§10 asks the first question -- "does this page stop you?" -- and §11 states the bar. A list of
defects answers neither, so the quality a page is judged on is stated here as eight reviewable
axes with 0-5 anchors. The anchors are analytic: 0 and 5 are the poles, 1-4 interpolate, and
each line describes what the reader sees, not what the composer did. A judge -- a person or a
blind model, never the composer's own reasons -- marks the printed page at 100 %. The machine
readings below are pointers to the modules that own them, never a second home for their values.

| # | axis | 0 | 2 | 5 | what the machine reads today |
|---:|---|---|---|---|---|
| 1 | **Truth & completeness** (`truth_completeness`) | a number, page, item or reason contradicts the ledger or edition (once twice, wrong folio, wrong count, cut contradicts editor) | one soft disagreement (a reason misplaced, a label it does not own) | every item once in order; every number names its quantity and agrees; every reason belongs to its item | measured -- the structural rules (`critic/rules/`) and their report (`critic/report.py`); sentences in `styles/magazine/words.json` |
| 2 | **Fit-to-story** (`fit_to_story`) | a shopping list or a thin item leads; the significant story is buried in a row | the lead is defensible but the second story is mis-sized | the lead is the day's most consequential story and the page's size and position prove it; the runner-up is clearly second | partial -- the lead facts (`critic/checks.py`); "consequential" is the editor's and owner's (`editor/taste_score.py`, `verdicts.json`) |
| 3 | **Hierarchy & entry** (`hierarchy_entry`) | two entry points (contested entry, two equal stills) or a flat cast of equals; no entry | one entry, but a rival title or still competes, or the cast is one size | one unmistakable entry, nothing contests it, supporting cast in at least two sizes, the eye knows where to go in 0.5 s | largely -- the rhythm reader (`critic/rhythm.py`); the correctness of the hierarchy is human (`critic.axis_score`) |
| 4 | **Legibility & comfort** (`legibility_comfort`) | unreadable type (below floor), contrast below floor, a heading orphaned, words breaking | readable flatness: text at the floor, cramped measure, few orphans | every run clears its floor with margin, measure, leading and paragraph colour are comfortable, no orphan, no touch, texture even | partly -- type floor, contrast and art legibility (`critic/rules/text.py`, `critic/contrast.py`, `critic/art/legible.py`); the printed measure is stated by `critic.measure_off` (`critic/rules/measure.py::measure_off`, range in `styles/magazine/tokens.json`); leading and paragraph colour are not measured yet |
| 5 | **Balance & use of space** (`balance_space`) | overflow (a box outside the frame, past the foot), a hole, slack past the limit | a hole or air that reads as accidental, columns uneven at the foot | ink balanced around the page's centre, air planned (not leftover), every column ends cleanly | largely -- space, fill, grid, air and off-page readers (`critic/rules/space.py`, `critic/fill.py`, `critic/grid.py`, `critic/art/ma.py`, `critic/art/off_page.py`); whether the air is composed is human |
| 6 | **Variety & rhythm across the paper** (`variety_rhythm`) | the same shape or signature repeated; flat pacing (never a peak, or three) | one repeated spread or one dominant signature; pacing almost flat | alternating loud and quiet, distinct shapes, at most two peaks, no adjacent peak, every spread has its own move | partly -- neighbour repeat and the sequence reader (`critic/rules/rhythm_variety.py`, `critic/sequence.py`); the cross-issue distance is stated by `critic.variety_distance` (`critic/variety.py`) |
| 7 | **Restraint & the house hand** (`restraint_house_hand`) | the signature everywhere (numeral, native title or dominant over-rationed), untraceable colour, decoration | a signature or a colour used once too often | one numeral a spread, one native title a page, one dominant a page, every fill traced to the palette, no decoration it cannot justify, no more of a story's quotes printed large than the cap | largely -- the art rules (`critic/art/`) and membership rules (`critic/rules/membership.py`); restraint across a whole paper is only partly read |
| 8 | **Surprise & the picture's fit** (`surprise_picture_fit`) | passes every rule and is inert; a picture irrelevant to its story | it does its job, nothing is remembered | it stops the reader; the page surprises; the picture is the one that belongs to that story and shows its subject whole | none -- out of reach of the rules (§10-11); the honest measure is a blind panel on this axis alone (`probes/pairwise.py`) |

### What is machine-measurable now, and what needs a human or a judge

| measurement | status | where the reading lives | reason code |
|---|---|---|---|
| truth, counts, folios, cuts, reasons, quotes, minutes | measured | structural rules (`critic/rules/`) | the rules' own codes (`critic.rule_of` names the rule) |
| hierarchy, cast, fill, grid, air, contrast, lineage, ghost, rationing, movement | measured | `critic/rhythm.py`, `critic/fill.py`, `critic/grid.py`, `critic/contrast.py`, `critic/art/` | the rules' own codes |
| measure (characters per line) | stated now, never charged | `critic/rules/measure.py::measure_off`; range in `styles/magazine/tokens.json` | `critic.measure_off` (params `cpl`, `floor`, `ceil`, `column_px`) |
| variety distance against the previous issue | stated now, never charged | `critic/variety.py`; carried by `critic/readings.py` into `critic/report.py` | `critic.variety_distance` (params `distance`, `parts`) |
| paragraph badness and typographic colour | not measured yet | plan line boxes and type metrics (`contracts/page_plan.py`, `contracts/type_spec.py`) | considered, not built (`critic.paragraph_badness`, `critic.typographic_colour`) |
| hierarchy correctness (entry is the editor's lead) | partly | `critic/checks.py` lead facts beside `critic/rhythm.py` entry | considered, not built (`critic.hierarchy_match`) |
| picture-to-story semantic fit | not measurable from facts | blind person or model judge, never derived | `critic.axis_score` on `surprise_picture_fit` |
| surprise / "does this page stop you" | not measurable from facts | blind pairwise panel (`probes/pairwise.py`) | `critic.axis_score` on `surprise_picture_fit`; the pairwise record |
| lead is the day's consequential story | not measurable from facts | editor reasons and the owner's verdicts | `critic.axis_score` on `fit_to_story`; owner marks (`editor/taste_score.py`) |

### Recording a score, and the guard that is not an objective

- **`critic.axis_score`** is a structured reason: `{kind: critic, code: critic.axis_score,
  params: {axis, score, source}}`. The axis is one of the eight keys above, the score is a number
  from 0 to 5, and the source is `human`, `vlm` or `owner` (`critic/readings.py` validates all
  three). The report carries these under `stated`; each code has its sentence in
  `styles/magazine/words.json`.
- **Stated means never charged.** `critic.measure_off`, `critic.variety_distance` and
  `critic.axis_score` are stated readings: they appear in `Report.stated`, never in
  `Report.findings`, and never move `critic.badness`. Nothing new enters the walk's rank
  (`flow/candidate_walk.py::rank`), and `PROVISIONAL_WEIGHTS` stays what it is.
- **`critic.badness_floor`** is a guard, not an objective. `flow/compose_settle.py::settle_winner`
  refuses a settling candidate whose badness exceeds the style's `fit.badness_floor`; the
  incumbent is kept and the refusal is stated as `critic.badness_floor` with `{badness, floor}`.
  The floor is style data and is unset until `critic-calibration-1` states the number, so the
  guard is inert until then. The walk's rank tuple has no badness key and never reads this
  guard.
- **The calibration tool** is `probes/pairwise.py`: blind counterbalanced pairs, Bradley-Terry
  ratings with intervals, Cohen's kappa and Krippendorff's alpha, rank correlation against
  badness and each walk key, and per-rule predictiveness, proved on fixture data in
  `tests/test_curated_pairwise.py`. The calibration run itself is `critic-calibration-1`.
- The 0-2 checklist in `probes/editors_read.py` is the editor's defect read, not this rubric; it
  stays where it is. Known false alarms and blindness are owned by
  `docs/curated-edition-page-kit.md` §11 and `docs/curated-edition-design.md` §15.
