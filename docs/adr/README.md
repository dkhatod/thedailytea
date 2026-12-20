# Architecture decisions — routed by the question you are asking

**TL;DR:** 231 decision records routed by question — start at the question table; a status is the first word of the page's Status bullet; a proposal is not approval.

231 ADRs, one page. Start at the question, not the number: a lane that needs to know whether a
page may refuse to place a story should not grep 231 headings, and it should not have to know that
the answer is called "the page negotiates with its material".

**How to read a status.** There is **no machine-readable status field** (measured 14 Dec: 0 files
have one). The status is the first word of the page's own `- **Status:**` bullet — 207 pages print
one, 24 print none, 41 are a single word (`accepted`, `proposed`, `expired`, `draft`, `tracked`)
and 166 are prose that begins with it (`accepted, with revisions 2026-10-09; superseded …`). So
read the first word as the status and the rest as the date and the reason. This page does not
rewrite the other 230 files to change that: the prose status is the record of *when* and *why* a
decision moved, and a field would have to be back-filled by a lane editing every open branch.

**Adding an ADR.** Write the file as usual, then run `uv run python scripts/adr_index.py --write`.
The list below is generated from `docs/adr/*.md` — not typed — so a new ADR cannot be missed;
`--check` fails and names any ADR that is on disk and not reachable from this page.

**The six questions.** Each row is `question → ADR`. A row appears under the question a lane
arrives with, which is not always the title's wording.

<!-- BEGIN GENERATED: every ADR, by section — scripts/adr_index.py --write -->
### What can go wrong

- a section opening or a page limit fails: what does the composer do? → **ADR-0051** — Section openings and page-limit failures
- is a missing fact an absence, and does it carry a reason? → **ADR-0124** — A fact is present, or it is absent with a reason and a re-fetch *(proposed)*
- is absence UNKNOWN, and is a vacuous edition allowed to print? → **ADR-0194** — absence is UNKNOWN, and vacuity is not a block
- what happens to a body kind nothing can measure? → **ADR-0040** — Every body kind is measured, or it is refused loudly *(prose)*
- when are the edition's invariants checked, and what may they cost? → **ADR-0117** — The edition's invariants are checked once, last, and never cost the reader a paper

### How the page is composed

- what is the unit of layout? → **ADR-0011** — Pages are the unit of layout *(prose)*
- who owns the page? → **ADR-0013** — The composer owns the page *(prose)*
- how are pagination and pointer resolution staged? → **ADR-0012** — Pagination and pointer resolution are composer stages *(prose)*
- how is a placed page measured? → **ADR-0016** — Measure the blocks that a placed page actually renders
- how is a page columned, and how is media grouped? → **ADR-0017** — The page is columnar, and media is grouped in panels
- do sections share the page above them? → **ADR-0018** — A sheet is a sheet — sections share the page above them
- does a teaser point at the story inside? → **ADR-0020** — A front-page teaser points at the story inside
- what is the composer's page made of? → **ADR-0032** — The composer's page is one cursor, and its modules are four *(prose)*
- how many pages may a section take? → **ADR-0033** — A section's pages are a budget it honours *(prose)*
- does the page negotiate with its material, and who wins? → **ADR-0121** — The page negotiates with its material — the material offers, the layout asks, the choice states why

### What the gate may block

- which end-to-end run is a gate, and when does it run? → **ADR-0034** — E2E is a smoke gate on push and a full run at night *(prose)*
- what does the signup endpoint promise? → **ADR-0006** — Signup endpoint contract
- what does login throttle, and what does the Origin check refuse? → **ADR-0007** — Login, logout, login throttling and the Origin check
- which persistence style is the one the gate checks? → **ADR-0008** — Persistence — SQLAlchemy Core expressions with mirrored table definitions
- what contract does reader presentation answer to? → **ADR-0015** — Replace reader presentation and preference contract
- may the shared fetch layer render stealthily? → **ADR-0036** — Stealth render capability in the shared fetch layer

