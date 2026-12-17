# The curated edition: a fresh design, part one

**Status:** proposal, November 2026 (TASK-DK0363). Not a contract, not an ADR, and not
implemented. It records a design conversation with the owner.

**This design starts again on purpose.** The owner asked for a new direction that is not
derived from the earlier composition designs. It does not cite them and does not reuse
their vocabulary. The hard invariants in `AGENTS.md` still apply. An accepted ADR stays in
force until a new ADR replaces it.

**Part one** covers the feel, the shape of an edition, the reader's choices, and how the
engine selects. **Part two**, the look and the layout, is drafted in §12 (the page kit),
§14 (desks) and §15 (the spread grammar). `docs/adr/0088-amendment-10-the-edited-paper.md`
(accepted 1 December 2026; §1 minutes ownership superseded by amendment 12) states the edited-paper rules: one ledger for every number, the front and the
back, scored breaks, stories, form, covers and desk fronts. Where this file and the
amendment disagree, the amendment wins.

Each decision below is marked **(owner)** when the owner said it, and **(proposed)** when
the writer suggested it and the owner has not objected. A proposed item is open to change.

## 1. Intent

The Daily Tea is a magazine that curates itself for one reader. It gathers what the reader
follows (video, anime, music, newsletters, feeds) and makes an edition that the reader
wants to open, enjoys reading, and wants to read more of. **(owner)**

Clean layout and a cohesive whole are central to that. **(owner)**

The engine is procedural. It does not call a language model or any other external
decision service. A decision model can replace one part later (§7.3). **(owner)**

## 2. What "curated" feels like

Curated is the feeling that a judgement was made and that the reader can see it.

| it is not | because |
|---|---|
| sorted | everything is there in order, and nobody chose |
| personalised | something chose, but invisibly, and it never ends |
| designed | it looks good, but it would look the same with other contents |

Six signals produce the feeling. **(proposed; the owner agreed in conversation)**

1. **Emphasis.** A few things get much more room than the others.
2. **An end.** The edition is finite. The reader can finish it.
3. **Adjacency.** Two things next to each other read better together than apart.
4. **A stated shape for today.** The edition says what kind of day it is, from counts.
5. **Memory.** The edition knows what earlier editions showed.
6. **A reason on request.** The reader can ask why a thing is featured and get a true answer.

Three things a magazine does that make a reader read more: **(proposed; agreed)**

- **Tempo.** Fast at the front, slow in the middle, fast at the back, with a small ritual
  at the end.
- **Three reading depths.** Every spread offers something at five seconds (title, picture),
  at one minute (deck, caption, quote, number), and at twenty minutes (the text).
- **Recurring formats.** A format is a small named feature that returns in every edition.
  Its container is fixed and its contents change.

## 3. Goals, non-goals, anti-goals

**Goals**

- The reader never misses an item, and still gets an edition with a point of view.
- The reader sets the size of the sitting, from five minutes to a long weekend read.
  **(owner)**
- A long article does not become a wall of text. **(owner)**
- A good edition without touching a setting.
- Each automated choice has a structured reason `{kind, code, params}`.
- A new source fits the engine without a change to the engine.

**Non-goals for part one**

- The visual system: grid, type, colour, and the layout kit. That is part two.
- A learned or model-based selector.
- New sources. Spotify is not built.

**Anti-goals: the design fails if any of these is true**

- The edition prints words that the source did not write. This includes a summary, a
  headline, a caption, and a claimed connection between two items.
- The edition hides an item with no way for the reader to find it.
- The reader must configure the paper before it is good.
- The edition or its settings feel like work: too much to read, or too much to set up.
  **(owner)**
- Every page is expressive in the same way.

## 4. Constraints

- **No invented text.** A preview is a cut of the source's own text at a paragraph break.
- **The engine cannot edit.** A magazine cuts text to fit a layout. Here the layout must
  fit the material.
- **Material is uneven.** Anime art and album sleeves are designed objects. Video
  thumbnails are often adverts with text on them. Many articles have no picture.
  An item with no picture is normal material, and the engine works with it. **(owner)**
- **Stored editions do not change.** A new cut of the same day is a new edition.

## 5. The shape of an edition

### 5.1 Two layers

Every edition has both layers. **(proposed; agreed)**

- **The rundown.** Every item that came in, one line each, grouped, and easy to scan.
  Each line opens its item. Nothing is absent from the rundown.
- **The features.** The few items that the engine gives room to.

Curation is therefore emphasis, not exclusion. The engine can be bold about the features
because the rundown keeps the reader safe. A short edition is a rundown with one feature.
A long edition is the same rundown with many features.

**The rundown must not overwhelm.** In a short sitting it is compact: one line for each
item, grouped, on one page where it fits. How a long rundown stays light on pages (§5.4)
is open. **(proposed)**

The rundown also serves the reader who is drawn by a title. The engine cannot judge
whether a title is interesting. The reader can, in seconds, if the titles are clear and
close together.

### 5.2 Time is the budget

The engine prices each item in minutes. Today no item states a reading time, and a video
states its length only in some cases (§11). An article's time can be counted from its
body. This pricing is new work. The reader's sitting is a number of minutes. The features must fit it.
**(proposed; agreed)**

The edition states its own size from counts, for example: "A five-minute edition. One
feature. 29 more in the rundown."

### 5.3 Formats

A format declares the material that it needs. An item that has that material can print in
that format. The engine chooses by what the item carries, not by which source sent it.
A new source either fits an existing format or brings a new one.

The list of formats belongs to part two, because a format is mostly a layout.

### 5.4 The edition is pages, not a web page

The edition is a set of pages that the reader turns, as the product's reader shows today.
It must not feel like a website. A scrolling page takes away the feel of a personal
newspaper. **(owner)**

Empty space on a page is a defect unless it is made to feel intentional. **(owner)**

What follows from that: **(proposed)**

- **A page is a fixed frame.** The engine composes each page to fill its frame.
- **The sitting is a number of pages.** A short edition is two or three pages. A long
  edition is many. The reader sees the size before they start.
- **Tempo is page turns.** Fast pages hold several things. A slow page holds one.
- **Two things stretch so that a page fills without invented text.** A preview can end at
  any paragraph break, so it can be longer or shorter. Rundown lines can run into the
  space that a feature leaves, as briefs do in a newspaper. A full article and a picture
  have less give.
- **Web habits are out.** No fold with "and N more", no disclosure panel inside a page.
  The rundown is a page, or part of one. The reasons for the features print together in a
  small panel about how the edition was made, or open from a quiet mark.
- **The reader view is the one place that scrolls.** It is where a full article opens from
  a preview.

The first mockups (`docs/mockups/curated-edition/quiet.html`, `vivid.html`) are scrolling
web pages. They test a look, and they are wrong about this.

## 6. The reader's choices

Four choices, each independent of the others. **(proposed; agreed)**

| choice | values | one-sentence explanation |
|---|---|---|
| **Time** | minutes, shown as short / medium / long | How long you plan to sit with this edition. |
| **Lean** | catch up / read | Whether you want more rundown or more features. |
| **Articles** | preview / auto / full | How much of an article prints in the edition. |
| **Medium** | screen / print | Where you will read it. |

A fifth, optional choice: **favourites**. These are the creators and the series that the
reader is most excited by. A new item from a favourite is featured first. **(owner: this is
what they reach for first)**

**Presets** are named values of the four choices. A reader picks a preset and can ignore
the choices under it. **(proposed; agreed)**

| preset | time | lean | articles | medium |
|---|---|---|---|---|
| Morning tea | short | catch up | preview | screen |
| Weekend | long | read | auto | screen |
| Print | long | read | full | print |

**Mood.** The owner's choice of what to read changes with the day's mood. The engine does
not guess a mood. The reader picks a preset at the start of a sitting, and the engine makes
a new cut of the same material. **(proposed)**

### 6.1 Casual and power readers

The owner's concern: the paper must not feel overwhelming or need much setup, and a casual
reader and a power reader want different amounts of control. **(owner)**

The control is in four levels. Each level gives a good paper. No level needs the one
below it. **(proposed)**

| level | what the reader does | who it is for |
|---|---|---|
| 0 | Nothing. They add sources and get an edition from the default preset. | everyone, on day one |
| 1 | Picks a preset at the top of the edition, in one tap. | the casual reader |
| 2 | Changes one of the four choices. | the reader with a preference |
| 3 | Edits a preset, saves their own, and manages favourites as a list. | the power reader |

Rules that keep it light: **(proposed)**

- **No setup step.** Adding a source is the only thing a new reader must do. The paper
  asks no questions before the first edition.
- **Controls live in the paper.** The preset picker is on the edition. A favourite is
  marked on a creator's name where it prints. A reader does not need a settings page for
  levels 0 to 2.
- **A reason leads to its control.** When the reader asks why a thing is featured, the
  answer names the choice that would change it. The reader learns the controls by reading.
- **Four choices is the limit.** A new choice replaces an old one or needs the owner's
  approval. Thresholds and point values are never reader settings.
- **Level 3 is out of the way.** It is reachable, and a casual reader never sees it by
  accident.

### 6.2 Article modes

- **Preview.** The title, the source's own deck when it has one, the opening paragraphs up
  to a paragraph break, and the time that remains ("12 minutes more"). The title opens the
  full article in the reader view. **(owner)**
- **Full.** The whole article prints. **(owner: some readers want this)** It prints in the
  back of the edition, and the front keeps a fitted preview that points to it (ADR-0088
  amendment 10 §2, accepted 1 December 2026; this replaces "there is no preview").
- **Auto.** The engine prints the article in full when it *sits well*, and as a preview
  when it does not. **(owner)**

**"Sits well" is measured, not judged.** An article sits well when both are true:
**(proposed)**

1. Its reading time fits what is left of the sitting.
2. It has enough ways in: subheads, pictures, and quotes that the source wrote, counted
   for each screen of text. A long text with none of these is a wall.

The thresholds are numbers to find with real articles. They are not set here.

### 6.3 Print

Paper has no links. In print, an article defaults to full text. A video or a track prints
as its title, its creator, its stated length, and a code to scan. A reader can choose
preview on screen and full text in print. **(owner)**

**Where the full text prints.** A full text prints in the **back** of the edition, never
through the front: the front is the designed paper in every mode, and each preview in it
points to its full text by page. ADR-0088 amendment 10 §2 (accepted 1 December 2026) states the modes. It
also narrows **Auto**: an article prints in full inline only when it sits well and its best
break would leave less than a third of it.

### 6.4 Paper settings

Today's paper settings screen asks the reader to build a page: sections, blocks, looks,
widths, page allowances, windows, ranking, caps, margins. The owner judges that too complex
for what a reader needs, and it is expired with the rest of the old direction. **(owner)**

The replacement asks four plain questions. **(proposed)**

