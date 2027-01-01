**TL;DR:** archived 17 December 2026 from `docs/archive/curated-edition-design-2026-11.md` §13: the owner's November 2026 build decisions, history not contract — [amendment 10](../adr/0088-amendment-10-the-edited-paper.md) and [amendment 12](../adr/0088-amendment-12-what-the-paper-printed.md) own today's edited-paper rules.

# Curated edition design — §13 Decisions for the build (archived)


Made by the owner on 13 November 2026, after approving `magazine.html` as the target.
**(owner)**

- **The mockup is the target.** `docs/archive/curated-edition-page-kit-2026-11.md` specifies it.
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
    ([curated design](curated-edition-design-2026-11.md#16-the-edition-1-milestone-owner-1-december-2026));
    YouTube and the Local agenda print in it even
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
