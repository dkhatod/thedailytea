# Architecture decisions — routed by the question you are asking

**TL;DR:** 180 decision records routed by question — start at the question table; a status is the first word of the page's Status bullet; a proposal is not approval.

180 ADRs, one page. Start at the question, not the number: a lane that needs to know whether a
page may refuse to place a story should not grep 180 headings, and it should not have to know that
the answer is called "the page negotiates with its material".

**How to read a status.** There is **no machine-readable status field**. The status is the first
word of the page's own `- **Status:**` bullet — 166 pages print one, 14 print none, 34 are a single
word (`accepted`, `proposed`, `expired`, `draft`, `tracked`) and 132 are prose that begins with it
(`accepted, with revisions 2026-10-09; superseded …`). So
read the first word as the status and the rest as the date and the reason. This page does not
rewrite the other 179 files to change that: the prose status is the record of *when* and *why* a
decision moved, and a field would have to be back-filled by a lane editing every open branch.

**Adding an ADR.** Write the file as usual, then run `uv run python scripts/adr_index.py --write`.
The list below is generated from `docs/adr/*.md` — not typed — so a new ADR cannot be missed;
`--check` fails and names any ADR that is on disk and not reachable from this page.

**The six questions.** Each row is `question → ADR`. A row appears under the question a lane
arrives with, which is not always the title's wording.

<!-- BEGIN GENERATED: every ADR, by section — scripts/adr_index.py --write -->
### What can go wrong

- what happens when a page ends short, and what is its remaining air? → **ADR-0142** — A page end measures its remaining air
- is a missing fact an absence, and does it carry a reason? → **ADR-0124** — A fact is present, or it is absent with a reason and a re-fetch *(proposed)*
- is absence UNKNOWN, and is a vacuous edition allowed to print? → **ADR-0194** — absence is UNKNOWN, and vacuity is not a block
- how does a form route state its material? → **ADR-0148** — A form route states its material, and the plan states where that material stood
- when are the edition's invariants checked, and what may they cost? → **ADR-0117** — The edition's invariants are checked once, last, and never cost the reader a paper

### How the page is composed

- what does the reader draw, and where is the page plan stored? → **ADR-0089** — a curated edition stores its page plans in their own table, and the reader draws them
- does the page negotiate with its material, and who wins? → **ADR-0121** — The page negotiates with its material — the material offers, the layout asks, the choice states why
- is the grid a row on the region? → **ADR-0111** — A grid is a row on the region, and the pour reads it
- what is an edition's sequence of desks? → **ADR-0092** — an edition is a sequence of desks, each printed in a format
- how does every eligible item keep one home? → **ADR-0101** — amendment 01: every eligible item keeps one home, and hidden winners go to More
- how does a long read pace itself? → **ADR-0102** — a long read paces itself from inside
- what opens the story it prints, and what does a contents row state? → **ADR-0147** — A title opens the story it prints, and a contents row states its page
- what must contents describe? → **ADR-0141** — Contents must describe the settled paper *(draft)*
- what can the page draw? → **ADR-0122** — amendment 01: The drawing vocabulary as built

### What the gate may block

- which end-to-end run is a gate, and when does it run? → **ADR-0034** — E2E is a smoke gate on push and a full run at night *(prose)*
- what does the signup endpoint promise? → **ADR-0006** — Signup endpoint contract
- what does login throttle, and what does the Origin check refuse? → **ADR-0007** — Login, logout, login throttling and the Origin check
- which persistence style is the one the gate checks? → **ADR-0008** — Persistence — SQLAlchemy Core expressions with mirrored table definitions
- what contract does reader presentation answer to? → **ADR-0015** — Replace reader presentation and preference contract
- may the shared fetch layer render stealthily? → **ADR-0036** — Stealth render capability in the shared fetch layer
- what does the merge gate ask for? → **ADR-0191** — the merge gate asks for evidence about this change, not for a suite run

### How a lane works

- is the harness a package, and how is its shape discovered? → **ADR-0189** — 0189 — The harness is a package, discovered by data, with a measured shape *(proposed)*
- what may a claim row read, and in which language? → **ADR-0088** — amendment 30: one row language for claims, and what a row may read
- may a section claim the source's platform? → **ADR-0143** — A section can claim the source's platform *(prose)*
- what may a context file state? → **ADR-0196** — a `CONTEXT.md` states only what a gate pins or points at the owner
- how does the reader get the projected plan? → **ADR-0197** — the reader gets a projected, split, precompressed page plan *(proposed)*
- how is a merge resolution audited? → **ADR-0198** — a merge resolution is audited against every lane it lands, never trusted