| card | the question | what the reader sets |
|---|---|---|
| **Sources** | What do you follow? | The list of sources. For each one, one of three states: favourite, normal, or rundown only. |
| **Editions** | When do you want which edition? | A short list of rows, each a time and a preset: "Weekdays 7:00, Morning tea", "Saturday 9:00, Weekend". |
| **Reading** | How do you like to read? | The defaults under a preset: time, catch up or read, article mode. Most readers never open this card. |
| **Look** | How should it look? | The style, the colour, the paper size for print, and any option that the style declares. |

- A paper is its sources, its edition rows, and its look. Nothing else.
- Each card works with its defaults. A new paper needs only sources.
- The reader can also pick a preset inside the reader for one sitting (§6.1). That does not
  change the paper's settings.
- Everything the old screen set is either decided by the engine now or gone. There is no
  setting for a section, a block, a width, a margin, a page allowance or a ranking rule.
- "Rundown only" replaces muting a source without removing it: its items are listed and
  never featured.

Whether the three source states reuse the existing 1 to 5 priority of a source is a
question for the build.

> **The settings design is now `docs/mockups/curated-edition/settings-v5.html`** (owner,
> 22 November 2026): the Library, sections of the paper, and the source panel. The step 6
> mockup below records the reasoning behind each setting; where it and v5 disagree, v5
> wins.

#### The step 6 mockup: what each setting does **(proposed; owner to review)**