### How a lane works

- is the harness a package, and how is its shape discovered? → **ADR-0189** — 0189 — The harness is a package, discovered by data, with a measured shape *(proposed)*
- what does a placement-aware full-story claim hold? → **ADR-0052** — Placement-aware full-story claims
- what may a claim row read, and in which language? → **ADR-0088** — amendment 03: a type role states small caps and tracking
- may a section claim the source's platform? → **ADR-0143** — A section can claim the source's platform *(prose)*

### What was ruled and reversed

- which ambition stands while its prescription became an experiment? → **ADR-0071** — a composition stance — a proposal, not a template *(prose)*
- what did the vocabulary decisions add, and what replaced them? → **ADR-0072** — amendment 01: the vocabulary, decided from the slice *(prose)*
- when is a divider deleted, and when does a picture print once? → **ADR-0075** — A repeat prints, unless that occurrence proves itself a divider *(prose)*
- what did the link-evidence and caption amendments change? → **ADR-0010** — amendment 01: link evidence is preserved, and it is version-significant *(prose)*

### How money and privacy are handled

- where do plugin secrets live, and what is write-only? → **ADR-0014** — Reader state — preferences, reads, and highlights *(prose)*
- how is stored reading discovered without crossing accounts? → **ADR-0028** — Account-scoped discovery of stored reading
- whose are the section defaults and their prices? → **ADR-0100** — amendment 01: section defaults, their prices and their rows are style
- how does breadth price a story? → **ADR-0134** — A stated topic claims a section, breadth prices a story, and a method earns a page *(proposed)*

### Everything else (210 ADRs, by number)

Routed by nobody yet, and listed anyway: this list is generated from the directory, so an ADR added tomorrow appears here without anyone remembering to add it.

