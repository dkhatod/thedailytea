# The curated edition: a fresh design, part one

**Status:** proposal, November 2026 (TASK-DK0363). Not a contract, not an ADR, and not
implemented. It records a design conversation with the owner.

**This design starts again on purpose.** The owner asked for a new direction that is not
derived from the earlier composition designs. It does not cite them and does not reuse
their vocabulary. The hard invariants in `AGENTS.md` still apply. An accepted ADR stays in
force until a new ADR replaces it.

**Part one** covers the feel, the shape of an edition, the reader's choices, and how the
engine selects. **Part two**, the look and the layout, is not designed yet.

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
- **Full.** The whole article prints, or the item stays in the rundown. There is no
  preview. **(owner: some readers want this)**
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

- **Is it correct?** Every item is in the rundown. Every feature has a reason. No printed
  word is absent from the source. The features fit the sitting's minutes.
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
| more than one engine | Present. Two engines exist behind a switch on each paper, with a recorded fallback. |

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