Mockup: `docs/mockups/curated-edition/settings.html`. A sentence at the top says how the
paper is made ("follows 4 sources, is made weekdays at 07:00 as Morning tea, otherwise
Weekend, coloured House"); each phrase opens the card that sets it. Each setting has a
default and one sentence, or it is not offered.

| setting | default | what the reader perceives |
|---|---|---|
| Sources: follow list | empty; nothing is followed unless tapped | The paper is made from these and nothing else. Suggestion groups (News, Tech, Video, Podcasts, Writing) offer sources to tap; BBC News and Ars Technica start the list. |
| Room per source: More, Normal, Less, Rundown only | Normal | More gives a source more space and first pick; Less, fewer features and less space; Rundown only lists it and never features it. Set by a tap on the page or on the Sources card; the page says why ("More room: you asked"). |
| Starred writers and series | none | A new item from one is featured first. Starred by a tap on the name where it prints; listed on the Sources card. |
| Edition rows: days, time, preset | one row, every day, Weekend | An edition is ready at that time as that preset. A row may use Print ("Saturday 09:00, Print"): that edition is made ready to print. |
| Default preset, and its time, lean and articles | Weekend: long, read, auto | New editions start from it. Print keeps its own choices. A reader can save a copy under a name (level 3). |
| Edition colour | House | Recolours the pages at once; no new edition. None prints black on white. "From the lead" is shown disabled until pictures can be read for colour (plan §8.0). |
| Paper size, for print | A4 | The sheet size when printing. |
| The style's own options | the style's | Generated from what the style declares. The mockup shows two as examples (pictures, reading time). |

**Source control is layered** *(owner, 16 November; plan §8.0)*.
1. **Level 0.** A casual reader sets nothing.
2. **In the paper (level 1).** A tap on a source name or a byline opens a small sheet: More
   room, Less room, Rundown only, and a star for a writer or a series. It is one tap and
   undoable (a toast with Undo). The page later says why ("More room: you asked").
3. **The Sources card is the record.** Each source has More, Normal, Less and Rundown only;
   the starred list sits below; each row carries a short line, "You told the paper: 16 Nov ·
   More room (in the paper)". Everything the reader told the paper is here and editable.
4. **Behind "More options" (shown in the mockup, not built).** A cap per edition for one
   source, and muted topics or keywords. Closed by default.
5. **One nudge at most, on the end page** *(step 10, not built; example only)*: "You skipped
   Slow Boring's last 10. Less room?" with Yes and Not now. It comes from opens and verdicts
   and changes nothing until the reader taps Yes. A Yes appears on the Sources card.

In the reader bar (level 2): preset, time and colour are always on the bar; lean and
articles sit under "More". Preset, time, lean and articles last for one sitting and make a
new edition from the same material. Colour is saved with the paper, because it is a look
and moves no article. On a phone the bar is one button that opens a sheet with the same
three choices, and the same name taps work on the page.

**Cut, and why.**
- **Medium (screen or print) as a stored choice.** Print is an act, not a taste. It is the
  Print preset and a button in "More". This leaves three choices and a preset.
- **The 1 to 5 priority, and every structural setting** (sections, blocks, widths, margins,
  allowances, ranking). They change nothing a reader can name.
- **A "favourite" source state.** Plan §8.0 makes a star belong to a writer or a series, not
  a source; a source gets room instead (the layers above).
- **A separate print setting.** Any edition prints; an edition row may use the Print preset.
- **Merged:** colour is one value, shown in both the reader bar and the Look card.

**Left for the owner.** The mockup's example options for the house style, the suggestion
groups' contents and their per-day counts, and whether the editions rows need a day set
beyond "every day, weekdays, weekends, one day" are fixtures, not decisions.

## 7. The engine

### 7.1 Three passes

**(proposed; agreed)**

1. **Editor.** Reads the pool and the reader's choices. Selects the features, orders the
   whole edition, and gives each item a weight. Its output is a running order. It does not
   know about pixels.
2. **Art director.** Builds each spread from a small kit, for the material and the weight
   that the editor gave it. Part two.
3. **Critic.** Scores the complete edition against the feel in §2 (tempo, depths, no two
   loud spreads together) and sends a weak spread back to be built again.

### 7.2 The selector

The selector is the part of the editor that decides what is featured. It is a points
system. Each signal adds points and records a reason. **(proposed; agreed)**

| signal | what it rewards | source of the fact |
|---|---|---|
| favourite | a creator or series that the reader marked | the reader's choice |
| continuity | the next part of a series that the reader follows | the item and earlier editions |
| rarity | a new item from a source that rarely publishes | the source's own history |
| freshness | newer before older | the item's date |
| fit | a length that suits the sitting | the stated length |

Then two steps:

1. **Variety.** The selector picks one feature at a time. After each pick it lowers the
   score of other items from the same source and of the same kind.
2. **Budget.** It stops when the sitting's minutes are spent. Every other item stays in
   the rundown.

**Picture quality is not a selection signal.** It changes how an item is treated. It does
not change whether the item matters.

### 7.3 The seam for a later decision model

The selector has one narrow output: each item, its weight, and its reasons. The rest of the
engine reads only that. A decision model can replace the points system later if it returns
the same output. **(owner: a model is planned for later, not now)**

Two things to do now so that a later model can be trained and checked: **(proposed)**

- **Record outcomes.** Store which items an edition featured and which the reader opened,
  by item id only. Never store item content. The click from a preview to the reader view
  is the clearest signal.
- **Judge the output, then learn from use.** *(owner, 15 November 2026: replaces an answer
  key, which was too small a sample and blind to mood)* The owner marks each feature the
  engine chose as right or not, where he reviews editions. Outcome records (what was opened)
  become the measure that the points system, and any model that replaces it, is checked
  against.

## 8. Proof

A change that implements this design answers two questions. The first does not imply the
second.

- **Is it correct?** Every item prints exactly once: as a feature, a pairing, a story
  member or a rundown line (page kit §1). Every feature has a reason. No printed word is
  absent from the source. Every printed number agrees with the edition's ledger, and the
  printed reading minutes fit the sitting (ADR-0088 amendment 10 §1; minutes ownership
  superseded by amendment 12, `contracts.minutes.printed_words_by_item`).
- **Does it feel curated?** The owner reads real editions made from their own sources at
  two presets, and answers: what led, was it the right thing, did you finish, and would
  you open the next one.

The owner's verdicts on features and the outcome records (§7.3) are the independent checks on the selector.

## 9. Open questions

Answered by the owner on 15 November 2026, recorded in the implementation plan §8.0:
2 (5, 20 and 60 minutes), 4 (up to 7 days), 7 (not counted against the sitting),
8 (Weekend, for now), 9 (beside the old engines, ADR-0088).

1. **Part two.** The grid, the type, the colour, the layout kit, the list of formats, and
   what a spread is on a phone.
2. **Sitting sizes.** How many minutes "short", "medium" and "long" mean.
3. **Thresholds.** The numbers for "sits well", for rarity, and for the variety step.
4. **Carry-over.** Whether a long edition features items that short editions left in the
   rundown on earlier days.
5. **Outcome records.** Whether the reader can see and clear them, and where they are
   stored.
6. **Existing settings.** How the four choices relate to the sections and page allowances
   that readers configure today.
7. **Watch and listen time.** Whether a video's length counts against the sitting, or the
   edition states reading, watching and listening minutes separately.
8. **The default preset** for a reader who has chosen nothing.
9. **Path to build.** Whether this engine replaces the current composition path, runs
   beside it, or reuses parts of it. That needs an ADR before code.

## 10. What is left to the builder

The data shapes, the module layout, the names of reason codes, and the order in which the
passes are built. Each of these follows the repository rules and needs no further owner
decision, except where it touches a question in §9.

## 11. What the code provides today

Facts from a read-only scan of the code at `dd9c10d3`, November 2026. Rows marked
*checked* were confirmed against the code a second time. The other rows are the scan's own
reading.

| the design needs | today |
|---|---|
| pages in a fixed frame | Present. A page is an A4 or Letter frame that the backend solves once. The reader draws it and measures nothing (*checked*). A phone shows one page and a wide screen shows two. |
| empty space decided in one place | Present. The backend decides it. Rows that nothing fills stay empty. |
| a second edition on the same day | Possible. Nothing limits a paper to one edition for each day. |
| what the reader opened | Present. The reader records it. No composer reads it. |
| how often a source publishes | Derivable. Each fetch records how many new items it found. No composer reads it. |
| body structure for "sits well" | Present. A body is typed blocks: paragraph, heading, quote, list, image, code. |
| an item's length in minutes | Absent. No plugin writes a length (*checked*). A video's length is stored where the composer does not read it (*checked*), and only when the reader gave an API key. |
| episode number and total | Absent as fields. They are inside the title and the summary text (*checked*). |
| favourites, series membership | Absent. |
| time, lean, articles, medium, presets | Absent. Today's settings are structural (sections, blocks, looks, page allowances) on a separate settings page. They are level 3 in §6.1. |
| preview or full | Partly. Today it is the look of a block, not a choice of the reader. |
| print | A print button prints a scrolling flow, not the pages (*checked*). There is no PDF. |
| music items | Absent. Plugins emit only articles, videos and events. |
| more than one engine | Absent. One engine (curated) composes every paper; the legacy composer and every edition it wrote are deleted (ADR-0088 am.38). |

A later decision model would touch paths that the repository reserves for an accepted ADR
and human review.

## 12. The page kit (part two, draft)

Four paged mockups tested four ideas (`docs/mockups/curated-edition/paged-*.html`). The
owner chose the magazine form: a cover, features with room, and a back page that lists
what did not get a feature, grouped as to read, to watch, to listen and coming up. The
owner said it feels personal, catches the eye, and makes them want to read. **(owner)**

The owner expects modular formats: a varied set of blocks that the engine chooses from
when it curates. **(owner)**

Everything below is **(proposed)** until the owner approves a mockup built from it.

**The build specification is `docs/curated-edition-page-kit.md`.** It gives each block's
parts in order, the type sizes, the exact labels, colour, the acceptance checks and the
mistakes already made. This section keeps the reasons and the owner's decisions.

### 12.1 Blocks

A block states the material that it needs. The engine may use a block only when the item
has that material.

| block | needs | notes |
|---|---|---|
| cover | the lead's title; its picture when it has one | With no picture, the cover is typographic. It prints the edition statement and a few feature titles with page numbers. |
| contents | the features | Title, page, and length for each. A short edition puts this on the cover. |
| opener | title, body | Deck and picture when the item has them. The one block that may spend breathing room. |
| continuation | the rest of a body | Text in columns, with a rail. |
| rail | space beside a body | Carries margin notes, a quote the source wrote, or rundown lines of the same group. |
| short | a whole short article | Shares a page. |
| preview | title, opening paragraphs | Ends at a paragraph break. Prints the item's length and continues in the reader view. |
| notice | title, creator, length | The native form: an episode (series, number of total), a video, an album (sleeve, tracks). |
| band | two or three notices of one kind | Side by side. A notice does not sit alone beside empty space. A band cannot fill a page alone, so it shares its page with another band or another block. |
| brief | title, deck | Two or three lines. |
| margin note | a feature's reasons | Beside the feature that it explains, numbered. |
| rundown | every item that is not a feature | The back page, grouped. Features are not repeated there. |
| end | the edition | Closes the last page: coming up, and the end mark. |

Features and the rundown together cover every item exactly once. The contents lists the
features. The rundown lists the rest.

### 12.2 One lead, then a reading order

The selector names one lead. The lead takes the cover and the largest opener. The other
features follow in a reading order that the editor sets for tempo. Importance and order
are two separate outputs.

**A sections cover prints that hierarchy, not an inventory.** The lead prints once at display
size; the other ranked picks follow as numbered rows at row size; the desks print as one
furniture line, naming the active desks with their counts and folding the quiet desks into the
contents' own quiet sentence. A quiet desk gets no row and no count, because a count of nothing
is inventory a reader does not need. *Check:* one primitive at display size carries the lead,
every pick is a numbered row, and exactly one desk line prints. A frame that cannot hold the
display block and the desk line together demotes the lead to row weight and states
`fit.cover_lead_cut`, rather than buying display type with the end line.

**A type-led front is a front, not what is left of one.** When the lead's picture cannot be served,
or the lead has none, the cover takes its type front, and that front obeys the same hierarchy the
pictured one does. The title is set in the display role the pictured cover uses
(`cover-lead-title`), and the role's own fit ladder — `sizes` and `lines` in `tokens.json`, style
data — keeps the largest step the measure and the line cap allow, and `cover_step.py` then keeps the
largest rung whose page still stands with the lead's own words under it. So the same words print at
the same size whether or not a photograph arrived, and a page too short for both prints the story
with less air rather than the air with no story. The front breathes once: one band between the
masthead and the lead block, everything under it glued at the style's spacing, the closing
furniture on the foot. It prints a standfirst: the lead's stated deck, else its own whole
paragraphs and then whole sentences of the one that would not fit, as many as the room holds —
ADR-0121's negotiation, not a character budget. It states
`layout.cover.type_led {family, step, bands, band_px, deck}` so the colophon names the design it
printed.
*Check:* `backend/tests/test_curated_cover_hierarchy.py` — the pictured and the text-led front set
the same lead at the same step, a text front leaves exactly one band, and page one prints something
under the headline. Amendment: [ADR-0115 amendment 01](adr/0115-amendment-01-a-type-front-sets-the-display-step.md).

### 12.3 Type

One text face and one display face. The display face is of normal width and has numerals
that cannot be misread. About five sizes. Nothing that a reader reads is smaller than the
floor. The sizes are settled on the approved mockup, not here.

### 12.4 Space

| kind | what it is | rule |
|---|---|---|
| margin | the frame around the page and between columns | fixed |
| breathing room | deliberate space on a cover or an opener | in fixed amounts, and only on those blocks |
| hole | space that is left over | a defect, anywhere on the page, not only at the foot |

**The fill ladder.** To close a hole the engine tries these moves in order, and stops at
the first that works: change a picture's size within its aspect; lengthen a preview by a
paragraph; bring in rundown lines of the same group; place the margin note there; pair the
item with another on the page; move an item to another page. If none works, the page ends
short and the edition records why.

**The heft law.** A hole is a defect anywhere on the page, and density must never overwhelm.
**(owner, 19 November — capture `76ee20bd`)** The law is the datum, not the last line. A
column fills to its foot less the stated breathing budget — the doc's own `FILL_SHARE`, 0.92
of the column — and ends within a line or two of it. No column packs past the datum to the
last line to prove that it is full. Opener pages keep the deliberate rests of this table.
The reference is the approved mockup: composed air, not packed edges. The fill ladder above
closes a hole to the datum; it never packs past it. *Check:* the fill judge states each
column's fill and the widest empty band, and the band target is rule 13 of §15. On the live
day the edition printed `[r10 completion measures: N]` pages, and its worst internal hole was
`[r10 completion measures: N]` px.

**The floor, and the rule that asks for the account.** "If none works, the page ends short and
the edition records why" is a promise a reader cannot check and, until now, no rule checked it.
The owner's A/B ruling of 14 December is that foot slack alone cannot judge a page: the pane he
rejected had a *smaller* foot than the one he kept (1 px against 12) and a 36 px hole down one
column (19 px on the pane he kept), 19 % more interior air (108 px against 91). So the style states
the floor, `pour.max_trailing_slack_px` at
220 px — "a trailing room above it is a gap the reader sees, not air" (§7.5) — and
`room.unexplained` measures a page **twice** against it: the room at its **foot**
(`slack_px`) and the tallest **mid-column hole** (`hole_px`), the largest vertical gap in one
column's ink. A column's ink is the union of the `y` intervals of every box that overlaps it, so
a row whose pieces stand at different `x` is one band and not a hole, and the 34 px gutter
between two columns can never be one. The rule names the page, both numbers, the floor and which
measure it was (`cause`: `foot`, `hole` or `foot+hole`).

An account is one of a closed set of codes the plan already writes: the field a composed
department closed on (`fit.more_last_page`, `fit.end_field`, `fit.colophon_page`,
`fit.colophon_sheet`), a room the pour shared (`layout.page_shared`) or a quote that needed a
page (`layout.fill_needs_a_page`), or a close's own designed air (`page_end.designed_air`,
`page_end.band_form`, `page_end.band_rationed`). A page that breathes owns its void (`air`
judges it), the last page's room is the end panel's (`slack.last_page` judges it), and a page
that reserved a frame the run cannot serve is the run's capability and not the page's
(`material.picture.absent`, read by picture source identity — never by item, because such a page
prints the item's body with no frame at all). The floor is narrower than the one-sixth law on
purpose: `slack` owns the law and `room` owns the floor, so no two rules name one page for one
number.

*What the rule cannot see:* it reads the plan, never the drawing, so it cannot tell a page that
ended short because the material ran out from one that ended short because the pour would not
reflow; both are named, and the fix for a lawful one is a stated account, not a smaller page. It
also cannot see a gap a page leaves **sideways** — the 1 Dec a4 paper's page 15 sets its second
story at 168 px inside a 306 px column and leaves a 130 by 750 px strip no height measure finds.
And it cannot see a room an automated decision made and did not record, which is the case it
exists to surface.

### 12.5 Minutes

The edition states its reading time as the sitting. Watching and listening time are
printed apart from it, as time to spend later.

### 12.6 The owner's review of the magazine mockup

On `docs/mockups/curated-edition/magazine.html`, 13 November 2026. **(owner)**

- It looks neat, and it is better than the earlier rounds.
- The magazine form feels right for a five-minute edition too.
- **Colour.** A reader can choose the highlight colour of an edition. A reader can print
  without the colour highlights.
- The "To read" headings should be a little bigger.
- On the back page, a line of text under some articles ("Two stones, ten minutes, and the
  one angle that matters.") confused the owner as a reader. It is the source's own deck,
  and the page did not show what it was.

What follows from that: **(proposed)**

- **One edition colour.** It has three states: taken from the lead's picture (the
  default), chosen by the reader, or none. Print uses none, on white paper.
- **A rundown line is a title, a creator and a length.** A deck prints only in a block
  that sets it as a deck: smaller, in italic, directly under its own title.
- **A label must be a word a reader knows.** A reason is headed by what it is, not by the
  name of a setting.

### 12.7 Three signals the mockup does not show yet

Measured against §2, the mockup shows emphasis, an end, and a reason on request. It is
weak on the other three. Each can be done from facts, with no invented text. **(proposed)**

| signal | what is missing | a block that would show it |
|---|---|---|
| adjacency | Items are grouped only by kind. | **pairing**: two items from one creator, or two parts of one series, set together and headed by the creator's name. |
| a shape for today | The day is one sentence on the cover. | **the numbers**: a small recurring panel of counted facts (the longest, the shortest, the rarest source), and the edition colour taken from the lead. |
| memory | Earlier editions appear only inside a reason sentence. | **previously**: beside an episode, its place in the series as a drawn count (8 of 12), and the date the paper printed the part before. |

### 12.8 Open in part two

- **The phone.** An A4 page scaled to a phone gives text of 5 to 8 px in every mockup. The
  phone needs its own narrow page for the same reading order. Not designed yet.
- **A short edition's form.** Whether a catch-up edition is a short magazine or a dense
  newspaper front. The owner prefers the magazine. A short magazine is the current choice.
- **Real pictures.** The mockups use soft placeholders. Real video thumbnails are harder.

### 12.9 The reader's path

The cover has its law in §12.2. The body pages had no eye-path law until round 10. These
eight rules are the owner's ruling of 20 November, adopted with amendments. **(owner)**
They are judged on the page plans and on the drawn page, at a4 and on the phone.

1. **Entry.** One item takes the page's entry at 1.8 times the page's median. This is the
   same 1.8 as §15's dominance rule, and one law, not two. *Check:* the rhythm judge states
   the entry ratio and names the piece the eye enters by (`Spread.entry`), and the search
   ranks it, so a page below the ratio loses to one above it. Across the corpus,
   `[r10 completion measures: N]` pages hold it.
2. **Path.** The page has one reading order, column by column. No block asks the eye to
   cross a column twice. *Check:* the page plan's block order against the drawn positions.
3. **Grid.** Paired rules align across the gutter within the style's own tolerance, 4 px.
   *Check:* the grid judge states, for each pair, the spread of its top and foot rules across
   the gutter; the target is 4 px.
4. **Crowd.** The floor: no page ever prints four or more equal-weight unranked items. The
   page crowns one, splits, or the item moves on. This rule is absolute: it is the only one
   of the eight that fails rather than states. **(owner)** *Check:* the crowd floor is a
   hard filter in the arrangement search, so a page in violation is never a candidate.
   Across the corpus, `[r10 completion measures: N]` cast pages remain.
5. **Stagger.** A block steps one baseline from the block above it, or starts a new aligned
   row. A half step is a defect. *Check:* the grid judge counts the baseline step at each
   block's top; the target is one step and no half steps.
6. **Rhythm.** No more than two image-led items run consecutively in a column, and every
   picture carries its credit. *Check:* the perceptual judge counts consecutive image-led
   items in each column; the credit check reads the drawn page.
7. **Tail.** The last item ends one to three body lines above the footer. Nothing prints
   below it. *Check:* the fill judge states the last item's clearance in body lines; the
   target is 1 to 3. The deepest fragment measured this round is
   `[r10 completion measures: N]`.
8. **Split.** A page that cannot comply re-arranges, or splits across pages. It never emits
   the violation. *Check:* the arrangement search returns an offending page; the printed
   paper carries no violation.

## 13. Decisions for the build

Made by the owner on 13 November 2026, after approving `magazine.html` as the target.
**(owner)**

- **The mockup is the target.** `docs/curated-edition-page-kit.md` specifies it.
- **Start afresh, beside the old engines.** The new engine is built beside the two existing
  composers so that nothing existing forces its shape.
- **The legacy is expired.** The old layouts, the old composers and today's structural
  settings (sections, blocks, looks, page allowances) do not have to be kept. They are to
  be phased out. The product is under development, so a large revamp is allowed.
- **Debloat.** Settings, composition code and documentation that do not apply to this
  direction may be removed. Documentation that no longer applies is to be expired.
- **No headless browser in the shipped product, unless it is proven light.** The product is
  self-hosted. A browser in the composing path adds weight and memory use.

What follows from the last point: **(proposed)**

- The composer measures text itself, from the fonts' own metrics, with no browser.
- A browser checks pages in development and in the test suite only. The shared checker
  becomes that test.
- Blocks are designed to absorb a small measuring error, so a line more or less does not
  clip or leave a hole.

Four parts stay separate, each with a narrow contract: the **facts** an item carries; the
**editorial plan** (lead, features, order, pairings, reasons); a **style** as data (blocks,
page order, theme); and the frozen **page plan** that the reader draws. A second style must
ship with no change to the selector or the composer. That is the test of "modular".

**The edited paper (drafted 21 November 2026; accepted 1 December 2026 — §1 minutes
ownership superseded by amendment 12).** The r10 draft composed real days with
sound geometry but did not read as edited. ADR-0088 amendment 10 records eight rules that
make it so, and names the outside judge: the editor's read (mechanical truth checks over
every corpus day, plus a rubric read by an independent reviewer and the owner).


