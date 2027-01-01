# The curated edition: page kit specification

**Status:** page kit specification, November 2026 (TASK-DK0363). It describes pages, not the
engine; the built engine and its current contract are `docs/composition-engine.md` and the
accepted ADR-0088 amendments. Where this specification and those contracts disagree, the ADR and
engine win.

**What this document is for.** A builder who has not seen the design conversation must be
able to draw a correct edition from this document, the fixture, and nothing else.
`docs/archive/curated-edition-design-2026-11.md` says *why*. This document says *what a page is*.

**The reference.** `docs/mockups/curated-edition/magazine.html` is the worked example.
Where the mockup and this document disagree, this document is right and the mockup has a
defect. `docs/mockups/curated-edition/check.mjs` tests a page against §9.

**Desktop only.** The phone page is not specified yet (§12).

## 1. What we are making

A personal magazine that the reader turns page by page. It must feel chosen for them: a
few things get room, everything else is listed at the back, and each choice can be
explained. It must be calm to read. It must never look like a website, a feed of cards, or
a dashboard.

Three rules decide most questions:

1. **Print only what the source wrote**, plus the fixed labels in §4. Never a summary, a
   caption, a teaser, or a comment.
2. **Every item appears exactly once** in an edition: as a feature, as a pairing line, or
   as a rundown line.
3. **Space is placed or it is a defect.** A reader must never wonder whether a gap is a
   mistake.

## 2. The page

| part | value |
|---|---|
| frame | 794 × 1123 px (A4 at 96 dpi). Fixed. Content never makes it grow. |
| content area | 646 px wide, 74 px from the left and right edges. |
| columns | Two columns of 306 px with a 34 px gap. A block may span both. |
| page head | The section name on the left (§3 "section") and a rule under it. No label on the right while the only candidate is a length the page already prints *(owner, 16 November: print a fact once)*. |
| page foot | The paper's name on the left, the page number in the centre, the preset's name on the right. Nothing else may enter this band. |
| on screen | The frame is scaled by one transform so that a whole page is visible. Two pages side by side on a wide screen. The document never scrolls. |
| turning | Previous and next controls, the arrow keys, and a position ("3–4 of 8"). |
| chrome | Outside the pages only: the paper's name, the preset picker, the colour picker, the turn controls. It looks like a reading application, not a site header. |

A page is print. Inside a page there is no button, pill, accordion, fold, hover card,
tooltip or scroll area. A title that opens the reader view looks like a title.

## 3. Type

Two faces. The display face has normal width and numerals that cannot be misread
(the mockup uses Fraunces at weight 600). The text face is a book serif (Newsreader).
Sizes are at page scale.

| role | size | face | used for |
|---|---|---|---|
| masthead | about 96 px | display | the paper's name on the cover |
| lead title | 44–52 px | display | the lead on its opener |
| feature title | 30–36 px | display | any other feature's title |
| band title | 22–26 px | display | a title inside a band |
| section | 20 px | display | the section name in a page head |
| group | 18 px | display | a group name on the back page, "Also from …", "The numbers" |
| long-read body | 17 px | text | the body of a full article on its continuation pages |
| body | 15 px | text | all other body text, rundown titles |
| deck | 15–17 px italic | text | the source's deck, directly under its title |
| meta | 12.5 to 13.5 px | text | the credit line, the length, a date, a margin note |
| label | 11–12 px small capitals | text | secondary labels only |
| picture label | 10 px | text | the label and kind printed on a placeholder |

**The floor is 11 px.** Nothing a reader reads is smaller, except a picture label.
Hyphenation is off everywhere; a line breaks at a space or after a hard hyphen
(implementation plan §2.1). A heading is never the last thing in
a column: it moves to the next column or page with the paragraph that follows it.

## 4. The words the paper may write

The paper writes these labels and no others. Everything else on a page is the fixture's
text, unchanged.