### What was ruled and reversed

- which engine composes the paper, and what happened to the legacy one? → **ADR-0088** — amendment 09: make curated the only composition engine
- what was deleted with the legacy composer? → **ADR-0088** — amendment 38 — the legacy engine is deleted *(prose)*
- does the curated walk still compose templates? → **ADR-0088** — amendment 38: the curated walk composes templates only where they can change the paper *(tracked)*
- what did the link-evidence and caption amendments change? → **ADR-0010** — amendment 01: link evidence is preserved, and it is version-significant *(prose)*

### How money and privacy are handled

- where do plugin secrets live, and what is write-only? → **ADR-0014** — Source settings from the plugin config schema, and write-only secrets
- how is stored reading discovered without crossing accounts? → **ADR-0028** — Account-scoped discovery of stored reading
- whose are the section defaults and their prices? → **ADR-0100** — amendment 01: section defaults, their prices and their rows are style
- how does breadth price a story? → **ADR-0134** — A stated topic claims a section, breadth prices a story, and a method earns a page *(proposed)*
- how are provider accounts connected? → **ADR-0118** — Connected accounts, and the Spotify plugin *(proposed)*
- where do instance app credentials live? → **ADR-0128** — The instance's app credentials live in the database, encrypted *(proposed)*

### Everything else (145 ADRs, by number)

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
- **ADR-0014** — Reader state — preferences, reads, and highlights — Reader state — preferences, reads, and highlights *(prose)*
- **ADR-0022** — Remove the username maximum length — Remove the username maximum length
- **ADR-0023** — Skipping onboarding creates a default first paper — Skipping onboarding creates a default first paper
- **ADR-0025** — A notebook note is identified by its id, never by its title — A notebook note is identified by its id, never by its title
- **ADR-0025** — Re-arm page turns on a distinct wheel push — Re-arm page turns on a distinct wheel push
- **ADR-0026** — Notebook appearance belongs to the account; layout belongs to the device — Notebook appearance belongs to the account; layout belongs to the device
- **ADR-0026** — Private account profile and local avatars — Private account profile and local avatars
- **ADR-0027** — Notebook source inspection preserves version identity — Notebook source inspection preserves version identity
- **ADR-0029** — Edition detail exposes item identity for annotations and the notebook — Edition detail exposes item identity for annotations and the notebook
- **ADR-0030** — A note remembers which comments it set aside — A note remembers which comments it set aside
- **ADR-0031** — Notebook pin mutations reconcile by intent, not by overwrite — Notebook pin mutations reconcile by intent, not by overwrite
- **ADR-0035** — Saved-reading search defaults to printed reading — Saved-reading search defaults to printed reading
- **ADR-0043** — A `substack` plugin that skips paid posts — A `substack` plugin that skips paid posts
- **ADR-0044** — A paper says why it is late or missing — A paper says why it is late or missing *(proposed)*
- **ADR-0044** — A reader's own Substack login brings paid posts in full — A reader's own Substack login brings paid posts in full
- **ADR-0045** — AniList sources: new episodes, coming up, and trending — AniList sources: new episodes, coming up, and trending
- **ADR-0046** — YouTube sources keep everything YouTube says about a video — YouTube sources keep everything YouTube says about a video
- **ADR-0054** — Split the compose service at its seams — Split the compose service at its seams
- **ADR-0055** — Reconcile edition migration history and status — Reconcile edition migration history and status
- **ADR-0056** — Release a duplicate cut that guarded nothing — Release a duplicate cut that guarded nothing
- **ADR-0058** — Hash rendered item content — Hash rendered item content
- **ADR-0061** — A refused request is not an unreachable host — A refused request is not an unreachable host
- **ADR-0062** — Account weather preferences — Account weather preferences
- **ADR-0063** — Account appearance preference — Account appearance preference
- **ADR-0069** — Recipes for users, code for operators — Recipes for users, code for operators
- **ADR-0070** — A body prints only when the paper can prove it is the whole post — A body prints only when the paper can prove it is the whole post
- **ADR-0073** — the printed page is the witness — the printed page is the witness *(prose)*
- **ADR-0077** — a name nothing calls is a gate, not a finding — a name nothing calls is a gate, not a finding *(prose)*
- **ADR-0077** — amendment 01: the sweep proves a missing reader, not unreachability — amendment 01: the sweep proves a missing reader, not unreachability
- **ADR-0077** — Bind weather preference writes to the originating session — Bind weather preference writes to the originating session *(draft)*
- **ADR-0077** — Every Substack link a reader copies follows the right publication — Every Substack link a reader copies follows the right publication *(proposed)*
- **ADR-0078** — Google News sources print headlines with their coverage — Google News sources print headlines with their coverage *(proposed)*
- **ADR-0085** — A publisher's promotion is not the paper's content — A publisher's promotion is not the paper's content
- **ADR-0088** — amendment 03: a type role states small caps and tracking — amendment 03: a type role states small caps and tracking
- **ADR-0088** — amendment 04: the Look is the paper's palette and its cover family — amendment 04: the Look is the paper's palette and its cover family
- **ADR-0088** — amendment 05: a cast of equals is answered by a crown the rank must buy — amendment 05: a cast of equals is answered by a crown the rank must buy
- **ADR-0088** — amendment 06: a page is a staged grammar, and the reader's path is law — amendment 06: a page is a staged grammar, and the reader's path is law
- **ADR-0088** — amendment 07: version source-chrome facts — amendment 07: version source-chrome facts
- **ADR-0088** — amendment 08: state an exhibit that cannot fit — amendment 08: state an exhibit that cannot fit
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
- **ADR-0088** — amendment 31: a face is a style row, and the mood is a stated contract — amendment 31: a face is a style row, and the mood is a stated contract
- **ADR-0088** — amendment 32: the art director's eye is the judge — amendment 32: the art director's eye is the judge
- **ADR-0088** — amendment 33 — the edition's own Mincho, and the house's furniture hand — amendment 33 — the edition's own Mincho, and the house's furniture hand
- **ADR-0088** — amendment 34: Watching prints what aired, and the route seeds per desk — amendment 34: Watching prints what aired, and the route seeds per desk
- **ADR-0088** — amendment 35: a desk's character is its row — amendment 35: a desk's character is its row
- **ADR-0088** — amendment 36 — the page's words, the publisher's name, the picture's words — amendment 36 — the page's words, the publisher's name, the picture's words *(prose)*
- **ADR-0088** — amendment 37: a room past the floor owes an account — amendment 37: a room past the floor owes an account
- **ADR-0088** — amendment 37 — two quotations large, the rest read in the measure — amendment 37 — two quotations large, the rest read in the measure *(prose)*
- **ADR-0088** — amendment 39: the walk reuses the crown's composed step and declines tie arrangements — amendment 39: the walk reuses the crown's composed step and declines tie arrangements *(tracked)*
- **ADR-0088** — amendment 40: the walk declines axis trials that would print the incumbent — amendment 40: the walk declines axis trials that would print the incumbent *(tracked)*
- **ADR-0088** — the curated engine sets the pages, and the reader draws them — the curated engine sets the pages, and the reader draws them
- **ADR-0089** — amendment 21 — the measured picture palette and the ordered ground — amendment 21 — the measured picture palette and the ordered ground *(prose)*
- **ADR-0089** — amendment 22 — the OKLCH picture palette, quiet map and value weight — amendment 22 — the OKLCH picture palette, quiet map and value weight *(prose)*
- **ADR-0090** — a drawn picture is resized for the page, cached, and served through SvelteKit — a drawn picture is resized for the page, cached, and served through SvelteKit
- **ADR-0091** — A feed fetches the full story — A feed fetches the full story
- **ADR-0091** — amendment 01: an entry kept for its story — amendment 01: an entry kept for its story
- **ADR-0091** — amendment 02: a fetched page trusts its extraction — amendment 02: a fetched page trusts its extraction
- **ADR-0091** — amendment 03: a fetch-layer host budget paces, defers and remembers — amendment 03: a fetch-layer host budget paces, defers and remembers
- **ADR-0091** — amendment 04: a deferral never outlives the window; backfill, honest pending, scorecard — amendment 04: a deferral never outlives the window; backfill, honest pending, scorecard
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
- **ADR-0101** — the back names what the front left, and the paper records itself — the back names what the front left, and the paper records itself
- **ADR-0102** — amendment 01: a rest stands on its own material — amendment 01: a rest stands on its own material
- **ADR-0107** — one token sheet is the house style — one token sheet is the house style
- **ADR-0108** — Cadence is computed once per edit — Cadence is computed once per edit
- **ADR-0109** — The flatplan is one scored ledger — The flatplan is one scored ledger
- **ADR-0110** — A source declares its behaviour, and a listing is not a read — A source declares its behaviour, and a listing is not a read
- **ADR-0112** — The News shapes are seven primitives, and every one is a fact plus a style row — The News shapes are seven primitives, and every one is a fact plus a style row
- **ADR-0113** — A picture's colour, its treatment and a page's rhythm are shared foundations, not desk features — A picture's colour, its treatment and a page's rhythm are shared foundations, not desk features
- **ADR-0114** — A count band holds several forms; the night's material and recent nights choose one — A count band holds several forms; the night's material and recent nights choose one
- **ADR-0115** — amendment 01: A type front sets the display step — amendment 01: A type front sets the display step *(proposed)*
- **ADR-0115** — the front matter's numbers have one author, and the cover's rank binds — the front matter's numbers have one author, and the cover's rank binds
- **ADR-0116** — A crop is a shot the picture offers, not a box the layout forces — A crop is a shot the picture offers, not a box the layout forces
- **ADR-0116** — amendment 01: a picture states its renditions, and the flow prints the smallest that holds the box — amendment 01: a picture states its renditions, and the flow prints the smallest that holds the box
- **ADR-0116** — amendment 02: a shot is a fact — the picture offers, the box asks, the choice states why — amendment 02: a shot is a fact — the picture offers, the box asks, the choice states why
- **ADR-0119** — A chart is a primitive the engine places and the reader draws from data — A chart is a primitive the engine places and the reader draws from data
- **ADR-0119** — amendment 01: A chart is a series of shapes, not a second primitive — amendment 01: A chart is a series of shapes, not a second primitive
- **ADR-0120** — A desk states its page cap; the print frame decides the words — A desk states its page cap; the print frame decides the words
- **ADR-0122** — The page can draw anything — a small, general drawing vocabulary instead of a closed list of effects — The page can draw anything — a small, general drawing vocabulary instead of a closed list of effects
- **ADR-0123** — Importance has three questions: what matters, how much room, what form — Importance has three questions: what matters, how much room, what form
- **ADR-0125** — A cut-out is served only where the server can prove which original it cut — A cut-out is served only where the server can prove which original it cut
- **ADR-0126** — Paper settings is the v5 surface — Paper settings is the v5 surface *(proposed)*
- **ADR-0127** — A picture's facts belong to its address, and an unmeasured picture is owed work — A picture's facts belong to its address, and an unmeasured picture is owed work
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
- **ADR-0144** — A source can name the story destination — A source can name the story destination *(prose)*
- **ADR-0145** — One stated story address is one editorial placement — One stated story address is one editorial placement *(prose)*
- **ADR-0146** — The comment gutter places cards from measured geometry — The comment gutter places cards from measured geometry
- **ADR-0149** — Recognize a source without sharing editorial choices — Recognize a source without sharing editorial choices *(proposed)*
- **ADR-0150** — Separate source lifecycle from paper membership — Separate source lifecycle from paper membership
- **ADR-0187** — A private garden with reusable public work — A private garden with reusable public work
- **ADR-0188** — Preserve evidence at the decision boundary — Preserve evidence at the decision boundary
- **ADR-0190** — 0190 — Concepts have homes: the app is organised by concept, found by index — 0190 — Concepts have homes: the app is organised by concept, found by index *(proposed)*
- **ADR-0192** — evidence qualifies by content, not by the sha it was measured at — evidence qualifies by content, not by the sha it was measured at
- **ADR-0193** — a shot must prove it rendered the plan that was measured — a shot must prove it rendered the plan that was measured *(proposed)*
- **ADR-0195** — an instrument prints its denominator, and below the floor it prints UNKNOWN — an instrument prints its denominator, and below the floor it prints UNKNOWN *(proposed)*
- **ADR-0199** — `verify-changed` reuses only an exact lake green — `verify-changed` reuses only an exact lake green
- **ADR-0200** — a killed run records what killed it and how many seconds it cost — a killed run records what killed it and how many seconds it cost *(proposed)*
<!-- END GENERATED -->

## Reading further

- `docs/decisions.md` — the current decision set, and what is **Provisional** in it.
- `docs/extension-seams.md` — which contract changes need an ADR, and which are copy edits.
- `harness/harness.toml` — the gate a change to a seam must pass (`auto`, `gated`, `spec`).