**The engine direction (29 November 2026). (owner)** These decisions set the scope until the
finish line. They do not change the four parts above.

- **The goal is an engine, not a study.** A look counts as done only when the engine renders
  it from data on real days. A study is a target, never a result.
- **The finish line.** Three consecutive real days that the owner would print and read,
  with News, Watching (Anime) and More, rendered by the engine with no hand-tuning between days.
- **Build on the current engine.** Weak parts are reworked in place. The legacy composers
  may be deleted at any time; legacy papers are not supported.
- **Adding a section is data.** A new section or subsection (for example Listening, or
  YouTube inside Watching) is a desk record, its forms and its words. ADR-0100 states it;
  the parts of it still in code are the build's first extensibility target.
- **The material decides the gesture.** The editor routes each item on its strongest typed
  asset: a picture, a numeral, a quote, a list, or the type alone. A day without strong
  pictures is a typographic issue, not a failure.
- **Watching shows what has come out.** Episodes that aired in the edition's window are
  grouped per show into one band with its range ("Ep 7–9"). A coming-up schedule is not a
  release band; it prints as a quiet strip at the foot of More.
- **More** is a numbered catalogue on plain paper: grouped by section and source, one
  figure for the minutes left, Watching rows with whole pictures in size tiers by minutes,
  titles that wrap and are never cut. No ruled ground, and one way to show minutes. (Owner, 2
  December 2026: More stays as it is for now; thumbnails done well belong in it. Its refinements
  wait until after Edition 1.)
- **The cover** is the arrival: the day's strongest piece from any section, in one of the
  existing cover families, chosen by the material. The day's loudest page may sit in any
  section. A morning may change the paper's shape when that measurably improves its rhythm.
- **Personal pool, editorial judgement.** The paper reads only the reader's own sources; within
  them the editor chooses which few get space, how much, and in what order. Everything the
  reader follows prints somewhere, at least in More.
- **Sections compete for pages.** Each section has a page cap in the style (Watching's Anime
  takes at most three pages) and earns pages by the strength of its material. The editor
  divides the reading time between sections by what each page adds, with a reason.
  A section's bid is the quality of its material today; no section is guaranteed a page.
  The bid is a set of typed terms in the style, so a later personal term is one more row,
  not a new allocator.
- **Extensible for an art director without Python.** A new subsection, a new section, a
  second look and a new bid term are each a change to style files alone, guided by typed
  errors that name the file, the key and the fix. Each phase ends by trying all four on a
  throwaway branch; a probe that needs code is a defect in that phase.
- **No hard-coding.** Every value a designer could want to change is style data. A
  contrasting second look (a dark, grid-led broadsheet) is the yardstick: if it could not
  ship as style files alone, the value that blocks it is a defect.
- **The art director's loop.** Editing a style file shows the real spreads and the check
  table in under 30 seconds.
- **Sections follow the subject.** A news video belongs to News; the medium shapes how it is
  shown, not where it goes. A transcript is never printed as a long read.
  A video in a reading section prints as a still with a play mark and its minutes; in the
  online reader a tap plays the video inside the paper, distraction free (no source page,
  no recommendations), and closing it returns to the same spread; print shows only the still.
  Any other tap on a printed item, a show's band included, opens the existing reader view,
  which links to the source.
- **Story threads (future, kept on purpose).** Later the editor may cluster items about one
  story across sources and media and show it from several perspectives as one curated
  form. To keep that open, grouping stays a fact the editor states (members and reasons),
  so a thread is a future recipe and desk, not an engine rewrite.
- **Colour without pictures.** A day with no strong picture prints in ink with one quiet
  accent from the style, never a colour taken from a logo.
- **Cuts are generous and few.** A printed cut never leaves less than three paragraphs and
  about 250 words; an article runs on at most one continuation; when two good endings fit,
  the later one wins. When a story ends early, the rest of the page shows clean previews in
  a grid, as `mixed.html` does. `mixed.html` remains the house frame: its paper, type,
  palette and rules.
- **One length for now.** The paper aims at one default reading time. The reader's length
  setting (in minutes) ships after the finish line.
- **The reader.** The current reader shows a two-page spread; the phone shows one page at a
  time and scrolls.
- **Accessible layers.** Type set over a picture stays positioned text in reading order,
  headings stay headings, and text on a picture meets WCAG AA contrast on the region it sits
  on, or the layer is refused with a reason (implementation plan §2.9).

**The reading and watching direction (30 November 2026). (owner)** These decisions refine the
list above after the first real mornings. Where they differ, they win.

- **News opens with a main article.** Every reading section opens with one main article in
  the reading-depth anatomy: kicker, display headline, byline, source and minutes, a real deck,
  a drop cap, and a two-column body of whole paragraphs that ends on a good ending, then the
  link to the full article in the reader view. A row of previews never opens a section. The
  reference is the owner-approved reading-depth board (Board A, 28 November 2026).
- **A main runs 0.75 to 2 pages.** The editor's weight chooses the length within that range;
  a main earns the full two pages, it is not the default. A main prints the same cut on every
  frame, so its minutes are one number; the phone shows it on more screens. A main without a
  picture opens on type: a larger headline and the deck set large.
  The main's last page uses at least 80% of the working area: the composer picks the editor's
  ending that lands there. When no ending reaches it, the next main starts on the same page,
  so two mains share a page or spread. Previews may use only what is left (under 20%) and are
  never required; what does not fit goes to More.
- **The sitting buys mains, not shortness.** The reading time decides how many mains print,
  never how short a main is. A main costs the minutes of what is printed (its chosen cut), not
  the full article; the rest is in the reader view and costs nothing. One number feeds the
  editor's budget, each desk line, the contents and the masthead.
- **A picture is part of the composition.** When a main has an honest picture, a wide one
  opens the article across both columns at its honest size and a tall one owns a column; the
  style chooses from the picture's measured shape. A picture is never a small boxed thumbnail.
  A picture without measured pixels, or one that failed to fetch, is absent from the facts the
  editor and composer see, so pages are planned only on what can print.
- **Watching recomposes by count.** The anime page is showstopping whatever the number of
  shows: one show is a full-bleed poster page, two are a diptych, three to five are a hero
  with bands sized to fill the page, six or more are a lobby wall. The rest of the Watching
  section follows on the same dark plane as a designed list. A typed rule on the count of
  aired shows chooses the composition.
- **Anime shows what aired.** Only AniList episodes that aired by the edition's morning print
  as anime. A show card that is not an aired episode cannot lead the paper or print outside
  More. An episode that aired holds its rundown row ahead of the row cap, and the shows it
  belongs to are grouped into one band that states its range (ADR-0088 amendment 34).
- **A route seeds its own desk.** The style's routes are decisions per desk, not one decision
  per paper: each desk that prints takes the first route the style offers it, and the edition's
  composed form is the seed of a route that contributes pages — preferring the desk that holds
  the lead. A one-department day may give the whole paper to its form. Each seat is stated on
  its desk as a `route.desk` reason, so a reader can ask why Watching prints the way it does.
- **Choices are data; procedures are code.** A value, a threshold, an arrangement, a name or
  a rule a designer would change is a style row. An algorithm (measuring, pouring, fitting,
  clipping art into a glyph) is Python: a small set of general building blocks with typed
  inputs, which style rows place and configure. Style data never encodes logic: no expression
  strings, no branches written as rows, no row that nobody would change. When a row would be
  hard to read or write, the value stays in code with a name, until a real need moves it.
- **No legacy is preserved.** The development database may be reset and earlier compositions
  are not kept or replayed. A legacy concept, path, setting, shim or test that the engine
  direction does not need is deleted, not maintained. A byte guard proves that a move did not
  change output; it never protects an old behaviour. The hard invariants still hold for
  production data.
