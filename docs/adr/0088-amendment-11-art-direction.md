# ADR-0088 amendment 11: one art-direction record per edition

**TL;DR:** one art-direction record per edition; build to both bold moves, merging phase by phase.

- **Status:** accepted in direction (owner, 23 November 2026: "build to both" after reviewing `bold-moves.html`); the owner merges each phase with its code
- **Date:** 2026-11-23
- **Deciders:** the owner
- **Related:** ADR-0088 amendment 10 §6c, §6e; ADR-0096 and ADR-0096 amendment 1 (the paper
  remembers; it lists the colophon as absent and does not claim it); design §5.4,
  §12, §15; page kit §3, §6, §7.6, §8; `docs/curated-edition-page-kit.md` §4 (the words the
  paper may write); mockup `docs/mockups/curated-edition/bold-moves.html`

## Context

Amendment 10 §6e gives the paper four bold moves: a poster cover, a day accent, a breathing
page and a quote spread. It gives three constraints. The paper makes a move only when the
day earns it. The move is decided once per edition and recorded with its reason. One print
switch turns all four off.

The engine has no place to hold that decision. Today's day-level choices live in four
unrelated places:

- the cover is chosen inside flow at `flow/furniture/covers.py:140` (`choose_cover`), from
  the day's shape;
- the page template per desk is chosen at `flow/deskflow.py:342` (`_composer`), leaving
  `page.template` on the section;
- the accent is a static property of a Look (`contracts/looks.py::Look` `accent`,
  `accent_paper`), resolved once per style at `contracts/palette.py::palette`;
- the rhythm is measured after composition, on pages that already exist
  (`critic/rhythm.py:381` `rhythm`).

The paper records no edition-level artistic decision anywhere. `plan.lead` is the nearest
thing, and it is a choice about importance, not about art.

Built the obvious way, each move becomes a per-page branch in whichever module draws that
page. That is four forks of one concept, and a fifth move becomes a fifth fork. The owner
also cannot review four decisions in four places.

One fact the moves need is missing. `contracts/facts.py:368` declares `ItemFacts.lead_colour`
("the edition colour computed when the item was ingested") and `contracts/rules.py:43`
already offers it to a style block. Nothing produces it: a search of `backend/`,
`frontend/`, `plugins/` and `scripts/` finds the field only in those two places and in
`contracts/style.py:51` (the slot list). The day accent therefore has a contract home and no
producer.

## Decision

### 1. One typed record, built once, beside the ledger

The editor builds one `ArtDirection` for each plan, in a new module `editor/direction.py`, at
the same step as the ledger: after selection and the lead, before the plan is returned. The
plan carries it as `EditorialPlan.art`.

```
ArtMoveCode = Literal["poster_cover", "day_accent", "breathing_page", "quote_spread"]

class ArtMove(CuratedModel):
    code: ArtMoveCode
    on: bool
    params: dict[str, JsonScalar]   # the measured values the decision rests on
    reason: Reason                  # kind="art", code per state (§7)

class ArtDirection(CuratedModel):
    moves: list[ArtMove]            # one per code, in ART_ORDER; never two of one code
    print_safe: bool = False        # set once, at compose time (§4)
```

Three properties are types, not promises:

- **One decision per kind.** A validator refuses two moves with one code. "Do not exceed one
  move of each kind" is then a rule the model enforces, so no caller can break it.
- **Every code states a decision.** The record holds all four codes on every edition, with
  `on` false when the facts do not earn the move. A refusal is a decision, so the reader can
  see why the paper is quiet today (root `AGENTS.md`, "show automated decisions and why").
- **The inputs are facts that exist.** A move's `params` holds the numbers it measured: a
  weight margin, a pixel width, a crop share, an item count, a word count. No move reads a
  sentence, a mood word, or a model.

`ART_ORDER` is the order of §6e, so two editions' records diff line by line.

### 2. The four moves, and the test each one must pass