| label | where |
|---|---|
| `To read`, `To watch`, `To listen`, `Coming up` | section names and back-page groups |
| `The rundown`, `N more items`, `N items` | the back page and the contents |
| `In this edition` | the contents |
| `The lead` | above the lead's title on the cover |
| `N min read`, `N min to watch`, `N min to listen` | an item's stated length |
| `Episode N of M` | an episode |
| `Part N printed <date>` | an episode's place in the series (§5 "previously") |
| `Out today`, `Yesterday`, a weekday, a date | the fixture's `when`, as given. Never a countdown. |
| `The rundown, continued` | a rundown that runs onto another page |
| `N min read. Continues in the reader view.` | the end of a preview |
| `Also from <creator>`, `Also out today` | a pairing |
| `Set by: your favourites`, `Set by: catch up or read`, `Set by: your sitting`, `Set by: preview or full` | under a reason, for the controls Favourites, Lean, Time, Articles |
| `The end of the edition`, `N features, N in the rundown.` | the end |
| `The numbers`, `Longest`, `Shortest`, `In all` | the numbers panel |
| `sample` | on an item marked `synthetic` |
| the favourite mark `✦` | after a creator in `favourites`, wherever the name prints |

The edition statement counts features and the items besides them. It does not say how
many lines the rundown has, because a pairing moves an item out of the rundown.

The edition statement, the reason sentences and every title, deck, body, quote, creator
and track name come from the fixture.

## 5. Blocks

**§7 decides where a block goes and how wide it is.** This section says what each block
holds and in what order. Where an entry below speaks of a page or a column count and §7
says otherwise, §7 is right.

A block states what it **needs**. Use a block only for an item that has those things.
**Order** is the reading order of its parts, top to bottom. Do not change it.

### cover
- **Needs:** the lead's title. Its picture when it has one.
- **Order:** masthead; a line with the date, the preset's name and "For <reader>"; `The lead`; the lead's title; its credit line; its picture across the full content width at its stated aspect; a short list of the *other* features (title, length, page); the edition statement; the minutes.
- **Rules:** the lead appears once on the cover, never again in the list. The minutes are three numbers with labels: reading now, watching later, listening later; omit one that is zero. Printed on the edition's stock colour (§6). Space on the cover is spread evenly between these groups, never left as one gap.
- **The list's length:** an edition with a contents page lists at most four of the other features, then one line, `All N features with their pages, page 2`, where N is every feature in the edition. A short edition with no contents page lists every other feature and prints no such line. `edition.html`'s `coverPage` does this, and `baseline.mjs` reads page 1 the same way: four lines on Weekend, Reading, Watching, Heavy and Nopix, one on Morning and Quiet.
- **The owner decided this on 15 November:** the cover prints `All N features with their pages, page 2` whenever the edition has a contents page, whether or not it had room for every feature in the list. The reader finds the rest of the edition the same way on every edition that has one. Reading, with five features and all four of the others listed, prints the line. Morning and Quiet have three features and no contents page, so they print none. The engine's test is the contents page's own rule, `len(plan.features) > style.pages.contents.min_features`.
- **With no picture:** the title is set larger and the list follows it.

### contents
- **Needs:** more than three features. A shorter edition has no contents page.
- **Order:** `In this edition`; one row for each feature in reading order: its number, title, deck when it has one, creator with the favourite mark, length, page; then `The rundown`, the count, the page, and the count for each group.
- **Rules:** every page number is computed from where the item is. Counts are computed from the rundown, never typed.
- **When the rows do not fit one page** *(16 November, measured on a real day with eleven features)*: try, in this order, the full rows; tight rows (no deck); two columns of rows; then more pages, each after the first headed `In this edition, continued`. Choose the page count first, then share the rows evenly: six and five, never eleven and an index alone. Each step records itself on the page as a fit record.

### opener
- **Needs:** a title and a body. For the lead and for any full article.
- **Order:** title; credit line; deck when it has one; picture when it has one; body in two columns, starting at least one line below the picture.
- **Beside the picture:** when the picture is narrower than the content, the margin notes sit in the space to its right.
- **Rules:** the lead's opener prints on the stock colour. The body runs to the foot of the page in both columns. If it continues, it continues on the next page with no jump line *(owner, 16 November: a magazine reads straight on; jump lines are a newspaper's)*.

### continuation
- **Needs:** the rest of a body.
- **Order:** the body in two columns (no `Continued from` line: the page before it is the start) at the long-read size; **at most `quotes_displayed` of the story's own quotations set large inside the column, and the rest read in the measure** (owner, 14 December 2026: two, unless the paper's `rules.json` says otherwise); at the end, nothing more than the last line of the text.
- **Rules:** every block of the body prints once, in order. A paragraph may break across a column or a page. A quotation set inline is the author's words at the body size, under a paragraph's gap, with no rule: the cap chooses a treatment, never a wording.