- **The foundation comes before the parts.** Work that makes the engine extensible (sections
  as records, page shapes as style rows, a second look as style files only) is built before the
  parts that would otherwise be written as code and reworked later. A part built now states its
  layouts as style rows and names any value it could not make data as a gap for that work.
- **A showcase starts as a study.** Before the engine builds a new kind of page, an HTML study
  draws it with no engine limits. The study is the target; the list of what the engine cannot
  yet do is the engine's next work, stated as rows or building blocks, never as one-off code.
- **The engine sets no limit on the art.** Anything a designer can draw on the paper's grid in a
  study, the engine can express as style rows over its building blocks. A study the engine cannot
  reproduce is a defect in the engine, not in the study. Curation still decides: the editor and the
  style choose which gesture the material earns.
- **Pictures (owner, 30 November 2026, evening).** The picture's measured facts choose its
  gesture: a large, sharp picture with a clear subject leads; a wide one spans the columns; a
  portrait owns a column only when it can be cropped to its subject; a soft or small picture is
  never shown large (it prints as a column figure, a small figure in the text, or not at all, and
  the story is led by type). Each section has at most one loud picture a day. Type stands on a
  picture only on a measured quiet region, with no box or highlight behind it. A picture may lend
  the day its colour. A picture leaves no dead space beside it. The paper never upscales or fakes
  a picture, and every choice prints its reason. A title card (art with the story's headline set
  in it) may print elsewhere, never directly under its own headline: the page does not say its
  title twice. The paper's picture supply is curated like its words: every item carries the best
  picture its source offers, measured, with its kind known (photograph, title card, avatar or
  logo, screenshot, video still).
- **No page feels reused (owner, 30 November 2026, night).** A desk is not one layout. Each
  desk has a family of page shapes, and the day's material chooses among them: one story that
  earns a spread, a picture-rich day, many short stories, a quote, a number. Two pages in a row do
  not share a shape unless the material forces it, and the paper states why it chose each shape.
  Variety never costs space: a quote or a figure breaks a dense column as a pull quote inside the
  text, smaller than the headline, not as a page of its own. No page leaves one side empty while
  the other carries the text. The desk line states how long the desk takes to read as printed; a
  story whose full text is longer says so after its byline (for example, "9 min more"). Watching
  is the showstopper, and it aims at a page a reader
  would hang on a wall: the poster, the marquee and the cover wall of the approved anime studies
  are the floor.
