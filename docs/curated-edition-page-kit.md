# The curated edition: page kit specification

**Status:** draft specification, November 2026 (TASK-DK0363). It describes pages, not the
engine. Nothing here is implemented in the product.

**What this document is for.** A builder who has not seen the design conversation must be
able to draw a correct edition from this document, the fixture, and nothing else.
`docs/curated-edition-design.md` says *why*. This document says *what a page is*.

**The reference.** `docs/mockups/curated-edition/magazine.html` is the worked example.
Where the mockup and this document disagree, this document is right and the mockup has a
defect. `docs/mockups/curated-edition/check.mjs` tests a page against §9.

**Desktop only.** The phone page is not specified yet (§11).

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
| page head | The section name on the left (§3 "section"), one short label on the right, a rule under both. |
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
| masthead | about 84 px | display | the paper's name on the cover |
| lead title | 44–52 px | display | the lead on its opener |
| feature title | 30–36 px | display | any other feature's title |
| band title | 22–26 px | display | a title inside a band |
| section | 20 px | display | the section name in a page head |
| group | 18 px | display | a group name on the back page, "Also from …", "The numbers" |
| long-read body | 17 px | text | the body of a full article on its continuation pages |
| body | 15 px | text | all other body text, rundown titles |
| deck | 15–17 px italic | text | the source's deck, directly under its title |
| meta | 12.5 px | text | the credit line, the length, a date, a margin note |
| label | 11–12 px small capitals | text | secondary labels only |
| picture label | 10 px | text | the label and kind printed on a placeholder |

**The floor is 11 px.** Nothing a reader reads is smaller, except a picture label.
Hyphenation is off in a column narrower than 280 px. A heading is never the last thing in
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
| `Continued on page N`, `Continued from page N` | a body that runs across pages |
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

A block states what it **needs**. Use a block only for an item that has those things.
**Order** is the reading order of its parts, top to bottom. Do not change it.

### cover
- **Needs:** the lead's title. Its picture when it has one.
- **Order:** masthead; a line with the date, the preset's name and "For <reader>"; `The lead`; the lead's title; its credit line; its picture across the full content width at its stated aspect; a short list of the *other* features (title, length, page); the edition statement; the minutes.
- **Rules:** the lead appears once on the cover, never again in the list. The minutes are three numbers with labels: reading now, watching later, listening later; omit one that is zero. In a short edition with no contents page, the list holds every other feature. Printed on the edition's stock colour (§6). Space on the cover is spread evenly between these groups, never left as one gap.
- **With no picture:** the title is set larger and the list follows it.

### contents
- **Needs:** more than three features. A shorter edition has no contents page.
- **Order:** `In this edition`; one row for each feature in reading order: its number, title, deck when it has one, creator with the favourite mark, length, page; then `The rundown`, the count, the page, and the count for each group.
- **Rules:** every page number is computed from where the item is. Counts are computed from the rundown, never typed.

### opener
- **Needs:** a title and a body. For the lead and for any full article.
- **Order:** title; credit line; deck when it has one; picture when it has one; body in two columns, starting at least one line below the picture.
- **Beside the picture:** when the picture is narrower than the content, the margin notes sit in the space to its right.
- **Rules:** the lead's opener prints on the stock colour. The body runs to the foot of the page in both columns. If it continues, the last line is `Continued on page N`.

### continuation
- **Needs:** the rest of a body.
- **Order:** `Continued from page N`; the body in two columns at the long-read size; the source's quotes set as pull quotes inside the column, in their place in the text; at the end, nothing more than the last line of the text.
- **Rules:** every block of the body prints once, in order. A paragraph may break across a column or a page.

### short
- **Needs:** a whole article that fits in half a page.
- **Order:** a small label with the section and length; title; credit line; deck; then the picture beside the text or above it; the whole text in one column at the body size; then its margin notes.
- **Rules:** shares its page with a preview, a band or a pairing.

### preview
- **Needs:** a title and a body, for an article that the edition does not print in full.
- **Order:** title; credit line; deck when it has one; the opening paragraphs; `N min read. Continues in the reader view.`; then its margin notes.
- **Rules:** it ends at a paragraph break. It may be one paragraph longer or shorter to fit the page. It never ends at a heading. With no deck and no picture it is still a correct block: the title and the text carry it.

### notice
The native form of something that is not an article.

- **Episode. Needs:** series, title, episode number and total, creator, length. **Order:** picture at 2:3; the series name as a label; title; the *previously* block; the credit line with the date and the length; its margin note.
- **Video. Needs:** title, creator, length. **Order:** the still at 16:9, the full width of its cell; the creator as a label; title; the date and the length; its margin note.
- **Album. Needs:** title, creator, length, tracks. **Order:** title with its credit line beside it; the sleeve at 1:1; `Tracks` and the numbered track list in two columns; its margin note beside the tracks.
- **Rules:** a notice with no picture prints the same parts without one. A video's or album's description is never printed.

### band
- **Needs:** two or three notices of one kind.
- **Rules:** side by side, one in each column, tops aligned. A band never fills a page: it shares the page with a second band, a pairing, or another block. A single notice is not left alone beside empty space; give it a pairing or rundown lines of its group.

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
- **Needs:** every item that is not a feature and not a pairing line.
- **Order:** `The rundown` and `N more items` in the page head; then each group that has items: its name and `N items`; then one row for each item.
- **A row:** the title at the body size on the left; the creator in meta text directly under the title, at the left; the length or the date right-aligned on the title's line. Six pixels or more between its text and the rules above and below. No deck. No kind label.
- **Measure:** rows are set to about 520 px, not the full 646 px, so that a row has no wide gap between the creator and the length. Open: the owner has not judged the empty strip that this leaves.
- **Rules:** it is the back page. When a feature page has room, the rundown lines of that page's group may print there instead, under the group's heading, and then they do not repeat on the back page.