### short
- **Needs:** a whole article that fits in half a page.
- **Order:** a small label with the section and length; title; credit line; deck; then the picture beside the text or above it; the whole text in one column at the body size; then its margin notes.
- **Rules:** it is set in one column of a mixed stream (§7.2). Its picture goes above the title at the column width; a portrait picture goes beside the title.

### preview
- **Needs:** a title and a body, for an article that the edition does not print in full.
- **Order:** title; credit line; deck when it has one; the opening paragraphs; `N min read. Continues in the reader view.`; then its margin notes.
- **Rules:** it ends at a paragraph break. It may be one paragraph longer or shorter to fit the page. It never ends at a heading. With no deck and no picture it is still a correct block: the title and the text carry it.

### notice
The native form of something that is not an article.

- **Episode. Needs:** series, title, episode number and total, creator, length. **Order:** picture at 2:3, beside the words in a pair; the series name as a label; title; the *previously* block; the credit line with the date and the length; its margin notes.
- **Video. Needs:** title, creator, length. **Order:** the still at 16:9, the width of its column; title; the credit line with the date and the length; its margin notes.
- **Album. Needs:** title, creator, length, tracks. **Order:** the sleeve at 1:1 in the left; in the right: title, credit line, the numbered tracks in one column, its margin notes.
- **Rules:** a notice with no picture prints the same parts without one. A video's or album's description is never printed. §7.4 decides whether a notice is one of a pair or a feature notice.

### band
- **Needs:** two or three notices of one kind.
- **Rules:** this is the `notices` section of §7.2: two notices of one shape, one in each column, tops level. A single notice is never left beside an empty column: it becomes a feature notice (§7.4).

### pairing
- **Needs:** a feature, and another item that is not a feature and has the same creator (`Also from <creator>`) or the same kind and the same day (`Also out today`).
- **Order:** the heading; then one line for each paired item: title, kind, length.
- **Rules:** it prints *after* the whole feature it belongs to, including that feature's picture and notes, never between the feature's parts. A paired item leaves the rundown.

### previously
- **Needs:** an episode with a continuity reason.
- **Order:** a row of small marks, one for each episode of the series, filled up to this one; `Episode N of M`; on the next line, `Part N printed <date>` from the reason's values.

### margin note
- **Needs:** a feature's reasons.
- **Order:** the note's number; the reason sentence from the fixture with its values filled in; `Set by: …` in small italic.
- **Rules:** one note for each reason. A note prints with its own feature only. Notes are numbered 1 to N through the edition in page order. A note sits in a side space or after the item. It never sits between a title, a deck, a picture and the text they belong to. The cover has none.

### rundown
- **Needs:** every eligible residual item not placed in the body (including a promoted gap band), one individually distinguishable, openable row per item. The Coming up items print in the end panel, not here. Residual membership and promotion ownership are [ADR-0101 amendment 01](../adr/0101-amendment-01-every-eligible-item-keeps-one-home.md)’s; this block owns the drawing.
- **Order:** `The rundown` and `N more items` in the page head; then each group that has items: its name and `N items`; then one row for each item. A source heading groups rows and never replaces them with a count.
- **A row:** the title at the body size on the left; the creator in meta text directly under the title, at the left; the length or the date right-aligned on the title's line. Six pixels or more between its text and the rules above and below. No deck. No kind label.
- **A row, as built:** the title alone on the first line; the creator at the left and the length at the right on the second. A title then never breaks after every word.
- **Title constraints:** a row title takes at most `more.row.title_max_lines` (4 lines); a longer title prints the fitting words with an ellipsis (`fitted.ellipsis`, colophon TITLES CUT) and the row still prints. Same-series episodes/versions carry a visible discriminator from supported facts; titles are never collapsed.
- **Measure:** one column, 306 px. The rows run in two level columns.
- **Rules:** it follows the last feature and does not start a page. When a feature page falls short, the rundown rows of that page's group start there (§7.5 step 4) and do not repeat. The count in its head is the count of rows still to print. A continuation page states the continued head `The rundown, continued`; continuation rows are explicit labelled pointers, not second homes or extra selections.