- **The edition's decisions (owner, 30 November 2026, night).**
  - *The bar.* A page is ready when a magazine art director would publish it unchanged: it reads
    as one curated piece, every picture earns its size, no space is wasted, and the reader wants to
    read it, or, for Watching, hang it on a wall. Every lane judges its pages against this sentence
    before the owner sees them; the owner marks each page PRINT or NOT.
  - *Length.* A standard edition reads in about 15 minutes as printed; More holds the rest. The
    reader may choose Short, Standard or Long (about 5, 15 or 30 minutes).
  - *Surfaces.* A4 and phone are equal: each composes natively and each must pass the bar.
  - *The cover.* On a day with a strong, sharp picture the cover is a poster with one headline; on
    a picture-poor day it is a typographic front. The material decides and the reason is stated.
  - *Colour.* Each section takes its accent from its own loud picture; Watching, per show.
  - *Reasons.* The back page ("How this paper was made") lists every decision; a page carries at
    most a small mark where a choice matters.
  - *Pull quotes.* Only a strong sentence from the story, at most one per page, never on a short
    page, smaller than the headline.
  - *Videos.* A news video sits in the desk of its topic as a sharp still with a play mark, a title
    and its length. The channels the reader follows to watch form Watching's video subsections,
    grouped by YouTube's own category (the paper's own inference and the reader's tags come later).
    Every new video from a followed channel prints, across as many pages as it needs. A topic with
    three or more strong videos, or two or more channels, that day is its own subsection; smaller
    topics share a page as subsections of it. A subsection does not need a page of its own.
  - *Sections and themes.* The paper is organized by sections. Themes that run across sections (a
    story told in News, a video and a long read) are a much later layer.
  - *Threads.* A continuing story says so ("Day 3") and prints what is new since the last paper,
    with one line of context.
  - *The Watching window.* An edition covers the time until the next one. Watching shows what
    aired since the last paper ("out now") as its showstopper: the hero show as a poster (the r7
    marquee) with the other aired shows as koma cells below (colour fields, large numerals). What
    airs before the next paper, today included, prints as a small timed strip. A show with no
    episode in either window does not print.
  - *Watching is the paper's cinema (approved 30 November 2026).* Watching is a section; anime,
    each video category and later TV and films are its subsections, and each subsection chooses
    from a family of shapes by its own material while sharing building blocks (the poster, the koma
    cell, the filmstrip, the timed strip). The stock is dark and the paper's own type steps back.
    The day's hero show is a poster: key art full bleed, cropped to its measured subject, the title
    on the art's measured quiet region, the episode numeral as type filled with the art crossing its
    foot, the page tinted by the show's palette; with the masthead removed it still holds as a print.
    The other aired shows are koma cells: a colour field from each show's palette, the art cropped to
    its subject, a large numeral, the title; a premiere, a finale or a whole-season drop earns a
    double cell. A video prints as a cinema frame at full size with a fine play mark in the section's
    colour, its length set like a film credit and its channel as the studio; several videos of one
    channel or topic run as a filmstrip, and the strongest still of a group gets the large frame. A
    thumbnail with text or a face baked in is framed as an object or cropped to its clean part, never
    written on and never larger than the paper's headline. Watching runs as a programme: the poster,
    the koma wall, then what airs before the next paper. One show is a poster; two, a diptych; three
    to five, a poster with koma cells; six or more, a koma wall on the next page; a premiere opens
    like an opening night; a finale is a black page with one still and the final episode's number;
    a whole season released at once runs as a filmstrip.
  - *Type on art, the masthead and the last page (owner, 30 November 2026, late).* A title is set
    first inside the art's measured quiet region. When no region holds it, the title sits on a scrim
    tinted from the show's own palette, never a flat black. The page chooses one type treatment for
    all its bands, so the page reads as one poster and not as a set of patched cards. The masthead
    prints on the cover only; a section's first page carries the section's flag, and its later pages
    carry a thin running head. When the main article's last page has room, an earned pull quote
    fills it first (one per page at most), then a story from the same thread or topic; an unrelated
    item from the same outlet never fills it, and empty paper is allowed when nothing earns the room.
  - *The poster (owner, 1 December 2026).* A Watching poster has three layers in depth: the art,
    the name and the figure. Each picture carries a measured subject mask, so the episode numeral and
    the title can sit behind the show's character and in front of its sky. The show's native title
    is set vertically along the art's edge, small, in the art's light tone; the English title stays
    the name. A billing block at the foot sets the studio, the episode, the time it aired and the
    source in condensed type, as on a film poster. Up to twelve shows earn art in one edition: one
    show is a poster, two a diptych, three a triptych, four to six a poster with koma cells, seven
    to twelve a poster on the left page and a koma wall on the right. Shows past twelve print as type
    in the programme strip and are never dropped. The cap is a style row.
  - *Poster-grade art (owner, 1 December 2026).* AniList's largest cover is 460 by 652 pixels, and a
    full-page A4 poster needs about 1,600 on its long edge. Anime art is enlarged at ingest by an anime
    upscaler, and the picture states that its pixels were enlarged and from what size. Full bleed is
    still earned: the enlarged picture must pass the sharpness floor at the size it prints, or it
    prints smaller.
    The enlargement is chosen per picture: flat cel art takes the anime model, which inks clean lines;
    painted key art takes the general model, which keeps the painting. The picture states which.
  - *The autonomous run and its last decisions (owner, 1 December 2026).* A4 leads and the phone must
    still pass; the photo essay is the first News shape the engine builds; display faces may vary by
    movement while the house hand stays; the day's mood is measured; the paper may write short
    templated lines; generated pixels are held in tension with the author's intent and never touch
    journalism. `art-direction.md` §8 states each rule. The paper's picture density target is twice
    the CSS pixel (about 1,600 pixels on an A4 page's long edge), not print's 300 dpi.
  - *Watching prints what aired (1 December 2026).* On the Watching desk an episode that aired by the
    morning outranks a show card. Several episodes of one show since the last edition are one entry. A
    show with no aired episode is a listing: it never takes reading minutes and never takes a row of its
    own on the Watching pages; it may appear in a "coming up" strip set in type, or in More.
  - *The owner's midday answers (1 December 2026).* On a two-show day the Anime room has two rungs: an
    equal diptych and a hero with a smaller second; the material chooses and states why. The thread (one
    story across days, as a timeline) is a regular News shape. A circled frame on a contact sheet marks the
    frame most tied to the story, with a stated reason. The cover carries a picture when one is strong
    enough. A per-edition art-collage cover is a later idea.
  - *The picture is material (afternoon, 1 December 2026).* The owner chose bold, artistic, diverse pages
    curated to their source. A picture is cut, layered, cropped and toned: the figure breaks its frame,
    type stands behind the figure, one picture gives several camera shots, text wraps a figure, banners
    become strips and slants, a numeral is filled with the art. Each move is a building block for every
    desk (`art-direction.md` §9). The paper uses every work of art a source offers. New page types are
    designed by the artist's process (`art-direction.md` §10): references, many thumbnails, three
    finished, an outside critic, then the building blocks. The two-show diptych stays as the safe
    fallback rung. The big numeral states the newest aired episode, and a layout that
    cannot fit falls back to the next one that fits and states why.
  - *Studies are built in the engine when they can be.* Pages are style rows over building blocks,
    so a showcase is first built directly as shapes on real days. A move the shapes cannot yet say
    is sketched in HTML at once and becomes the engine's next work; it is never dropped because the
    engine could not draw it.
  - *Sunday.* Sunday is the weekly magazine: a longer main, the week in review, and one calendar
    of the coming week. The calendar holds the reader's episodes and premieres always, and local
    events ranked by interest; each day carries as many as stay beautiful and legible (about one to
    eight), and "+N more" points to More, which lists everything. Items at the same hour share that
    hour's cell; a busy day takes a wider column; one event from two sources prints once.
  - *Scope.* The engine perfects the current sources (news and long reads, local events, anime,
    YouTube) before new ones; Spotify follows when its plugin exists. TV series, films and sport
    fixtures are later sources, and the composition must accept them as data when they come.
  - *The evening of 1 December (owner).* Edition 1 comes first and its scope is fixed
    (`curated-edition-implementation-plan.md` §0); YouTube and the Local agenda print in it even
    when plain. News is one structure per page and a different shape across pages; the v7 read is
    the target for a picture-led feature, not a template. Foundations come before features: a
    picture's colour, its treatment and a page's rhythm are shared by every desk (ADR-0113); a
    count band holds several candidate forms, so a night of one to twelve shows always has a page
    that fits (ADR-0114); a crop is a shot the picture offers, and the upscaler serves every desk
    (ADR-0116). The owner liked Anime forms A1, A4, A5, A7 and A8 (not A2); they are built after
    Edition 1. A title repeated inside a cover picture is accepted until the paper can read the
    words in a picture. The owner welcomes libraries, models and sources that serve the art: a
    model enters only after it beats the current one on the paper's own pictures, and an anime
    art source keyed by the AniList id (logos, transparent character art, key art, episode stills)
    is the first source after Edition 1.
  - *The night of 1 December (owner and art director).* An item prints once in the edition, and a
    reading page prints only its own article; the stories a reading page no longer carries go to More
    with a reason, unless another page printed them. The edition's length counts only the words printed
    to read (no video time, not More). A preset's name is a reader setting and never prints as the
    day's label. A page's number is drawn last, from its place. The nightly never withholds the paper:
    a missing picture or a broken rule is stated as a finding on the plan, so no page is judged with
    an unknown fault (ADR-0117). An opener that runs to the edge is a shot the picture offers (a wide
    band that keeps its subject), never the whole picture forced to the page's width. A drop cap takes
    its own lines and is sized from the face's capital height. A picture whose words are its subject
    keeps its words: it prints whole, in its own rectangle, and the spare is stated as designed air.
  - *The owner's late answers (1 December).* A News article prints on at most two pages (the
    desk's `page_cap`). The editor cuts it at a paragraph or section boundary on its second page; it
    ends on its end mark, and More states the cut (`article.cut`, the minutes printed and the minutes
    in full). The cut is chosen on the print frame, and the phone prints the same words. Long reads is
    a desk the reader turns on; it is off by default, so every article prints in News. News prints its
    strongest articles as reads and the rest as briefs. A weekday paper is about 25 A4 pages with two
    to six reads; the page budget decides how many, and a story printed as a brief states why. These numbers are one
    edition-shape row in the style, chosen by the reader's paper length; a test changes only the data and
    proves the paper follows. A picture's box in a column takes the picture's own aspect, and a subhead keeps with its
    first lines. A watch desk prints only its own items and never ends in a half-empty text list: its
    count band chooses a form that fills its pages from its own pictures. When an anime has no native
    title, the poster takes the full width. A page's colour reason prints in the colophon, not the
    folio. Edition 1 ships the plain Anime diptych, the calm News read and the tidy cover; the bold
    forms follow it.
    The YouTube desk prints on the dark Watching plane: its first page is the night's feature
    presentation (the strongest video full-bleed, a film title, its running time as an on-screen
    display), and its second page is a wall of screens where each screen's size is its running time.
    No screen prints below a legibility floor; a video under it goes to a strip of short clips with a
    stated reason. The wall is one general form (a wall sized by a fact) that other desks reuse with
    data only. The proof sheet stays as a candidate form for later film work.
  - *A read's last page (owner, 2 December).* The foot of a read's last page may spotlight stories
    that did not make the paper's pages: items from More, from any desk, as a structured band in the
    manner of `mockups/curated-edition/mixed.html` ("Also today"): below the end mark, a rule and a
    kicker that says they come from More, then one to three stories, each with its headline, a blurb
    from its own standfirst or description, and its source and minutes. The band has variations chosen by
    the material (owner, 2 December): compact type-only rows; a spotlight with its own picture and then
    rows, as the Long reads page of `mixed.html` (it adds variety to a page with no picture); or briefs
    side by side. At most one picture per band, and neighbouring bands vary. It is rationed so it never
    feels crowded or reads like advertising: only where a large space would otherwise be empty, a few
    times an edition at most, never on neighbouring spreads, the spotlight at most once an edition. News is already short, so the
    band gives More's stories their moment, not News a second helping. It is structured and not
    overdone: one band per read, last page only, every story with a real blurb, a height ceiling, a
    story spotlighted once and then gone from the More list. The editor's rank chooses; kinship to the
    read's topic breaks a near tie. The band and the article's own picture and pull quote are offers to
    one page-end negotiation (ADR-0121). `art-direction.md` §9 states the rule.
  - *Listening (owner, 2 December).* Music is its own movement, between Watching and Long reads, on a colour-field
    stock taken from the night's strongest sleeve. Its language is the record sleeve: a major album may take a gatefold
    spread, one album its own page, two albums a shared page, singles the record-shop rack; a release's grooves may be drawn
    from its real track durations. The Spotify source adds tracklists, durations and the label; album art is enlarged for
    print and says so. The mockups are the study (`harness-local/review/listening-2026-12-02/`); the engine builds the
    blocks they name.
  - *What the page can draw (owner, 2 December).* ADR-0122: shapes, transforms, clips by shape or by a subject's mask, layer
    order, tone filters and writing mode are the page's vocabulary, and an effect is a recipe in the style. Its acceptance
    test is the atelier page: a cut-out that breaks its panel, layered through other pictures, with type in depth.
  - *Extensibility is the backbone (owner, 1 December).* Every change to a form, a style or a contract
    ships a test that changes only data and shows the paper follows, and a test where a second desk or
    source uses the same form with data only. A shape the engine finds hard to draw is recorded as a gap, never worked around.
- **Every printed story is checked.** A story the editor prints in full shows at least its
  chosen cut; a page other than the paper's last is never more than 25% empty; a story prints
  once.

## 14. Desks (proposed)

**Status: proposed.** The owner chose the direction on 16 November 2026 (plan §8.0, "Desks").
This section is the design; `docs/adr/0092-an-edition-is-a-sequence-of-desks.md` is the
decision, and `docs/mockups/curated-edition/desks.html` is the picture (one edition, A4,
and one phone view). The mockup is hand-placed, as `magazine.html` is: it shows the target,
not a pour.

### 14.1 Three axes

Today an edition has one shape: lead, features, notices, rundown. The paper cannot say "the
news, briefly" and "what is on this week" in two different ways. Three separate things fix
that, and the engine never lets one stand in for another.

| axis | question it answers | who owns it | example |
|---|---|---|---|
| **kind** | What is this item? | The plugin (facts) | article, video, episode, album, event |
| **desk** | How is the paper organised? | The reader (data), with defaults | News, Local this week, Watching, Long reads |
| **format** | How does a desk print? | The style (a section template) | feature, briefing, agenda, watch grid, digest |

A desk is data: a name, a **rule** that says which items belong, a format, a **room** and a
position. A format is a template: the material it needs, its parts in order, its sizes. The
engine chooses nothing by hand: a desk's items come from its rule, and its format decides
how they print.

Two refinements to the first framing, for the owner to judge:

- **A format states what it needs, and a desk is checked against it.** This is §5.3 again,
  one level up. An agenda needs an item with a start time; a watch grid needs a still and a
  length; a briefing needs a title and prints a deck or excerpt if there is one. An item
  that lacks the need does not print in that desk's format: it goes to the digest, with a
  structured reason. A reader can still pick the format by hand; the checker only refuses
  a format whose need no item can meet.
- **The rundown is the last desk.** Section 5.1's two layers still hold: features and the
  rundown, with nothing absent. The rundown is the digest format of an implicit last desk,
  "More". It lists every item that no other desk printed, grouped by the desk it came from.
  With one desk, it groups by kind exactly as it does today.

Rejected: **topics as the desk axis** (Politics, Science, Sport). A topic needs a
classifier, and the model that would supply one is a reserved seam (§7.3,
`docs/extension-seams.md`). A source group is something the reader already chose. A topic
rule can be added later as another rule predicate without a change of shape.

### 14.2 What a desk is

```
desk: { desk_id, name, rule, format, room, position, hidden }
rule: { source_groups: [id] , kinds: [kind] }     both optional; both must match
room: "less" | "usual" | "more"
format: "feature" | "briefing" | "agenda" | "watch_grid" | "digest"
```

- **The rule is a closed set of predicates**: the item's source group and the item's kind.
  No free text, no expression language. A new predicate needs a written reason.
- **An item belongs to the first desk, in order, whose rule matches it.** The desks
  partition the pool. An item that no rule matches belongs to "More". Moving a desk up or
  down can therefore move an item between desks; the settings say so in the one place the
  reader reorders.
- **The partition rule of the editorial plan holds** (`contracts/editorial.py`): each item
  prints once, as a feature, a pairing line, a desk line (a brief, an event, a still, a
  digest row) or a rundown row. A desk's lines are drawn from the same set; the check that
  counts every item once gets one more kind of place and no looser rule.
- **A desk's decisions carry structured reasons**, `{kind: "desk", code, params}`: which
  rule placed an item (`source_group`, `kind`), why a desk is empty (`no_new_items`,
  `no_room`), why it got the room it got (§14.4). No prose.

### 14.3 Where desks come from, and how they change

**Derived once, then the reader's.** When a reader's sources are set up, the engine
proposes one desk for each source group (News, Tech, Video, Podcasts, Writing are the
suggestion groups of the step 6 mockup) and saves it as data. The reader may rename,
reorder, hide, make a desk, give a desk a different format, or set its room. A new source
joins the desk of its group. Re-deriving never overwrites an edit: a desk the reader
touched is marked as theirs, and derivation adds only desks for groups that have none.

**The default format follows what the group holds**, by the kind that most of its sources
emit: video and episodes make a watch grid; events make an agenda; articles whose source
states only an excerpt make a briefing; the rest make a feature desk. The reader sees the
default as the format chosen, not as a rule.

**Settings.** Desks appear in the Sources card of the step 6 mockup (DK0386). Three
controls, each one sentence: *Name* (what the desk is called), *Order* (drag; the paper
prints desks in this order every day), *Room* (less, usual, more: how much of your sitting
this desk may take). A format menu and "Hide" sit behind a desk's row. A reader who ignores
all of them gets the derived desks and a good paper.

**Hidden is not empty.** A hidden desk prints nothing, not even a line, and its items go
to "More". An empty desk prints one line (§14.7).

### 14.4 Room: how the editor shares the minutes

The sitting (5, 20 or 60 minutes) is a budget for **reading**. Only desks that cost reading
minutes share it: feature and briefing. An agenda, a watch grid and a digest cost room on
the page, not minutes (the owner's rule that watching and listening do not count against
the sitting, plan §8.0). Each has its own cap, in rows or cells (§14.6).

The editor takes five steps, in order. The rule is data and its numbers are defaults.

1. **The lead first.** The selector names one lead from any desk, from the items that may
   lead (§12.2: a reading feature, a favourite, the next part of a followed series). The
   lead's minutes are charged to its own desk.
2. **Usual shares.** A desk's usual weight is its room: less 0.5, usual 1, more 2.
3. **The day's factor.** For each desk, `f = clamp(W_today / W_usual, 0.5, 2)`, where
   `W_today` is the sum of the selector's weights for the desk's best few candidates and
   `W_usual` is the same sum averaged over the last 14 editions (1 for a new desk). A busy
   day grows a desk's share. A quiet one gives it back.
4. **Minutes.** Each minutes-costing desk gets `S × (room × f) / Σ(room × f)`, rounded by
   largest remainder. No desk may take more than 60% of the sitting unless it holds the
   lead.
5. **Fill, then return.** Each desk fills its minutes with its best candidates by the
   selector (the engine's existing selection, run once for each desk with its own
   budget). Minutes that no candidate fits are pooled and offered, one candidate at a time,
   to the desk whose next candidate weighs most, until nothing fits.

Why not fixed shares: a desk with nothing to say would hold empty room, and a day with a
great long read could not use it. Why not one pool with no desks: the paper would drift
to whichever source publishes most. The factor is clamped so no day removes a desk and no
day lets one swallow the paper.

The edition shows its split on the contents page (mockup, page 2): minutes for each desk,
and one short reason in the plan's words: `usual`, `heavy_day` (+2), `quiet_day`
(−1), `lead`, `empty`. Each is a structured reason of kind `room`.

### 14.5 Order, and the lead

- **Desks print in the reader's order, every day.** Room changes the pages a desk takes,
  never its place. A reader learns where Watching is.
- **The lead may come from any desk.** It takes the cover and its desk's opener (§12.2).
  Its desk prints it once, as the desk's first item with a line "Lead · on the cover".
  The cover's picture is not repeated: the opener uses the item's second picture or none
  (plan §8.0, 16 November).
- **A desk whose format cannot lead** (agenda, watch grid, digest) never supplies the lead,
  except that a video may lead a watch grid desk as the plan already allows. An event never
  leads.
- **Tempo.** The page order is the desk order, so the editor cannot reorder pages for
  tempo any more. Tempo is the reader's: the default desk order alternates by format
  (briefing, agenda, grid, feature) and the mockup's page stock follows (paper, paper,
  chalk on green, paper). A desk front is a page start; the fill ladder (§12.4) works
  within a desk.