- **ADR-0001** — Username is the primary identifier; email is optional — Username is the primary identifier; email is optional
- **ADR-0002** — Repository scoping is enforced at construction — Repository scoping is enforced at construction
- **ADR-0003** — Schema review — ownership split, scoped indexes, URL dedupe, queue hygiene — Schema review — ownership split, scoped indexes, URL dedupe, queue hygiene
- **ADR-0004** — The database schema has one source of truth — The database schema has one source of truth
- **ADR-0005** — One baseline, and the long-term schema fixes — One baseline, and the long-term schema fixes
- **ADR-0009** — amendment 01: a manual press composes the pool as it stands, and a background ingest finishes the refresh — amendment 01: a manual press composes the pool as it stands, and a background ingest finishes the refresh
- **ADR-0009** — Substack sources, the fetch layer, ingest, and refresh-before-compose — Substack sources, the fetch layer, ingest, and refresh-before-compose
- **ADR-0010** — amendment 02: a figure keeps its caption, and a body picture states where it sits — amendment 02: a figure keeps its caption, and a body picture states where it sits
- **ADR-0010** — Full-text articles — structured body blocks in the RSS plugin and editions API — Full-text articles — structured body blocks in the RSS plugin and editions API
- **ADR-0013** — Per-source RSS extraction settings, and config identity vs. settings — Per-source RSS extraction settings, and config identity vs. settings
- **ADR-0014** — Source settings from the plugin config schema, and write-only secrets — Source settings from the plugin config schema, and write-only secrets
- **ADR-0019** — A section finishes its stories — A section finishes its stories
- **ADR-0021** — A picture prints at its own size, and a big one breaks the text — A picture prints at its own size, and a big one breaks the text
- **ADR-0022** — Remove the username maximum length — Remove the username maximum length
- **ADR-0023** — Skipping onboarding creates a default first paper — Skipping onboarding creates a default first paper
- **ADR-0024** — The In Brief rail prints at the 13 px step, clipped in the face it draws — The In Brief rail prints at the 13 px step, clipped in the face it draws
- **ADR-0025** — A notebook note is identified by its id, never by its title — A notebook note is identified by its id, never by its title
- **ADR-0025** — Re-arm page turns on a distinct wheel push — Re-arm page turns on a distinct wheel push
- **ADR-0026** — Notebook appearance belongs to the account; layout belongs to the device — Notebook appearance belongs to the account; layout belongs to the device
- **ADR-0026** — Private account profile and local avatars — Private account profile and local avatars
- **ADR-0027** — Notebook source inspection preserves version identity — Notebook source inspection preserves version identity
- **ADR-0029** — Edition detail exposes item identity for annotations and the notebook — Edition detail exposes item identity for annotations and the notebook
- **ADR-0030** — A note remembers which comments it set aside — A note remembers which comments it set aside
- **ADR-0031** — Notebook pin mutations reconcile by intent, not by overwrite — Notebook pin mutations reconcile by intent, not by overwrite
- **ADR-0035** — Saved-reading search defaults to printed reading — Saved-reading search defaults to printed reading
- **ADR-0037** — An item's own time axis — An item's own time axis *(expired)*
- **ADR-0038** — One authoring vocabulary, and a structured layout editor — One authoring vocabulary, and a structured layout editor *(prose)*
- **ADR-0039** — Looks and facets — Looks and facets *(prose)*
- **ADR-0041** — Spare space takes holdovers, then whole fillers; never more pages — Spare space takes holdovers, then whole fillers; never more pages *(prose)*
- **ADR-0042** — Density and arrangement come from looks, widths and presets — Density and arrangement come from looks, widths and presets *(prose)*
- **ADR-0043** — A `substack` plugin that skips paid posts — A `substack` plugin that skips paid posts
- **ADR-0043** — The paper settings surface — The paper settings surface
- **ADR-0044** — A block's height is a share of the page — A block's height is a share of the page *(prose)*
- **ADR-0044** — A paper says why it is late or missing — A paper says why it is late or missing *(proposed)*
- **ADR-0044** — A reader's own Substack login brings paid posts in full — A reader's own Substack login brings paid posts in full
- **ADR-0045** — 0045 — A contents block points at what the paper prints later — 0045 — A contents block points at what the paper prints later
- **ADR-0045** — AniList sources: new episodes, coming up, and trending — AniList sources: new episodes, coming up, and trending
- **ADR-0046** — 0046 — A source's tags replace the item-kind filter — 0046 — A source's tags replace the item-kind filter *(expired)*
- **ADR-0046** — YouTube sources keep everything YouTube says about a video — YouTube sources keep everything YouTube says about a video
- **ADR-0047** — 0047 — A quiet section says so on the page, and the preview answers three questions — 0047 — A quiet section says so on the page, and the preview answers three questions
- **ADR-0048** — 0048 — The paper prints an index line, and it yields to the news — 0048 — The paper prints an index line, and it yields to the news
- **ADR-0049** — Paginated search for paper settings — Paginated search for paper settings
- **ADR-0050** — Block source selection and section caps — Block source selection and section caps
- **ADR-0053** — Invariant space for a Contents block — Invariant space for a Contents block
- **ADR-0054** — Split the compose service at its seams — Split the compose service at its seams
- **ADR-0055** — Reconcile edition migration history and status — Reconcile edition migration history and status
- **ADR-0056** — Release a duplicate cut that guarded nothing — Release a duplicate cut that guarded nothing
- **ADR-0057** — Split the walk at its placement strategies — Split the walk at its placement strategies
- **ADR-0058** — Hash rendered item content — Hash rendered item content
- **ADR-0059** — A block's spare slots come from the archive, and never from the window's place — A block's spare slots come from the archive, and never from the window's place
- **ADR-0060** — No filler, and holdovers stay a design note — No filler, and holdovers stay a design note
- **ADR-0061** — A refused request is not an unreachable host — A refused request is not an unreachable host
- **ADR-0062** — Account weather preferences — Account weather preferences
- **ADR-0062** — Reader page limit and complete stories — Reader page limit and complete stories
- **ADR-0063** — Account appearance preference — Account appearance preference
- **ADR-0063** — Preserve source body indices when removing a plate — Preserve source body indices when removing a plate
- **ADR-0064** — A page may end short, and a voice is judged by its reasons — A page may end short, and a voice is judged by its reasons
- **ADR-0065** — Summary placements are pointers, not printings — Summary placements are pointers, not printings
- **ADR-0066** — A look may vary type and plate treatment — and a geometry-changing look recomposes — A look may vary type and plate treatment — and a geometry-changing look recomposes
- **ADR-0067** — A device is a page shape with its own measured rows — A device is a page shape with its own measured rows
- **ADR-0068** — Suspected source boilerplate is not promoted, but it is not dropped — Suspected source boilerplate is not promoted, but it is not dropped *(expired)*
- **ADR-0069** — Recipes for users, code for operators — Recipes for users, code for operators
- **ADR-0070** — A body prints only when the paper can prove it is the whole post — A body prints only when the paper can prove it is the whole post
- **ADR-0071** — · Amendment 01: the ambition stands; the prescription becomes experiments — · Amendment 01: the ambition stands; the prescription becomes experiments *(prose)*
- **ADR-0072** — amendment 02: a justified image promotion — amendment 02: a justified image promotion *(prose)*
- **ADR-0072** — amendment 03: non-consuming devices — amendment 03: non-consuming devices *(prose)*
- **ADR-0072** — amendment 04: the grid is the box's, per role — amendment 04: the grid is the box's, per role *(prose)*
- **ADR-0072** — the composition architecture — decided: build alongside (C) — the composition architecture — decided: build alongside (C) *(prose)*
- **ADR-0073** — the printed page is the witness — the printed page is the witness *(prose)*
- **ADR-0074** — the picture pays, and a cue names the block it sends you to — the picture pays, and a cue names the block it sends you to
- **ADR-0075** — amendment 01: a divider is deleted wherever it appears — amendment 01: a divider is deleted wherever it appears *(prose)*
- **ADR-0075** — amendment 02: a picture prints once, and a divider is evidence — amendment 02: a picture prints once, and a divider is evidence *(prose)*
- **ADR-0075** — amendment 03: suppress repeated pictures without calling them dividers — amendment 03: suppress repeated pictures without calling them dividers
- **ADR-0076** — amendment 01: a selector is not a kind, a choice is not an outcome, and the answer is typed — amendment 01: a selector is not a kind, a choice is not an outcome, and the answer is typed *(prose)*
- **ADR-0076** — A block's settings describe intent; the look, width and height are the composer's — A block's settings describe intent; the look, width and height are the composer's *(prose)*
- **ADR-0077** — a name nothing calls is a gate, not a finding — a name nothing calls is a gate, not a finding *(prose)*
- **ADR-0077** — amendment 01: the sweep proves a missing reader, not unreachability — amendment 01: the sweep proves a missing reader, not unreachability
- **ADR-0077** — Bind weather preference writes to the originating session — Bind weather preference writes to the originating session *(draft)*
- **ADR-0077** — Every Substack link a reader copies follows the right publication — Every Substack link a reader copies follows the right publication *(proposed)*
- **ADR-0078** — a look is chosen by what the item carries — a look is chosen by what the item carries *(prose)*
- **ADR-0078** — Google News sources print headlines with their coverage — Google News sources print headlines with their coverage *(proposed)*
- **ADR-0079** — A trailer block is decided on its own text, and a run is not a judgement — A trailer block is decided on its own text, and a run is not a judgement *(prose)*
- **ADR-0080** — A repeat states the block it repeats, and a page cannot invent the association — A repeat states the block it repeats, and a page cannot invent the association *(prose)*
- **ADR-0081** — A voice is a face and an alignment, not a scale — A voice is a face and an alignment, not a scale *(prose)*
- **ADR-0082** — the composer flag, and the plan stored beside the layout — the composer flag, and the plan stored beside the layout *(prose)*
- **ADR-0083** — A split block's pieces reach the reader as written pieces — A split block's pieces reach the reader as written pieces *(prose)*
- **ADR-0084** — A page states its head once, and a boundary may locate but not outrank — A page states its head once, and a boundary may locate but not outrank *(prose)*
- **ADR-0085** — A publisher's promotion is not the paper's content — A publisher's promotion is not the paper's content
- **ADR-0085** — amendment 01: An advertisement's picture is the same class as its text — amendment 01: An advertisement's picture is the same class as its text *(prose)*
- **ADR-0086** — a pin is this paper, decided by the owner and remembered — a pin is this paper, decided by the owner and remembered *(expired)*
- **ADR-0087** — a page holds placements, not an item — a page holds placements, not an item *(prose)*
- **ADR-0088** — amendment 04: the Look is the paper's palette and its cover family — amendment 04: the Look is the paper's palette and its cover family
- **ADR-0088** — amendment 05: a cast of equals is answered by a crown the rank must buy — amendment 05: a cast of equals is answered by a crown the rank must buy
- **ADR-0088** — amendment 06: a page is a staged grammar, and the reader's path is law — amendment 06: a page is a staged grammar, and the reader's path is law
- **ADR-0088** — amendment 07: version source-chrome facts — amendment 07: version source-chrome facts
- **ADR-0088** — amendment 08: state an exhibit that cannot fit — amendment 08: state an exhibit that cannot fit
- **ADR-0088** — amendment 09: make curated the only composition engine — amendment 09: make curated the only composition engine
- **ADR-0088** — amendment 10: the edited paper — amendment 10: the edited paper
- **ADR-0088** — amendment 11: one art-direction record per edition — amendment 11: one art-direction record per edition
- **ADR-0088** — amendment 12: what the paper printed — amendment 12: what the paper printed
- **ADR-0088** — amendment 13: one honest editorial cut — amendment 13: one honest editorial cut
- **ADR-0088** — amendment 14: what an event carries — amendment 14: what an event carries
- **ADR-0088** — amendment 15: one form authority, five capabilities — amendment 15: one form authority, five capabilities
- **ADR-0088** — amendment 16: one judge of the edition's shape — amendment 16: one judge of the edition's shape *(tracked)*
- **ADR-0088** — amendment 17: every placed picture states its scale — amendment 17: every placed picture states its scale
- **ADR-0088** — amendment 18: the art ground and one franchise identity — amendment 18: the art ground and one franchise identity
- **ADR-0088** — amendment 19: a form contributes pages to the paper — amendment 19: a form contributes pages to the paper
- **ADR-0088** — amendment 20: role cut windows (draft) — amendment 20: role cut windows (draft) *(prose)*
- **ADR-0088** — amendment 22 — one picture fact family — amendment 22 — one picture fact family *(prose)*
- **ADR-0088** — amendment 23: FormRoute is the one seam — amendment 23: FormRoute is the one seam *(tracked)*
- **ADR-0088** — amendment 24: the block language has a layer — amendment 24: the block language has a layer
- **ADR-0088** — amendment 25: aired episodes print as one release band — amendment 25: aired episodes print as one release band
- **ADR-0088** — amendment 26: the page picks among the editor's endings — amendment 26: the page picks among the editor's endings
- **ADR-0088** — amendment 27: one front, one lead, one cast — amendment 27: one front, one lead, one cast
- **ADR-0088** — amendment 29: the main article — amendment 29: the main article
- **ADR-0088** — amendment 30: one row language for claims, and what a row may read — amendment 30: one row language for claims, and what a row may read
- **ADR-0088** — amendment 31: a face is a style row, and the mood is a stated contract — amendment 31: a face is a style row, and the mood is a stated contract
- **ADR-0088** — amendment 32: the art director's eye is the judge — amendment 32: the art director's eye is the judge
- **ADR-0088** — amendment 33 — the edition's own Mincho, and the house's furniture hand — amendment 33 — the edition's own Mincho, and the house's furniture hand
- **ADR-0088** — amendment 34: Watching prints what aired, and the route seeds per desk — amendment 34: Watching prints what aired, and the route seeds per desk
- **ADR-0088** — amendment 35: a desk's character is its row — amendment 35: a desk's character is its row
- **ADR-0088** — amendment 36 — the page's words, the publisher's name, the picture's words — amendment 36 — the page's words, the publisher's name, the picture's words *(prose)*
- **ADR-0088** — amendment 37: a room past the floor owes an account — amendment 37: a room past the floor owes an account
- **ADR-0088** — amendment 37 — two quotations large, the rest read in the measure — amendment 37 — two quotations large, the rest read in the measure *(prose)*
- **ADR-0088** — amendment 38 — the legacy engine is deleted — amendment 38 — the legacy engine is deleted *(prose)*
- **ADR-0088** — amendment 38: the curated walk composes templates only where they can change the paper — amendment 38: the curated walk composes templates only where they can change the paper *(tracked)*
- **ADR-0088** — amendment 39: the walk reuses the crown's composed step and declines tie arrangements — amendment 39: the walk reuses the crown's composed step and declines tie arrangements *(tracked)*
- **ADR-0088** — amendment 40: the walk declines axis trials that would print the incumbent — amendment 40: the walk declines axis trials that would print the incumbent *(tracked)*
- **ADR-0088** — the curated engine sets the pages, and the reader draws them — the curated engine sets the pages, and the reader draws them
- **ADR-0089** — a curated edition stores its page plans in their own table, and the reader draws them — a curated edition stores its page plans in their own table, and the reader draws them
- **ADR-0089** — amendment 21 — the measured picture palette and the ordered ground — amendment 21 — the measured picture palette and the ordered ground *(prose)*
- **ADR-0089** — amendment 22 — the OKLCH picture palette, quiet map and value weight — amendment 22 — the OKLCH picture palette, quiet map and value weight *(prose)*
- **ADR-0090** — a drawn picture is resized for the page, cached, and served through SvelteKit — a drawn picture is resized for the page, cached, and served through SvelteKit
- **ADR-0091** — A feed fetches the full story — A feed fetches the full story
- **ADR-0091** — amendment 01: an entry kept for its story — amendment 01: an entry kept for its story
- **ADR-0091** — amendment 02: a fetched page trusts its extraction — amendment 02: a fetched page trusts its extraction
- **ADR-0091** — amendment 03: a fetch-layer host budget paces, defers and remembers — amendment 03: a fetch-layer host budget paces, defers and remembers
- **ADR-0091** — amendment 04: a deferral never outlives the window; backfill, honest pending, scorecard — amendment 04: a deferral never outlives the window; backfill, honest pending, scorecard
- **ADR-0092** — an edition is a sequence of desks, each printed in a format — an edition is a sequence of desks, each printed in a format
- **ADR-0093** — an item is a kind over facets, and any plugin prints — an item is a kind over facets, and any plugin prints
- **ADR-0094** — A picture states what its pixels are, and a crop keeps its subject — A picture states what its pixels are, and a crop keeps its subject
- **ADR-0094** — amendment 02: a picture states what it is, and why it holds no number — amendment 02: a picture states what it is, and why it holds no number
- **ADR-0094** — amendment 03: a picture states where its subject is — amendment 03: a picture states where its subject is
- **ADR-0094** — amendment 04: a picture may be enlarged, and must still earn its size — amendment 04: a picture may be enlarged, and must still earn its size
- **ADR-0094** — amendment 05: the poster's four facts are stated, not guessed — amendment 05: the poster's four facts are stated, not guessed
- **ADR-0094** — amendment 06: a poster's credits are stated, and the keyless source states none — amendment 06: a poster's credits are stated, and the keyless source states none
- **ADR-0094** — amendment 07: a picture offers a cut-out, and states the size its edge holds — amendment 07: a picture offers a cut-out, and states the size its edge holds
- **ADR-0095** — a source has one name, and the reader sets it in one place — a source has one name, and the reader sets it in one place
- **ADR-0096** — amendment 1: what the memory counts — amendment 1: what the memory counts
- **ADR-0096** — the paper remembers in ids, and two numbers ride the edition it already stores — the paper remembers in ids, and two numbers ride the edition it already stores
- **ADR-0097** — A source states a shape and typed facts; the editor owns the printed form — A source states a shape and typed facts; the editor owns the printed form
- **ADR-0100** — a section is a record a paper owns — a section is a record a paper owns
- **ADR-0101** — amendment 01: every eligible item keeps one home, and hidden winners go to More — amendment 01: every eligible item keeps one home, and hidden winners go to More
- **ADR-0101** — the back names what the front left, and the paper records itself — the back names what the front left, and the paper records itself
- **ADR-0102** — a long read paces itself from inside — a long read paces itself from inside
- **ADR-0102** — amendment 01: a rest stands on its own material — amendment 01: a rest stands on its own material
- **ADR-0107** — one token sheet is the house style — one token sheet is the house style
- **ADR-0108** — Cadence is computed once per edit — Cadence is computed once per edit
- **ADR-0109** — The flatplan is one scored ledger — The flatplan is one scored ledger
- **ADR-0110** — A source declares its behaviour, and a listing is not a read — A source declares its behaviour, and a listing is not a read
- **ADR-0111** — A grid is a row on the region, and the pour reads it — A grid is a row on the region, and the pour reads it
- **ADR-0112** — The News shapes are seven primitives, and every one is a fact plus a style row — The News shapes are seven primitives, and every one is a fact plus a style row
- **ADR-0113** — A picture's colour, its treatment and a page's rhythm are shared foundations, not desk features — A picture's colour, its treatment and a page's rhythm are shared foundations, not desk features
- **ADR-0114** — A count band holds several forms; the night's material and recent nights choose one — A count band holds several forms; the night's material and recent nights choose one
- **ADR-0115** — amendment 01: A type front sets the display step — amendment 01: A type front sets the display step *(proposed)*
- **ADR-0115** — the front matter's numbers have one author, and the cover's rank binds — the front matter's numbers have one author, and the cover's rank binds
- **ADR-0116** — A crop is a shot the picture offers, not a box the layout forces — A crop is a shot the picture offers, not a box the layout forces
- **ADR-0116** — amendment 01: a picture states its renditions, and the flow prints the smallest that holds the box — amendment 01: a picture states its renditions, and the flow prints the smallest that holds the box
- **ADR-0116** — amendment 02: a shot is a fact — the picture offers, the box asks, the choice states why — amendment 02: a shot is a fact — the picture offers, the box asks, the choice states why
- **ADR-0118** — Connected accounts, and the Spotify plugin — Connected accounts, and the Spotify plugin *(proposed)*
- **ADR-0119** — A chart is a primitive the engine places and the reader draws from data — A chart is a primitive the engine places and the reader draws from data
- **ADR-0119** — amendment 01: A chart is a series of shapes, not a second primitive — amendment 01: A chart is a series of shapes, not a second primitive
- **ADR-0120** — A desk states its page cap; the print frame decides the words — A desk states its page cap; the print frame decides the words
- **ADR-0122** — amendment 01: The drawing vocabulary as built — amendment 01: The drawing vocabulary as built
- **ADR-0122** — The page can draw anything — a small, general drawing vocabulary instead of a closed list of effects — The page can draw anything — a small, general drawing vocabulary instead of a closed list of effects
- **ADR-0123** — Importance has three questions: what matters, how much room, what form — Importance has three questions: what matters, how much room, what form
- **ADR-0125** — A cut-out is served only where the server can prove which original it cut — A cut-out is served only where the server can prove which original it cut
- **ADR-0126** — Paper settings is the v5 surface — Paper settings is the v5 surface *(proposed)*
- **ADR-0127** — A picture's facts belong to its address, and an unmeasured picture is owed work — A picture's facts belong to its address, and an unmeasured picture is owed work
- **ADR-0128** — The instance's app credentials live in the database, encrypted — The instance's app credentials live in the database, encrypted *(proposed)*
- **ADR-0129** — The page prints an address the item states; our own route resizes it — The page prints an address the item states; our own route resizes it *(proposed)*
- **ADR-0130** — The settle bound counts every body — The settle bound counts every body *(proposed)*
- **ADR-0131** — A preview is not a feature — A preview is not a feature *(proposed)*
- **ADR-0132** — A wall cannot fit an unreadable strip — A wall cannot fit an unreadable strip *(proposed)*
- **ADR-0133** — Body figures have picture scope — Body figures have picture scope *(proposed)*
- **ADR-0135** — Article cards and extracted repeats — Article cards and extracted repeats *(proposed)*
- **ADR-0136** — A picture's measurement is enrichment, paid off the reader's critical path — A picture's measurement is enrichment, paid off the reader's critical path *(proposed)*
- **ADR-0137** — A shape may fill with a gradient — A shape may fill with a gradient
- **ADR-0138** — A reader states a section's room, whether it prints, and its order — A reader states a section's room, whether it prints, and its order
- **ADR-0139** — A followed topic gets its own section — A followed topic gets its own section *(prose)*
- **ADR-0140** — Sources belong to a paper — Sources belong to a paper *(prose)*
- **ADR-0141** — Contents must describe the settled paper — Contents must describe the settled paper *(draft)*
- **ADR-0142** — A page end measures its remaining air — A page end measures its remaining air
- **ADR-0144** — A source can name the story destination — A source can name the story destination *(prose)*
- **ADR-0145** — One stated story address is one editorial placement — One stated story address is one editorial placement *(prose)*
- **ADR-0146** — The comment gutter places cards from measured geometry — The comment gutter places cards from measured geometry
- **ADR-0147** — A title opens the story it prints, and a contents row states its page — A title opens the story it prints, and a contents row states its page
- **ADR-0148** — A form route states its material, and the plan states where that material stood — A form route states its material, and the plan states where that material stood
- **ADR-0149** — Recognize a source without sharing editorial choices — Recognize a source without sharing editorial choices *(proposed)*
- **ADR-0150** — Separate source lifecycle from paper membership — Separate source lifecycle from paper membership
- **ADR-0187** — A private garden with reusable public work — A private garden with reusable public work
- **ADR-0188** — Preserve evidence at the decision boundary — Preserve evidence at the decision boundary
- **ADR-0190** — 0190 — Concepts have homes: the app is organised by concept, found by index — 0190 — Concepts have homes: the app is organised by concept, found by index *(proposed)*
- **ADR-0191** — the merge gate asks for evidence about this change, not for a suite run — the merge gate asks for evidence about this change, not for a suite run
- **ADR-0192** — evidence qualifies by content, not by the sha it was measured at — evidence qualifies by content, not by the sha it was measured at
- **ADR-0193** — a shot must prove it rendered the plan that was measured — a shot must prove it rendered the plan that was measured *(proposed)*
- **ADR-0195** — an instrument prints its denominator, and below the floor it prints UNKNOWN — an instrument prints its denominator, and below the floor it prints UNKNOWN *(proposed)*
- **ADR-0196** — a `CONTEXT.md` states only what a gate pins or points at the owner — a `CONTEXT.md` states only what a gate pins or points at the owner
- **ADR-0197** — the reader gets a projected, split, precompressed page plan — the reader gets a projected, split, precompressed page plan *(proposed)*
- **ADR-0198** — a merge resolution is audited against every lane it lands, never trusted — a merge resolution is audited against every lane it lands, never trusted
<!-- END GENERATED -->

## Reading further

- `docs/decisions.md` — the current decision set, and what is **Provisional** in it.
- `docs/extension-seams.md` — which contract changes need an ADR, and which are copy edits.
- `harness/harness.toml` — the gate a change to a seam must pass (`auto`, `gated`, `spec`).