### end
- **Order:** a rule; `The end of the edition` on one line; `N features, N in the rundown.`; beside them, the numbers.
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

The percentages are proposals to be settled on the specimen pages. A picture always keeps
its aspect. The ideal size is the size its template gives it (§7.1).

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

## 7. The order of pages

**A long edition (Weekend):** cover; contents; the lead's opener; its continuation pages;
then the other features in reading order, grouped onto pages by what the reader does
(watch, read, listen), using bands, a preview with a short, and a single album; the back
page with the rundown and the end.

**A short edition (Morning tea):** cover, which carries the list of features; the lead's
opener as a preview; one page for the other feature with a pairing and the rundown lines
of its group; the back page.

### 7.1 The templates

A template is one page shape. The engine picks a template for each page from what the
page must carry, then fits it with the glue. These are the shapes to draw and approve
before the engine is built. Columns are the two columns of §2; "span" means both.

| template | carries | shape | chosen when |
|---|---|---|---|
| **cover, picture** | the lead | masthead; title; picture across the span; the list; statement; minutes | the lead's picture is landscape or square |
| **cover, portrait** | the lead | masthead across the span; picture in the left column for the full height; title, list, statement and minutes in the right column | the lead's picture is portrait, for example key art |
| **cover, type** | the lead | masthead; title at the largest size across the span; the source's deck when it has one; the list; statement; minutes | the lead has no usable picture |
| **contents** | the features | rows across the span; the rundown counts at the foot | more than three features |
| **opener, wide** | a full article or a preview | title, credit, deck across the span; picture across the span; text in two columns | a landscape picture |
| **opener, side** | the same | title, credit, deck across the span; picture at the top of the right column with the notes under it; text starts in the left column and continues under the picture | a portrait or square picture |
| **opener, type** | the same | title, credit, deck across the span; the first quote that the source wrote set large across the span when the text has one; text in two columns | no picture |
| **continuation** | the rest of a body | two columns; a picture from the body sits in its column at its place; the notes close the last column | a body that runs on |
| **read pair** | two reads | a preview across the span on top; a rule; a short with its picture beside the text below | one preview and one short |
| **read briefs** | three or four reads | previews of one or two paragraphs each, two to a row | several reads that are not the lead |
| **watch bands** | four notices | two bands, one above the other | two episodes and two videos, or four of one kind |
| **watch lead** | one to three notices | one notice large across the span with its picture grown; then a band or a pairing; then the group's rundown lines | fewer than four notices |
| **listen** | an album | title and credit; the sleeve grown to the span; tracks in two columns with the note beside them | an album is a feature |
| **listen mixed** | an album and other audio | the sleeve in the left column with tracks under it; other notices stacked in the right column | an album with singles or a podcast |
| **back, short** | up to twelve rundown rows | the groups in one column at the row measure; the end and the numbers at the foot | a short rundown |
| **back, long** | more than twelve rows | the groups in two columns; the end and the numbers across the span at the foot | a long rundown; continues on a second page past about forty rows |

Rules across templates:

- A page never uses the same template as the page before it, except a continuation.
- An opener or a cover is the only loud page in a spread.
- Every template has a text form: with no picture, the block prints its other parts and
  the glue closes the space.

One item is the lead. It takes the cover and the largest opener. The other features follow
the reading order that the edition states. The page count is whatever the material fills.
Do not add a page or pad a page to reach a number.

## 8. Space

- **Margin:** fixed (§2).
- **Breathing room:** allowed on the cover and on the lead's opener only, around the title
  and the picture, spread evenly. Never as a gap at the foot.
- **Hole:** any other empty rectangle larger than 160 × 120 px inside the content area. A
  defect.

**The fill ladder.** To close a hole, try these in order and stop at the first that works:

1. Change a picture's size, keeping its aspect.
2. Make a preview one paragraph longer or shorter.
3. Bring in rundown lines of the page's own group.
4. Place the feature's margin notes in the space.
5. Add a pairing.
6. Move an item to another page.

If none works, leave the page short and report it. Do not invent text. Do not stretch type
or spacing beyond §3.

## 9. Acceptance

**The checker must report no failure** (`node check.mjs <file>`). Its expected numbers are
fixed in the checker and are never read from the page under test.

| check | what it catches |
|---|---|
| scroll, frame | the document scrolls; something leaves the content area |
| overlap, touch, rule | two texts collide; two texts on a line are closer than 8 px; a text sits on a rule |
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

## 11. Not specified yet

- **The phone page.** An A4 frame scaled to a phone gives text of 5 to 8 px. The phone
  needs its own narrow frame with the same blocks and the same order.
- **Real pictures.** The fixture's pictures are soft placeholders. Real video thumbnails
  carry text and faces. The cover and the bands are not tested with them.
- **An opener with no picture and no deck** on a long article that prints in full.
- **A day with one item, and a day with sixty.**
- **Where the reader's four choices are set**, beyond the preset picker in the chrome.