### 14.6 The formats, in page-kit style

A desk starts a page. Its **head** is the same for every format: a 3 px top rule, the line
`Desk N · <format>` and the extent (counts and minutes) at the right, the desk's name
(display 52, with its number in the accent), and one line of what the desk holds. The
running head is `<desk name>` left and `<format>` right. A desk may fill more than one page;
its last page takes rows from its own digest group (the fill ladder's rung "bring in rundown
lines of the same group", read as "of the same desk").

Every format ends with a **why line**: the note block of the page kit, one numbered note
beside the desk's last item, saying the rule and the room in the reader's words.

**Feature** (today's engine, unchanged). Needs: a title and a body or a picture. Parts:
lead or opener, continuation, short, preview, notice, band, pairing, margin notes, all as in
the page kit. Counts: the minutes of §14.4. A desk in this format with one desk in the paper
prints no desk head (§14.10).

**Briefing.** Needs: a title. Uses: the deck or the source's own excerpt, a picture for the
top story only. Parts, in order:

| part | rule |
|---|---|
| top story | The desk's heaviest item. Display 30, deck 17 italic, byline 13.5, a picture at 230 px wide and 4:3 on the right when it has one. |
| briefs | 5 to 9. Two columns, 36 px apart. Each: title (display 19, two lines at most), two lines of the source's words at 14/1.42, then source, when and minutes at 12. A rule below each; no brief splits across a column. |
| more line | One line, `N more from <sources>` and the digest page, when briefs were left out. |

The briefing prints the source's words, cut at a sentence, never rewritten (plan §8.0). A
brief costs one minute and the top story its stated minutes, which is what the sitting is
charged. A briefing with fewer than three items prints as digest rows and says so in its
extent. It never leads; the top story may be the lead, and then it prints as the pointer
line `On the cover · page 1`.

**Agenda.** Needs: an event with a start time and a title. Parts:

| part | rule |
|---|---|
| day head | Display 20 and a rule; the day in the event's own time zone. `Today` as a boxed label on the edition's day. |
| row | Four columns: time (70 px; display 16, with "doors" or "to" in 11.5 below), title (display 16) over its kind (12.5), place (176 px, 13.5), distance (50 px, right, display 13 in the accent when near, grey when far). |
| more line | One line for events outside the window and events with no date. |

Rules. Events sort by start, then title. The window is the next 7 days (a style value) and
a radius (a reader value, default 15 km). An event that has begun is dropped unless the
source states an end later than the edition's time. An event with no start goes to the
digest, labelled `no date`. At most 12 rows on a page; an agenda that needs more takes a
second page with its day heads repeated. An agenda costs no minutes.

**Distance needs two things the product does not hold today** (§14.10): a home place for
the reader and a position for the event. Until both exist the distance column is absent,
not empty, and the radius rule is off. The row prints time, title, kind and place only.

**Watch grid.** Needs: a still (or a placeholder from the kind) and a length when the
source states one. Parts:

| part | rule |
|---|---|
| cell | A 16:9 still with a play mark and the length on it (display 11.5), then a series or topic label (display 11.5, caps, soft), title (display 17, two lines), creator and when (12.5). |
| grid | Three columns, 22 px apart, 26 px between rows. Cells come in threes: 3, 6 or 9. A row is never ragged. |
| episodes | A table below the grid for followed series: title, part `N of M`, length. |
| more line | One line, as in the briefing. |

A watch grid costs no sitting minutes; it prints its total time apart (`2 h 14 min`). A
video with no length prints without a badge. A favourite is marked with its star beside the
creator. It is drawn on the dark stock when the day's page rhythm needs it (a style choice,
not a rule).

**Digest.** Today's rundown: group head, count, rows aligned to the page kit's grid (§12.1).
It is the format of "More" and the fallback of every format that cannot print an item. A
reader may make any desk a digest.

### 14.7 The contents page

The contents page lists desks, not items. One row for each desk that has material: number,
name, format, one line of what it holds, and its page. A desk that is empty prints **no row**;
the quiet desks share one discreet furniture line (`Listening and Reading are quiet today`),
built from each desk's structured reason (`desk/empty/no_new_items`, with the date of the
last item), and the desk's room goes to the others. *(Owner, 18 November 2026: repeated
empty rows read as placeholders and cost the reader attention they do not repay — index
the active day, note the quiet once.)* A desk with items but no room says `no_room` and its
items go to "More". Below the list, the page prints the minutes for each desk and why
(§14.4), and one note on why the order is the reader's. A page ends with an intentional foot
margin, preserved by cutting lower-priority rows, never by filling to the last pixel.

### 14.8 The editorial plan and the style

**Editorial plan.** `EditorialPlan` gains `desks: list[DeskPlan]`. A `DeskPlan` holds the
desk id, name, format, the ordered ids of its items, the ids of its features, its room
(`usual_minutes`, `given_minutes`), and its reasons. `lead`, `features`, `order`, `pairings`
and the rundown stay where they are; a `DeskPlan` points at them. The partition validator
counts each item once across features, pairings, desk lines and rundown rows. The schema
version is raised (ADR-0088 rule 9). A plan without desks is one desk (§14.10).

**Style.** `Style.sections` are the feature format's section templates today. The style
gains `formats`, a map of the five names to templates of the same kind (blocks, sizes,
gaps), so a second style may print a briefing its own way with no change to the selector or
the composer. New blocks: `brief`, `top_story`, `day_head`, `agenda_row`, `watch_cell`. The
page-plan contract is unchanged in shape; whether the six primitives can draw a three-column
grid is checked first (§14.10).

**Facts.** The facts contract has no `event` kind today (`ItemKind` lists article, episode,
video, album, track, podcast, upcoming) and no place. It needs `event` and a `place`
string, and `When.kind = "starts"` already exists. The AllEvents plugin states `starts_at`,
`date_text`, `location` and `timezone` in its payload; the facts builder reads them.

### 14.9 The phone

One column, at the phone's type scale (§8.0: 93% text, 75% display). The briefing is
already one column of briefs. The agenda row becomes three lines: time and title, kind,
place; the distance moves to the first line's right. The watch grid becomes two columns. A
desk front is a page start there too. The mockup shows the agenda (the hardest case).

### 14.10 Migration and what stays the same

- **Today's edition is one desk, in the feature format**, with the rule `any item`, and the
  implicit "More". Nothing else changes. With one feature desk the page prints no desk
  head and no desk number: the cover, the contents, the features and the rundown are
  today's pages. The proof is a parity test: each existing fixture edition, wrapped in one
  desk, produces the same page plan as today except for the schema version.
- **Unchanged:** the facts' authorship (§2.10), the selector's weights, the reasons, the
  page kit's blocks and type, the pour and the fill ladder, the stored page plans
  (ADR-0089), the reader's four choices, the lead rule.
- **Old editions** were dropped at the cut-over (plan §8.0); there is nothing to migrate in
  the store.

### 14.11 Open, for the owner

1. **Source groups do not exist as data.** A source has no group. The step 6 mockup has
   suggestion groups and the old layouts had `tags` and `groups` that expire with them.
   Desks need a source's group stored on the source (or a `source_groups` table with the
   reader's own names).
2. **Distance** needs a reader's home place and an event position. Neither is in the product.
   Options: a place setting and geocoding at ingest, or no distance and a city filter only.
3. **Do excerpts print as briefs?** The plan says an excerpt is a rundown line or a notice.
   A brief is neither; it is the source's own words, short. Recommended: yes, in a briefing
   desk only.
4. **A grid primitive.** If a watch grid cannot be drawn with the existing six primitives,
   a seventh needs its written reason (plan §9).
5. **Contracts have no real corpus proof yet.** The mockup is hand-placed. The first
   build step pours a real day into desks before the contract is frozen, as step 0 did.

## 15. The spread grammar

*(owner approved the direction, 16 November; mixed spreads, no wasted white space, the grid
holds)*

A spread is two facing pages. One piece leads it. A cast supports the lead. These rules turn
a day of items into spreads. They must hold on every day: a quiet day, a heavy day, a day
with no pictures. Each rule states its number. Each check names the judge that proves it, or
says that a reader proves it.

### Order and departments

1. **The reader's order.** Sections print in the order the reader set. A section opens on a
   line: its name, today's count, and its minutes. The line sits at the top of the page where
   the section starts, beside the running head. No section gets a divider page.
   *Check:* `rhythm.divider` fails a page that names no item and prints no front matter.
2. **A section that starts takes a page.** A short section shares its spread with the next
   section. Listening may share with Long reads. A desk with nothing new prints one line.
   *Check:* the spread passes only if one page carries the dominant (rule 3).

### One dominant, two sizes

3. **Every spread has one dominant piece.** Dominance is scale, not count. The dominant is the
   largest landscape picture at 800 px or more, else the largest type block at 42 to 52 px.
   *Check:* `rhythm.dominance` needs the largest block to be 1.8 times the next. The squint
   test reads the same ratio from the drawn page.