> **Clarified in part (#129, 20 December 2026; [ADR-0102 amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md)).** For the `breathing_page` move, a quote block inside the pull-quote window is no longer a printable form and there is no mandatory compensating opener. A quote-only rest/page is removed from new composition, including the live quote page; qualifying stills/plate and a genuine text-run opener remain at their own seam. The row's other measurements and the other three moves stand.

Each rule is a threshold on a number the engine already states. A move whose test fails is
recorded `on=false` with the same `params`, so the refusal is as inspectable as the decision.

| code | test (all must hold) | the numbers it reads |
|---|---|---|
| `poster_cover` | the lead leads by score, and its picture survives a full-bleed plate | `plan.features[].weight`, `can_dominate`, `Picture.aspect`, `safe_crop` |
| `day_accent` | the lead has a picture, a colour exists, and the solved accent clears 4.5:1 on both grounds | `lead_colour`, `Look`, `Palette`, `contrast_ratio` |
| `breathing_page` | two consecutive sections each print 8 items or more | `DeskPlan.briefs`, `DeskPlan.rows`, `RundownGroup.item_ids` |
| `quote_spread` | a full article that is not the lead holds one quote of 12 to 36 words | `body[].kind`, `body[].text`, `text_extent`, `Feature.mode` |

#### 2a. `poster_cover`

Four numbers, then a reason:

1. **The lead leads.** `lead.weight >= 1.35 * second.weight`, where `second` is the
   highest-weighted feature other than the lead. Measured on the plans stored under
   `harness-local/` (287 plan dumps, deduplicated by day, lead and feature count: 36 distinct
   plans from 23 distinct days), the margin takes eight values only: 0.47, 0.73, 0.80, 1.00,
   1.11, 1.36, 1.50, 1.67. Nothing sits between 1.11 and 1.36, so every threshold in that band
   selects the same plans: 6 of 36, from 4 of the 23 days (the watching, heavy and live days).
   A lead with a margin under 1.0 is a lead chosen by another rule (commerce cannot lead, a
   sequence), and a poster cover would advertise a story the editor did not think was biggest.
   Method and full table: `harness-local/agent-workflow/evidence/direction/margins.md`.
2. **The picture can hold half a page.** `contracts/facts.py:504` `can_dominate` already
   answers this: `px_w >= 900` (`:400`), aspect 0.95 to 2.4 (`:401`, `:402`), contrast and
   sharpness. The record reuses it. No new pixel threshold is invented.
3. **The picture is landscape enough to bleed.** `aspect >= 1.2`. A portrait still on a
   portrait page leaves no room for the poster headline. This is the one constant the move
   adds.
4. **The picture survives the crop.** The full-bleed plate is the frame's own aspect
   (`794 / 1123 = 0.707`). `facts/pictures.py:254` `safe_crop` states the box that keeps the
   subject, so the record computes the share of the picture the plate keeps, and requires
   `>= 0.40`. A 3:2 photograph keeps 0.47, a 16:9 keeps 0.40, a 2:1 keeps 0.35. The bottom
   of the range is the honest limit: a picture that loses more than 60% of itself is not the
   lead's picture any more.

When Shapes phase 2 lands (`PictureShape`, `whole` and a safe crop box in
`facts/pictures.py`, architect's note §6C), tests 3 and 4 become reads of one typed fact:
`shape.landscape and shape.whole`. Tests 1 and 2 do not change.

#### 2b. `day_accent`

The method, in four steps:

1. **One input colour.** `facts[lead].lead_colour`. When it is absent, the move is
   `on=false`, `params={"why": "no_colour"}`. This is today's state for every day, because
   nothing produces the field (§Context). The screen keeps the Look's accent, so the paper
   looks exactly as it looks now until the producer lands.
2. **Solve, do not pick.** Two values come from the one colour, by the walk that
   `contracts/palette.py::muted_ink` already performs: mix in 2% steps until
   `contrast_ratio(value, ground) >= 4.5`. One direction does not fit, and this is the one
   part the composer must not get wrong. `muted_ink` mixes towards the **ground**, which
   darkens an ink on a light sheet. A picture's colour may sit on either side of the ground,
   so the accent walks towards the Look's **ink** on the paper and towards the Look's
   **chalk** on the stock, and stops at the first step that clears the floor. The walk is
   factored out once and both callers use it (`AGENTS.md` rule 4); one value solves against
   the stock, one against the paper.
3. **Keep the grounds and the type.** The Look still sets the stock, the paper, the ink and
   the type. Only `Palette.accent` and `Palette.accent_paper` change.
4. **Claim nothing.** If both solved values equal the Look's own accents, the move is
   `on=false`, `params={"why": "same_as_look"}`. A move that changes no pixel is not a move.

The day accent is not the reader's `colour` option (page kit §6). That option replaces the
Look and its grounds. This move replaces two accent values inside a Look. When a style names
no Looks, `contracts/palette.py::palette_for_look` resolves the palette from the option, and the move is
`on=false`, `params={"why": "no_look"}`: the reader chose their own colour, and the paper
does not overrule it.

#### 2c. `breathing_page`

> **Superseded in part ([ADR-0102 amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md)).** A page of air is decided after body selection by a frame-local veto at the same logical seam, on the actual printed neighbours; the page holds a qualifying still/plate or opens a genuine text run, never a lone quote, and a cut-tail quotation is rejected. Without qualifying art or a genuine text run, decline and do not install a substitute opener earlier. Keep at most one rest per edition, never cover/contents/last, no body text on a rest, and the one-decision record.

The measure is **items, not minutes**, because the page this move answers is the wall of
rows. Two consecutive sections in print order, each printing `>= 8` items, are a dense run,
and the paper gives the reader one page of air between them. Eight is the count a full desk
page already carries: the watch front is "8 to 12 tiles and a hero" (amendment 10 §6d), and a
briefing front is a lead, a second and its briefs. A day of two long essays is not dense by
this measure, and it needs no help: its own openers already leave air.

The move states `params={"slot": <desk or section id of the first dense section>,
"before": n, "after": m}`. The composer places one page at that slot (§3).

Limits, by rule:

- one per edition, because one code makes one decision;
- never at the front: the cover and the contents are not a slot;
- never on the last page, which the end panel closes (page kit §8, "never on the last page");
- the page holds one picture or one pull-quote, never both, and no body text. A page of air
  with text on it is a page of text.

#### 2d. `quote_spread`

A feature earns the move when all five hold:

1. it is not the lead;
2. `text_extent == "full"`, so the quote is the source's own words and not an excerpt;
3. `mode == "full"`, so the paper prints the article;
4. its body holds a `quote` block (`contracts/facts.py:221` `BodyBlock.kind`), with its own
   attribution or without;
5. that block is 12 to 36 words.

The bounds are the page's own measure. A pull-quote sets at 34 to 40 px in the 646 px
content width, which holds about 24 characters a line: six lines is 36 words, three lines is
12. Below three lines the quote reads as a phrase; above six lines the page is printing body
text at display size.

When several features qualify, the first in reading order wins, so the record is
deterministic. One per edition.

### 3. How flow reads each move

> **Clarified by [ADR-0102 amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md).** The `breathing_page` reader no longer offers a lone quote block; it offers a qualifying still/plate or a genuine text-run opener at its own seam. The print switch and the other three readers stand.

Flow reads the record in four places, and each place takes one value:

| move | flow reads it at | what changes |
|---|---|---|
| `poster_cover` | `flow/furniture/covers.py:140` `choose_cover` | a seventh `CoverLayout`, `poster-lead`, tried first when the move is on |
| `day_accent` | `flow/plan_assemble.py::page_plan` (`page_plan` calls `palette`) | `palette(style, art)` overrides two slots |
| `breathing_page` | `flow/edition_sections.py` `build`, then `flow/pour/pour.py` | one head-only `Section` at the recorded slot |
| `quote_spread` | `flow/edition_sections.py` opener head | the opener prints the quote above the title |

Three of the four are data that already exists:

- **The poster cover is a cover layout, not a new branch.** `CoverLayout` is a frozen
  dataclass with a name, a rule, a lead block and a picture flag (`covers.py:52`), and
  `LAYOUTS` is a table a designer reads. `poster-lead` is one more row, and `SHAPE_NAMES`
  gives it "Cover · poster". The folio states it the way it states the other six.
- **The breathing page is a head-only section.** The end section is already a head with no
  stream (page kit §7.2, `end`). The breath page is the same shape: a head that holds one
  plate or one quote, and no stream. The pour already places a section from the top of a
  page, so it needs no new rule.
- **A rest is composed about its middle, whichever block it prints.** The plate has always
  hung in the sheet; the quote was set from the head edge until 7 December 2026, when the desk
  split took both of the 2 Dec night's dominating stills for the desks' own pages and the rest
  fell to its quote at y 125 of 1 123 and left two thirds of the sheet empty. The centring is
  the same rule for both variants and one line of `breather.rest_item`, and it is a style
  question only when the page names its sheet: `beat.sheet_sections` holds the row that lifts
  the block off the head.
- **The quote spread is one opener grammar.** `flow/edition_sections.py` already chooses how an
  opener head is built. The move adds one grammar to that choice, and the grammar is a
  `stack` of two primitives the style already draws (`quote`, then the title parts).

The day accent is the one write. `palette` takes the record and returns the edition's
`Palette`. The candidate is solved by `muted_ink`, so the composer adds no new colour code,
and `critic/contrast.py:75` `text_contrast` proves the result on every drawn word.

### 4. One print switch, applied once, and an honest page count

**What print does today.** A page plan carries two palettes: `PagePlan.palette` and
`PagePlan.print_palette` (`contracts/page_plan.py:282`, built by `_print_palette()` at
`:88`), which is white paper and black ink. Printing draws the same pages in the second
palette. The page count is honest because there is one composition.

**Why that is not enough.** A poster cover is a full-bleed plate, not a colour, and no
palette can refuse it. A breathing page is a page that exists. So the switch must reach
composition, or the moves print.

`ArtDirection.print_safe` is the switch. Its semantics:

1. **One value, four moves.** When it is true, every move is off. There are no per-move
   print flags. §6e says "one print switch", so the type has one boolean.
2. **It reaches the composer as an argument.** `flow/book.py:42` `compose` takes
   `print_safe: bool = False` and composes the paper without the four moves. It is applied
   before the first page is placed and never edited in afterwards. The editor's record is
   not mutated: the caller passes the flag, and flow reads it. The print palette still
   applies inside that composition.
3. **Print is a second composition, never an edit.** A paper that prints with the moves off
   is composed again with the flag on, once, and the result is stored as its own page plan
   (ADR-0089 stores page plans). Every folio, page reference and "continues on p. N" is then
   written against the composition that prints. No number disagrees, because no number was
   carried across two compositions.
4. **The composition says which it is.** `PagePlan.for_print: bool = False`. Nothing else is
   needed: the print plan states its own `pages`, its own palette and its own moves-off
   record. The colophon and the end panel print that plan's counts.
5. **The cost is paid once, on demand.** A reader who never prints costs nothing extra. The
   composer runs twice only for a paper that is printed, and the second run reuses the same
   plan and facts.

The default for print is off (page kit §6, "Print always uses None"; §6e calls poster covers
and breathing pages "the first to go"), and a reader may turn them on. The screen paper
always makes the moves the day earns.

### 5. The colophon

The paper ends with a quiet page. Five lines, and no more:

| line | words | source |
|---|---|---|
| the head | `Colophon` | `words.json` `colophon.head` |
| today's sources | `Today's sources · 12` | `ledger`: `edition.sources` (new) |
| the reading time | `Thirty minutes to read` | `ledger`: `edition.read` (exists), then `edition.watch`, `edition.listen` |
| the moves | `Bold moves today: … Not today: …` | `ArtDirection` (§1), so the reader sees what the paper did and what it refused |
| Tomorrow | one line from memory, or nothing | `ReaderMemory`, ADR-0096 |

The moves line is the transparency rule made visible: four words on a page the reader may
never reach, instead of a hidden decision. It prints the codes that are `on`, and the reason a
refused move gives.

**Where it goes.** Amendment 10 §6e says both "the front ends with a colophon" and "a quiet
last page ... it closes the edition". Those are two places. This amendment reads the second
as the intent: the colophon is the edition's last page, as a magazine's is. It is then one
more part of the existing end panel (`flow/furniture/end.py`), which already closes on the
stock colour with the end line, the counts, the numbers and Coming up. That adds no page and
no page count. Owner question 1 records the alternative.

**Ledger keys.** The ledger holds every printed number (amendment 10 §1), so the colophon
prints no number it does not read. One key is new: `edition.sources`, unit `items`,
`item_ids` = the printed items, value = the count of distinct `source_id` among them. The
count of sources is a fact about the paper, and the editor already has the pool.

**The Tomorrow line.** It has no producer today: no module reads reader memory (a search of
`editor/` finds none; ADR-0096 is the design). The colophon therefore takes a typed
`Tomorrow | None`, and prints nothing when it is `None`. It never invents a sentence to fill
the line. When memory lands, `Tomorrow` carries the series name, the next part and the fact
that the reader read the last one.

**Words.** The page kit's §4 list of words the paper may write gains five rows, and
`styles/magazine/words.json` gains the five labels (`colophon.head`, `colophon.sources`,
`colophon.read`, `colophon.moves`, `colophon.tomorrow`). That file is the one place the paper's
own words live.

### 6. The critic's new checks

Six rules, in the `art` family. Each refuses a move the facts do not earn, or a page the
record does not describe.

| rule | what it refuses |
|---|---|
| `art.moves_earned` | a move marked `on` whose EARN test fails on the plan and facts; or `on=true` with empty `params` |
| `art.one_of_each` | two moves of one code, or a code missing from the record |
| `art.plate_whole` | a poster plate cropped past the 0.40 budget, or a poster cover on a lead whose picture lost its subject |
| `art.accent_floor` | the edition's effective accent under 4.5:1 on the stock or on the paper (extends `critic/contrast.py:106` `look_contrast` from a Look to the edition) |
| `art.breath_alone` | a second breathing page, a breathing page on the cover, the contents or the last page, or a breathing page that prints body text |
| `art.print_honest` | a printed page count that differs from the screen's by anything other than the pages the refused moves took, or a page reference in the print composition that points outside it |

`art.moves_earned` is the judge amendment 10 §6e asks for: "the critic can refuse a move the
facts do not earn it". It reads the plan, not the record's own claim, so a wrong record
fails.

### 7. Reasons: `{kind: "art", code, params}`

Each move states one reason. The kinds are a closed set at `contracts/common.py:68`, so this
amendment adds a seventh value, `"art"`, and one code per state:

| state | code | params |
|---|---|---|
| the move is made | `art.poster_cover`, `art.day_accent`, `art.breathing_page`, `art.quote_spread` | the measured values |
| the day does not earn it | `art.<code>_refused` | the same values, plus `why` where a fact is absent |
| print turned it off | `art.<code>_print` | `{"why": "print_safe"}` |
| the colophon printed | `art.colophon` | `{"sources": n, "tomorrow": bool}` |

The cost is real and it is one generated file: `openapi.json` and
`frontend/src/lib/api/generated/client.ts:2723` both list the seven kinds. Both are
regenerated by their scripts; this amendment's lane touches neither. Owner question 3 names
the zero-cost alternative (`kind: "editor"` with an `art.` code prefix).

### 8. A fifth move is a new code

A fifth bold move is one new value in `ArtMoveCode`, one row in `ART_ORDER`, one EARN rule in
`editor/direction.py`, one reader in flow, and nothing else. The record, the print switch, the
critic's `art.moves_earned`, the reason family and the review surface are already there. The
mechanism does not fork, and the owner reviews a fifth move in the same place as the first
four.

A move that needs its own page kind is still a code. A move that needs its own composition
pass is not: it is a change to the composer, and it gets its own amendment.

### 9. How the moves interact

The moves are not independent, and the record says so by construction:

- **Poster cover + day accent** compound, and this is the paper's best day. The poster
  full-bleeds the lead's picture and the accent comes from that same picture, so the page's
  one image sets the page's one colour. The contrast floor is then checked against the
  poster's own stock, which is the plate, not the Look.
- **Poster cover + quote spread** cannot both take the lead. A quote spread never applies to
  the lead, so when the only qualifying essay is the lead, the poster wins and the quote
  spread records `on=false`, `params={"why": "lead"}`.
- **Breathing page + poster cover** may both be on. The poster gives the front its air and
  the breathing page serves the middle. Print removes both, and the printed paper is shorter
  by the larger amount.
- **Breathing page + day accent** are independent.
- **A refuse never changes another move.** Each test reads facts, never another move's
  state, so the record is order-free even though it is ordered for review.

One rule holds all four: **the front is the paper's one loud page.** If the poster cover is
on, no other move may take a page before the second spread.

## Rejected alternatives

- **Four per-page branches in four modules.** The fork this amendment exists to prevent: a
  fifth move costs four edits, and no one place shows the owner the day's decisions.
- **Four print switches.** §6e says one. Four flags make "the printed page count stays
  honest" a state machine with sixteen states.
- **A reader setting per move.** The moves are the paper's own decisions, printed with their
  reasons. A reader who does not want them turns print on, or takes another Look. Root
  `AGENTS.md` asks for a setting only when it changes a perceivable outcome and can be
  explained in one sentence; four such settings fail the second test.
- **A new Look per day.** A Look is reader-chosen data in a gallery of six. A generated Look
  per day would put 365 rows in the gallery and could not be named.
- **Decoding pixels in flow.** The architect's note §6C and the facts layer's own rule:
  measure pixels once, in facts, as a typed value. `lead_colour` is that value; when it is
  absent the move is refused, not computed in a drawing module.
- **The moves in the ledger.** A ledger states numbers (amendment 10 §1). A decision is not
  a number. The colophon reads the ledger; the record does not live in it.
- **Deriving the record in flow from the finished pages.** The rhythm critic measures pages
  that already exist, so a breathing page decided from `critic/rhythm.py` would be a second
  composition pass. The decision belongs to the editor, once, on material.
- **A `direction` field per page.** A page that states its own art direction cannot say what
  the edition decided, and the print switch would have to walk every page.

## Consequences

- **The owner reviews one record.** Four lines on every edition, on or off, with the numbers
  that decided them.
- **The paper gets loud only on days that earn it.** By the measured margins, a poster cover
  is a 1-in-6 day. That is the point: a paper that shouts every day is not bold, it is loud.
- **`lead_colour` must be produced** before the day accent can ever be on. That is one
  producer in the ingest path (a separate task, and a separate amendment if it changes the
  facts contract's meaning). Until then the accent move is honest about being off.
- **A new reason kind** regenerates two generated files, and every consumer of `Reason`
  accepts the eighth string.
- **The print path changes shape.** Print becomes a composition with a flag rather than the
  same pages in a second palette. That is one call site plus the service and reader plumbing
  another lane owns.
- **The corpus study decides the thresholds' cost.** Phase 5 measures how many days earn
  each move and whether the rhythm pass share holds. If posters cost the pass share, the
  threshold rises, and the measurement says so.

## Phased tasks

Each phase states its scope, its files and its red-first tests. No phase lands without the
one before it.

**Phase 1 — the record, with every move off.** Scope: the type, the builder, the reason kind,
the plan field. No page changes.
Files: `contracts/common.py` (`"art"`), `contracts/editorial.py` (`ArtMove`,
`ArtDirection`, `EditorialPlan.art`), `editor/direction.py`, `editor/edition_plan.py` (call it).
Tests, red first: `backend/tests/test_curated_direction.py` — two moves of one code are
refused; all four codes are present on a plan; a rundown edition states four refusals; the
same plan gives the same record twice; **and the strongest test: every stored corpus plan
composes to a byte-identical `PagePlan` with the record attached**, because all four moves
are off.

**Phase 2 — flow reads the record.** Scope: four readers, each behind a move that is off.
Files: `flow/furniture/covers.py` (`poster-lead`), `flow/plan_assemble.py` (`palette(style, art)`),
`flow/edition_sections.py` (the breath section, the quote opener), `flow/pour/pour.py` (the slot).
Tests, red first: `backend/tests/test_curated_covers.py` gains a poster case and a
"no poster on a portrait still" case; `backend/tests/test_curated_direction.py` gains the
palette override (an accent that clears 4.5:1 on both grounds, and one that does not); a
breath section prints one page and one plate; a quote opener prints the quote above the
title.

**Phase 3 — the print switch.** Scope: one flag, one plan field, one critic rule.
Files: `flow/book.py` (`compose(print_safe=...)`), `contracts/page_plan.py`
(`PagePlan.for_print`), `critic/art.py` (`art.print_honest`).
Tests, red first: the print composition refuses all four moves at once; the page count
changes by exactly the pages the moves took; every page reference in the print composition
points inside it.

**Phase 4 — the colophon.** Scope: one ledger key, one panel part, five words.
Files: `editor/ledger.py` (`edition.sources`), `flow/furniture/end.py` and
`flow/furniture/page_words.py`, `styles/magazine/words.json`, page kit §4 (five rows).
Tests, red first: the source count equals the distinct sources among the printed items; the
colophon prints no Tomorrow line when memory is absent; the colophon's numbers all read a
ledger key (`critic/rules/printed_ledger.py` `number_disagrees` already proves the family).

**Phase 5 — turn them on and measure.** Scope: measure, do not tune by feel.
Files: a study under `harness-local/agent-workflow/evidence/direction/`.
Tests: the corpus report states, per move, how many of the days earn it; the rhythm pass
share on the days with a poster cover against the same days without; `titles_cut` and
`meta_cut` stay at zero; the page-count delta per day.

## Answers (23 November 2026)

- **Direction:** the owner approved `bold-moves.html` as the direction to build.
- **Print default:** off (owner). Print composes without the four moves; the reader can turn them on
  with the one switch. The screen always has them.
- **Colophon place** (manager): the last page of the front, as the end panel. The back, when there
  is one, follows it as the jump.
- **Reason kind** (manager): `"art"`.
- **Thresholds** (manager): the stated values are the defaults, each with its measured value, tuned
  on evidence in the last phase.
- **Poster headline** (manager): 72 px on 76 px; the masthead stays the largest word.
- **A breathing page costs the printed paper a sheet** (manager), and the colophon states it.

## Owner questions, recommendations first

1. **Where does the colophon sit?** Recommendation: the last page, as one more part of the
   existing end panel. It adds no page, it matches "it closes the edition", and the mockup's
   `bold-moves.html` draws it there. Alternative: the end of the front matter ("the front
   ends with a colophon", §6e's first words), which costs a page and puts the paper's numbers
   before the reader has read anything. The mockup draws the same page with both placements
   named, so you can decide by looking.
2. **Do the moves print by default?** Recommendation: no. Print composes without them unless
   the reader turns them on. §6e says print can refuse them, and page kit §6 already prints
   with no colour.
3. **`kind: "art"`, or reuse `"editor"`?** Recommendation: add `"art"`. Cost: two generated
   files regenerate. Benefit: the owner filters "what the paper did artistically today", and
   the critic owns one family. Zero-cost alternative: `kind: "editor"` with an `art.` code
   prefix; nothing else in this amendment changes.
4. **Are the four thresholds the defaults?** Recommendation: yes, as written in §2, each
   recorded with its measured value so phase 5 can tune them on evidence. Alternative: state
   them as "proposed, tune on the corpus", which delays the build by one study and decides
   nothing today.
5. **How large is the poster headline?** Recommendation: 72 px at 76 px leading, one step
   under the 96 px masthead, so the paper's name stays the biggest word on the page. The
   alternative is the masthead's size, which makes the lead's title compete with the
   nameplate (page kit §3 sets the lead title at 44 to 52 px; a poster doubles it and stops).
6. **One capture page or a setting?** The breathing page takes one page from the printed
   paper. Recommendation: accept the loss, and let the colophon print the count so the reader
   sees what the art cost. Alternative: never place a breathing page in the print composition
   at all, which is what the print switch already does.

## Open

- **The two density measures disagree on some days.** Items per section measures a wall of
  rows; printed minutes measures a wall of reading. §2c chooses items, and states why. Phase
  5 can state both numbers on the corpus and let the owner pick with data.
- **`lead_colour`'s producer is not designed here.** Whether ingest computes it from the
  picture's dominant hue, or from a stated `theme-color`, is a facts-layer question and its
  own task.
- **The poster cover's crop budget (0.40) is a judgement.** It is drawn from the frame's own
  aspect against common photograph aspects, not from a measurement of lost subjects. Shapes
  phase 2's `whole` fact replaces it with a measurement.
- **Colophon ownership overlaps ADR-0096 amendment 1.** That amendment states, correctly,
  that no colophon exists (`grep -rn colophon backend/app` finds nothing), and it does not
  claim the furniture. This amendment does, because §6e puts the colophon beside the four
  moves and the Tomorrow line is the only part that needs memory. One lane must own
  `flow/furniture/end.py`'s new part. Recommendation: this amendment owns the three static
  lines, and the memory lane owns `Tomorrow`.