### end
- **Order:** on the stock colour: `The end of the edition` on one line; `N features, N in the rundown.`; the numbers; then `Coming up` and its rows (title, creator, date).
- **Height and form:** the rest of the last page, in one of three forms (§7.6).
- **the numbers:** the heading, then three lines: `Longest: <title>, N min`; `Shortest: <title>, N min`; `In all: N to read, N to watch, N to listen, N coming up`. All computed from the whole pool. No adjective and no comment.

## 5a. Pictures can stretch

A picture is the main thing that changes size to make a page fit. How far depends on what
it is. **(owner: an article's picture may go up or down by a set share; a sleeve, key art
or a video still is more flexible and may be sized up much more)**

| picture | may shrink to | may grow to | notes |
|---|---|---|---|
| an article's picture | 85% of its ideal size | 115% | It serves the text. It never pushes the text off its own opener. |
| key art (2:3) | 60% | 160%, up to the full height of the content area | May carry a page. |
| a sleeve (1:1) | 60% | 160%, up to the full content width | May carry a page. |
| a video still (16:9) | 60% | 160%, up to the full content width | May carry a band or a page head. |

A picture always keeps its aspect and never passes the foot of the page. As built:

- **In a column** (an article's picture, a video still in a pair): the column width. It
  does not change size.
- **In a head:** it starts at a set width and grows into spare space up to the limit
  above. The lead's picture starts at 352 px when wide, 290 when square and 230 when tall,
  and stops at 430. A feature notice's picture or a sleeve starts at 306, 230 and 200, and
  stops at 400.
- **Beside the words in a pair:** 104 px wide, plus or minus a quarter.

The percentages are still proposals: the owner has seen them work, not ruled on them.

## 6. Colour

An edition has one colour, carried by two values: the **stock** (the fill of the cover and
the lead's opener) and the **accent** (small marks: labels, note numbers, the favourite
mark, the series marks). Paper and ink are the neutrals. Pictures keep their own colours.

| option | stock and accent |
|---|---|
| House | deep green and ochre. The default. |
| From the lead | taken from the lead's picture, darkened until the paper-coloured text on it has a contrast of 4.5 to 1 or more |
| a named swatch | fixed pairs that the reader can choose |
| None | no stock and no accent: white paper, black ink |

Text on the stock, and the accent on paper, must reach 4.5 to 1 wherever the text is
smaller than 18 px. **Print always uses None**, one page on each A4 sheet, with no chrome.

## 7. How an edition fills its pages

**This section describes what `docs/mockups/curated-edition/flow.js` does.** That file is
the reference: one procedure, about 670 lines, that lays out seven very different editions
with no hand placement and names no item. Where this text and that file disagree, the file
is right and this text has a fault. Open `edition.html` to see the result.

Two earlier models failed, and the reasons matter (§10, 17 to 19). One fixed template for
each page left most pages half empty, because a fixed shape fits only the material it was
drawn for. Full-width strips stacked down the page did the same, because most strips could
not break. The model that works is the oldest one in print:

**A page is two columns. Everything is poured into them, and text breaks between any two
lines.** A page can then fall short only where a box that cannot break does not fit, and
there are few of those.

### 7.1 The grid

- **Two columns** of 306 px with a 34 px gutter, inside the 646 px content width.
- **The line** is 24 px. The flow area under the running head is 912 px: 38 lines.
- **Spacing has four values and no others:** 6, 12, 24 and 48 px.
  - 6 under a heading in a body. 12 between paragraphs, and between the parts of a block.
  - 24 above a heading, under a head that spans, and above a group name.
  - 24, a rule, then 24 between two sections, and between two features in one column.
  - 48 above the lead's title.

### 7.2 Sections, heads and streams

An edition is a list of **sections** in the reading order. A section has two parts, and
either may be absent:

- a **head**: one box across both columns that cannot break. Exception: if a lead head
  still exceeds a fresh page at the frame's minimum type size, continue its measured text
  lines and remaining parts on the next page. Keep their order and every word; do not put
  the body ahead of them;
- a **stream**: a list of column items.

The stream fills the first column to the foot of the page, then the second, then the first
column of the next page. Where a stream ends, **its two columns are made level**, and the
next section starts under them after a rule.

| section | its head | its stream |
|---|---|---|
| **lead** | the lead's title at the largest size, credit and deck; under them its picture with its notes beside it. 48 px above the title. | the lead's body, then its pairing |
| **article** (printed in full, six minutes or more) | title, credit, deck | its picture at the column width, its body, its notes, its pairing |
| **feature notice** | one notice: its picture large in the left, its words and notes in the right | none |
| **notices** | two notices of the same shape side by side, tops level | none |
| **album** | the sleeve large in the left; title, credit, tracks and notes in the right | none |
| **mixed** | none | short articles and previews one after another, a rule between them |
| **rundown** | `The rundown` and the count. Not printed when the section starts a page, because the running head says it. | each group's name with its count, then its rows |
| **end** | the end panel (§7.6) | none |

The cover and the contents are whole pages, as in §5. The lead's section starts a page,
and that page is on the stock colour. Nothing else starts a page by rule.

### 7.3 Column items

| item | height | may a column end after it? |
|---|---|---|
| a text line | 24 | yes, but never leaving one line of a paragraph alone at a foot or at a top |
| a heading in a body | 24 or 48 | no: it keeps the two lines after it |
| a quote | measured | yes. **A quote that does not fit waits for the top of the next column and the text runs on.** Only `quotes_displayed` of a story's quotations (two on the house paper) take this row as a display quote: the rest print as body lines (§7.3a). |
| a picture | the column width at its own aspect | yes |
| a feature's title block in a mixed stream (picture, title, credit, deck) | measured | no: it keeps the first two lines of its text |
| a note | measured | yes. The last two lines of a feature and its notes stay on one page. The notes may open the second column beside those lines; they never open a page alone. |
| a pairing | measured | yes |
| a group name in the rundown | 36 | no: it keeps two rows |

### 7.3a How many of a story's quotations print large

The owner ruled on 14 December 2026: **a reader sees at most two quotations set large on a story's
page.** A quote-dense testimony can carry eleven; set large, each one fragments a column, and the
page 26 of `day-2026-12-01` that started this rule left 363 px of a page empty beside two of them.

- **The number is data.** `QUOTE_DISPLAY_SHOWN` (2) is the one statement of it; the style's row
  `quotes_displayed` carries the paper's own answer, and the editor falls back to the constant when
  it cuts without a style. Change the row and the paper changes.
- **The editor decides, per story.** `editor.quotes.quote_display` picks the first `quotes_displayed`
  quote blocks in reading order, and states `art.quotes_displayed` with
  `{quotes_displayed, quotes}` (and `pull_slot` when one of them is the pull quote standing where
  the author set it). The decision travels on `Feature.quotes`.
- **The pull quote keeps a slot.** A 12-36 word quotation is the pull quote where it stands (owner
  decision 23), so it takes one of the two and the last non-pull block gives way: the page shows two,
  never three.
- **The rest prints inline.** The same words, the body's block, a paragraph's gap, no rule, no
  attribution the source did not state.
- **How to check it.** `critic.rules.membership.quotes` fails a page that shows more than
  `Style.quotes_displayed` for one story (`quotes.over_cap`, naming the count and the cap), and
  `scripts/edition_reel/pages.py --day <day> --frame a4` counts the display quotes on every page of a
  composed reel. A style whose `quote-block` prints no rule is invisible to the rule: the plan then
  carries no mark of the treatment.
| a rundown row | 60, or 84 when the title takes two lines | yes |
| a gap or a rule | 6 to 48 | it is dropped at the top and at the foot of a column |

**The builder sets the lines.** A paragraph is measured at the column width and cut into
its lines, breaking at spaces and after hard hyphens. Each line is then one item. The
browser never re-breaks them. This is the work that moves to the server, and it is the one
part that needs real font metrics (implementation plan §9).

### 7.4 Curating the notices

Poured into columns as they come, notices of different shapes look thrown together. **(owner:
"randomly assorted"; then, of this rule: "a lot better")** So notices are arranged before
they are placed:

1. Take the notices that follow each other in the reading order and have the same picture
   shape: tall or square, wide, or no picture.
2. **If the run has an odd number, the first is a feature notice:** one notice across both
   columns with its picture large. This is the page's statement.
3. **The rest go in pairs**, side by side with level tops.
4. **An album is always a block of its own:** the sleeve large, the tracks beside it. It
   never breaks across pages.

Short articles and previews are not arranged this way. They have text, and text is what
fills a column.

### 7.5 When a page falls short

Each move is recorded for the page (`window.FIT_REPORT`, and "Show fit" in the reader).

| step | move | limit |
|---|---|---|
| 1 | Share the remainder of a column between its gaps. | 6 px a gap, 24 px a rule |
| 2 | **Grow the picture in a head on this page:** the lead's picture, a feature notice's picture, a sleeve. Spare space is spent on a picture first. **(owner: "fluff up an album cover … make artistic statements with the space we have")** | §5a |
| 3 | Set the whole edition's pictures a step larger or smaller, and its previews a paragraph longer or shorter. Five settings are tried and the one with the least empty space is kept; the smallest change wins a tie. | §5a; a preview keeps one paragraph and ends before its first heading |
| 4 | Start the rundown rows of this page's group here, under the group's name, in two level columns. Those rows leave the back. | only before the rundown itself has started |
| 5 | Leave the rest **at the foot, in one piece**, and record it. | one sixth of the page (152 px) |

A section whose head fits but whose first lines do not is moved whole to the next page,
head and rule together. A rule is never left over nothing.

### 7.6 The end panel

The edition closes on its stock colour, as it opened. The end panel holds the end line,
the counts, the numbers and the Coming up rows. It takes **whatever is left of the last
page**, so the last page is never short. It has three forms:

| room under the last row | form |
|---|---|
| less than the stacked form needs | **band:** two columns, the end line and the numbers in the left, Coming up in the right |
| enough for the stacked form | **stack:** its parts one under another, spread over the height |
| enough for the paper's name as well | **back:** the parts at the top, and the paper's name, the date and the edition's name at the foot, at larger sizes |

The last section is laid out with room kept for the band. If even the band does not fit,
the panel takes a page of its own in the back form, on the stock colour: a back cover.

### 7.7 Rhythm

- The cover, the lead's page and a back cover are on the stock colour. No other page is.
- A feature notice is the one large picture in its run. Two do not follow each other
  unless the shapes change.
- A feature that is not the lead never takes a page by picture alone: a feature notice's
  picture stops at 400 px wide.

## 8. Space

- **Margin:** fixed (§2).
- **Spacing:** the four values of §7.1. Step 1 of §7.5 may add a few pixels to a gap; that
  is the only exception.
- **Breathing room:** the 48 px above the lead's title, and the cover's even spacing
  between its groups. Nowhere else.
- **Slack at the foot:** lawful up to one sixth of a page, in one piece, recorded. Never
  on the last page.
- **Hole:** any other empty rectangle larger than 160 × 120 px inside the content area. A
  defect. §11 lists the holes the reference still has.

Never close a space by inventing text, by stretching type, or by using a spacing value
that is not in the scale.

## 9. Acceptance

**The checker must report no failure** (`node check.mjs <file>`). It computes what it
expects from the material files, never from the page under test. The reference does not
yet pass it: §11 lists why.

| check | what it catches |
|---|---|
| scroll, frame | the document scrolls; something leaves the content area |
| overlap, touch, rule | two texts collide; two texts on a line are closer than 8 px; a text sits on a rule |
| slack, balance, fit, special | a page more than one sixth short; uneven cells; a fit record that disagrees with the page; a procedure that names an item (see §11 for their state) |
| hole, air | a leftover gap; a gap excused as deliberate on a page that may not have one |
| type | text under the floor |
| junk | `null`, `undefined`, raw markup or an attribute name printed as text |
| features, once, refs | the wrong features; an item missing or printed twice; a page number that is wrong |
| whole | a full article that does not print every block once, in order |
| reasons | a reason beside the wrong item |
| orphan | a heading at the foot of a column |
| leadrepeat, dup | the lead listed twice on the cover; a name printed twice |
| numbers | a computed fact that is wrong |
| colour, picfill | colour left under None; a picture narrower than its cell |

**Then look at every page of every preset.** The checker cannot see these, and each one
has happened:

- Does each picture read as belonging to its own item? Is anything printed between an
  item's title and its picture that belongs to another item?
- Does each item read in the order of §5?
- Is any fact printed twice on one spread?
- Is every label one of §4, in words a reader knows?
- Does each list line up on one left edge and one right edge?
- Would a reader think any gap is a mistake?

A builder's report says which pages it looked at. "The checker passes" is not a claim that
the pages are right.

## 10. Mistakes already made

Each of these passed a builder's own checks. Do not repeat them.

1. A scrolling web page with cards and pills, when the edition is pages.
2. A check that read its expected count from the page that it tested.
3. A gap measured only at the foot of a column, which missed empty blocks beside small items.
4. A panel pinned to the foot of a page, which hid a hole above it and then printed over the footer.
5. A condensed display face in which "11" read as "ll".
6. Labels and credits at 8 to 9 px.
7. `null` printed as a page number. A page number on the cover that differed from the contents.
8. One item's reasons printed beside another item.
9. A source's deck printed under a rundown line with nothing to show what it was.
10. Setting names (`LEAN`, `FAVOURITES`) used as headings.
11. Margin notes placed between an article's deck and its text.
12. A pairing line placed between a feature's notes and its picture, so the picture seemed to belong to the paired item.
13. Raw markup printed in a page head.
14. A computed fact that was wrong and the same in both presets.
15. Text set in columns so narrow that words broke.
16. A fix that corrected the listed defect and broke the block beside it. After any change, check the whole page and its neighbour again.
17. One fixed template for each page. On hard material 63 of 90 pages had large holes. A
    fixed shape fits only the material it was drawn for.
18. Full-width strips stacked down the page, with a seven-step ladder to close the gaps.
    Two builds could not make it fill, because most strips could not break.
19. Leaving body text to the browser's column layout. It breaks only between paragraphs,
    so one column ran up to 110 px longer. The builder must set the lines.
20. A rundown set in four narrow columns, so that titles broke after every word.
21. Notices poured into the columns in the order they came. Portrait cards, stills and
    text-only cards landed wherever they fell, and the page looked unedited (§7.4).
22. A quote that did not fit, left at a column foot with a hole above it. It waits for the
    next column and the text runs on.
23. A rule left at the foot of a page over nothing, when the section under it moved on.
24. An end panel alone on a page with its parts spread over the whole height and nothing
    between them. It needs the back form (§7.6).
25. A builder that judged its pages from its own measurements and looked at none of them.

## 11. What the reference still gets wrong

`flow.js` is good enough to build from and is not finished. These are the first tasks for
the engine, in the order the owner would notice them. The checker's count on
`edition.html` was 16 failures on 15 November 2026; `magazine.html` passes.

**Where the engine differs from the reference on purpose** *(owner, 16 November)*: the
lead's picture appears once on a spread. When the cover shows it, the lead's opener prints
the item's second picture, or none. The reference repeats it, so heavy and watching run one
page shorter than the reference. Do not restore the repeat to reach page parity.

1. **A column that ends early beside a full one.** When the next box does not fit, a
   column stops short and its neighbour does not. This is most of the checker's `hole`
   failures (twelve pages). The fix is a rule for the foot of a column: grow a picture in
   it, or move a later small item up.
2. **Beside a tall feature picture, the words stop early.** The right column of a feature
   notice is short when the picture is tall (the `balance` failures). Cap the picture at
   the height of its words plus a set amount, or put the pairing and the next notes there.
3. **A feature notice with no picture** is a title and a note across the page. It needs a
   text form with presence: a larger title, or its deck.
4. **A two-line tail.** An article's last two lines and its notes can open a page as a thin
   strip. Pull one more paragraph over with them.
5. **A quiet day's back cover is sparse.** Two features do not give it much to print.
6. **The cover has a text on a rule** (`rule`), and a credit line that wraps is read as two
   texts touching (`touch`, a false alarm in the checker).
7. **The fit record is off by 4 to 9 px** on three pages (`fit`).
8. **A group that continues on the next page** does not repeat its name.
9. *(Closed 16 November: the owner removed jump lines; neither line prints.)*
10. **The count on the contents page** is every item outside the features; the count in the
   rundown's head is the rows still to print. They differ when rows start early.

The checker's `scale` check reads nothing on this page structure and its pass means
nothing. `slack` and `balance` were written for the strip model and need rewriting for
columns.

## 12. Not specified yet


- **The phone page.** An A4 frame scaled to a phone gives text of 5 to 8 px. The phone
  needs its own narrow frame with the same blocks and the same order.
- **Real pictures.** The fixture's pictures are soft placeholders. Real video thumbnails
  carry text and faces. The cover and the bands are not tested with them.
- **An opener with no picture and no deck** on a long article that prints in full.
- **A day with one item, and a day with sixty.**
- **Where the reader's four choices are set**, beyond the preset picker in the chrome.