4. **The cast prints at two sizes or more.** One second piece runs at 24 to 30 px. Three to
   five rows run at 15 to 20 px.
   *Check:* `rhythm.cast_sizes`, with size bands at 0.5, 0.25 and 0.1 of the dominant's area.
5. **No three blocks of one size in a row.** No page prints only one kind of block.
   *Check:* `rhythm.run` (limit 3). `rhythm.single_kind` fails a page of three or more tiles,
   or three or more rows, and nothing else.

### The day's own material

6. **A picture prints at its native width.** It is never upscaled. A still below 600 px is
   inset on the page, not full-bleed. A picture the pipeline cannot vouch for prints type
   instead, and the page states which refusal it took: no address, a file the run refused, a
   writer's headshot, a void, a beacon, or a source past 4096 px that the 3 MB decode ceiling
   left unmeasured. The last is a size no plate draws, not a judgement about the file.
   *Check:* the box check proves the frame; `facts.picture_px` proves the size; a page that
   printed type where a still was asked for states `fit.still_refused` with the refusal's code.
7. **A video lead carries the play mark and the length on the still.** No other line repeats
   the length. Its title steps back to 30 to 34 px, because the still is key art.
   *Check:* the picture primitive states `play` and `badge`. A second length on the page is a
   defect at review.
8. **A picture on the cover is not repeated inside.** The inside page continues the lead as
   type: title, byline, and the source's own paragraphs.
   *Check:* the cover's picture id against the body pages, at review.
9. **A headline is never cut.** The title box takes the row's longest title: four lines for a
   brief, three for a video row, two for a rundown line. An item whose title cannot fit is
   replaced by one that fits. A sub-editor rewrites a headline. This grammar cannot rewrite,
   so it chooses.
   *Check:* the grid check counts `titles_cut` from the drawn scroll size. The target is zero.
10. **A brief prints a whole standfirst.** It ends on a full stop. It is the item's own
    `facts.brief`, else its deck, else its first clean sentence. A standfirst that reads as
    site furniture, or that opens on a pointing pronoun, disqualifies the item.
    *Check:* no brief ends in an ellipsis, and every brief prints at least two full lines.
11. **A meta line is never cut.** Drop the author first. Then drop the outlet. Keep the
    minutes. Print the outlet's own name from `ItemFacts.source_name`, never the stored label.
    *Check:* the grid check counts `meta_cut`. The target is zero.
12. **A type-led lead needs 18 px body at the full measure.** Below that size the page reads
    as texture, and the lead no longer leads.
    *Check:* the size of the article block against the squint ratio of rule 3.

### Filling and the grid

13. **A page is full.** Each column of the body box prints to 92 percent of its height or
    more. No empty band is taller than three body lines, 72 px. The cover and the end page may
    keep air. The caption names that air. Fill comes from the day's material: briefs with their
    own line, decks, further episodes, more rundown rows. A picture is never stretched, a box
    is never padded, and body type is never enlarged to fill.
    *Check:* the fill judge states each column's fill and the widest empty band, in body lines.
14. **The grid holds.** (a) The cells of a row share one height. Their top rules, first title
    baselines and foot rules agree within 1 px. (b) The byline sits at the cell's foot. (c) A
    cell never grows: its title box and its brief take the set line count. (d) A grid is always
    full. The count fills every cell, or the last item spans the row and takes its picture, or
    the block changes arrangement to one large and two stacked. An empty cell is a defect.
    (e) Every repeated structure obeys this rule: briefs, video rows, rundown lines, the
    cover's also-today, the contents list. A head sits directly over its cells, within one body
    line.
    *Check:* the grid judge measures, for each row, the spread of top rules, first title
    baselines, foot content and foot rules, plus the count of empty cells. The targets are
    1 px, 0 empty, and a head gap of 24 px or less.

### The staged grammar (round 10)

Round 10 replaced the tile/brief stride with a staged grammar, from a diagnosis verified
against the code: the stride was the checkerboard, `rhythm.run` punished a cohesive group, a
caption inside a plate split the visual field, and no vertical spine existed in a
one-dimensional band stack. **(owner)** A page's staging follows its material. The plan
names the archetype and the fact that dispatched it.

**The Screening Room.** The Watching desk's page. The number one ranked video takes the
marquee, as a still or as type when its still is refused, and the rank never demotes it.
Every other video prints as a numbered row of a program slate at the full measure. A video
never enters an article's brief block. *Check:* the marquee is rank one and carries `play`;
no video prints in a brief or a row summary; every slate row is numbered and spans the
measure.

**The Exhibit.** One contiguous plate, from two deterministic triggers: a story with three or
more undrawn stills, or a creator suite. The plate draws as one frame of parts — an anchor
and two stacked frames in the triptych — and its captions are keyed to it in an index rail,
so text never fragments the visual field. A drawn registry records what the plate printed, so
a still is not drawn twice. *Check:* `exhibit.staged` names the trigger on a trigger day and
prints zero on a quiet or pictureless day. The phone linearizes the plate.

**The Vertical Spine.** Columns flow independently to one shared datum, the heft law's datum
(§12.4), and a page carries at most three regions. The anchor column carries the lead; the
digest rail carries homogeneous rows. The phone linearizes the columns into one order.
*Check:* the walk test and the fill judge; a column that stops above the datum is a hole.

Across the 13 days: `[r10 completion measures: N]` Screening Room pages,
`[r10 completion measures: N]` Exhibit plates, and `[r10 completion measures: N]` Spines.

**The Law of Modular Purity.** Kinds mix between regions, never inside one. A region is one
kind and one rhythm, and a plate or a filmstrip is one compound mass, judged as one
(`critic/piece.py` keys it by its group id). This answers `rhythm.run`'s old punishment of a
cohesive group: the group is the unit, not the item. *Check:* a region that mixes two kinds
fails; a compound mass is exempt from item-level `rhythm.run`.

**The feature-well stage.** One per edition, interior, never on the cover or the last page. A
stage tint marks it, and both Looks stage one, each in its own temperature: the tint is the
style's own. *Check:* `layout.stage_tint` names the stage and its page; a second stage in one
edition is a defect.

**The perceptual critic's four eyes.** The critic reads the drawn page four more ways: a cell
hole (dead air inside a cell past 48 px), a checkerboard (two-cell bands whose still
alternates sides, the zig-zag), a compound group (a plate or a filmstrip read as one mass),
and spread counterpoint (facing pages, where a dense page faces an anchor page). Each is
measured both ways before it is adopted. The stated reading is a limit reason and the last
rank key, so no clearer page is bought with it. The failing reading is adopted only where the
measurement shows that it does not collapse the corpus. The crowd floor's failing reading is
the recorded dead end: fullstory fell from 13 pages to 11, and the pass share from 0.40 to 0.25.

### The judges

- **`critic/rhythm.py`** reads the page plans. It applies rules 1, 3, 4 and 5 through the five
  codes above. It is the outside judge of the composer. It states four numbers, most important
  first: the share of spreads that pass every check, the share whose reader can get in, the
  share whose entry no rival claims (clarity), and minus the share whose opener page is a cast
  of equals. The arrangement search ranks the first, then the edition's cost, then the other
  three, so a clearer page never buys a looser one. The entry and the clarity are stated and
  never failed: `Spread.entry` names the piece the eye enters by (the largest still, else the
  largest block), and `Spread.contested` says whether a rival still or a larger title claims it.
  The cast of equals is stated too: `Spread.stated` carries `rhythm.equal_cast` for an opener
  page whose pieces stand at one size with none at 1.8 times the next (`critic.piece.equals`),
  which is the page the eye hops across (the owner, 19 November, on the live day's News grid).
  The search pays for it last, so it decides between two papers that agree on everything else.
- **The box check** reads the drawn page. It fails any element past the body box or the page
  box, on paper and on the phone pages.
- **The squint test** blurs each page and measures dark masses against the page's own field. A
  green stock page is not a page of ink. It proves rule 3 on a drawing.
- **The fill judge** (rule 13) states each column's fill and the widest empty band.
- **The grid judge** (rules 9, 11 and 14) states row alignment, empty cells, head gaps, cut
  titles and cut metas.
- **Pacing** plots ink for each page in page order. A paper that never changes pace has a flat
  plot. Spread averages hide the alternation, so the plot uses pages.

### The round's judge

Round 10 is judged on 13 days at a4 and on the phone, against the owner's bar:

| measure | bar | round 10 |
|---|---|---|
| completeness | 100% | `[r10 completion measures: N]` |
| `titles_cut` | 0 | `[r10 completion measures: N]` |
| `meta_cut` | 0 | `[r10 completion measures: N]` |
| zig-zags | 0 | `[r10 completion measures: N]` |
| `contested` | 20 or fewer | `[r10 completion measures: N]` |
| rhythm pass, live-refetched | 0.60 or more | `[r10 completion measures: N]` |
| rhythm pass, heavy | 0.60 or more | `[r10 completion measures: N]` |
| `exhibit.staged`, quiet and pictureless | 0 | `[r10 completion measures: N]` |

The bar uses the same page-plan primitives, so it asks for no frontend contract break.

### Known limits

- **The squint cannot see type as a mass.** A type-led page scores low on the squint even when
  its lead is twice the size of its cast. Rule 3's size test passes the page. Rule 12 exists
  because of this limit.
- **`rhythm.py` reads plans, not drawings.** It cannot judge a mockup that is drawn as HTML.
  A run needs the engine's page plans.
- **The fill and grid judges read a browser.** They measure the drawn page at one width and
  one font scale. A print proof must repeat them.
- **Two page halves can stay below 92 percent.** The grammar allows this only when the caption
  names the air, and the reviewer must record it.
- **A cast of equals is answered by a crown the rank must buy.** The judge states the opener
  page's field of equals (`rhythm.equal_cast`, a limit reason, never a failure), and the rank
  charges it as its last key, so no clearer page is ever traded for it. When the charge
  stands, the search's third step asks one department at a time to crown the lead its equal
  form printed first, and keeps the crown only when the cast penalty falls, the pass share
  does not, and the paper ranks strictly better on every earlier key (`flow/crown.py`; the
  `layout.desk_crowned` reason names the crowned lead and the companion whose brief was held
  to one line to keep the band's height). Two levers keep the change spread-local: the trial
  is scored at the incumbent's step, and the crowned band keeps the equal form's second cell,
  so only the crowned page moves (`evidence/dk0418/levers.log`). Measured on the corpus's 14
  plans (`evidence/dk0418/corpus.py`): 3 crowns accepted, 8 refused by the rank guard (the
  live day's second cast among them, refused because it would have cost clarity), 2 legacy
  casts the crown cannot answer, and the other 11 plans byte-identical.
- **The pacing plot is a signal, not a target.** A flat plot starts a review. It never sets a
  number to tune.
