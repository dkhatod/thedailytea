# ADR-0134: A stated topic claims a section, breadth prices a story, and a method earns a page

> **Implementation notice (2026-12-12):** `CLAIM_CODES` in `backend/app/curated/contracts/desk_records.py` cites this proposal. That does not accept it. [ADR-0139](0139-a-followed-topic-gets-its-own-section.md) governs followed-topic sections.

- **Status:** proposed (owner to accept; merge with the code)
- **Date:** 2026-12-03
- **Deciders:** Dhruv Khatod (owner), art director, manager
- **Related:** ADR-0093 (a kind over facets), ADR-0097 (a source states a shape; the Procedure form),
  ADR-0100 (a section is a record), ADR-0109 (the flatplan), ADR-0110 (a source declares its
  behaviour), ADR-0111 (columns are data), ADR-0112 (the News shapes), ADR-0120 (a desk states its
  page cap), ADR-0121 (the page negotiates with its material), ADR-0123 (importance has three
  questions), ADR-0126 (`paper-settings-v5-design.md`), ADR-0078 (the Google News source),
  ADR-0069 (recipes for users, code for operators), ADR-0107 (one token sheet), TASK-DK0542.
- **Doc tier:** `gated` (`backend/app/curated/`, `backend/app/plugins/`, `docs/`). No implementation
  lands before this text is accepted.
- **Evidence:** the probes in §0.2 run on this tip; the page proofs belong with the merge.

## 0. Context

### 0.1 What is already in the tree and prints badly

Two first-party sources are merged and reach a desk, and neither has a form of its own:

| source | what it states | what the paper prints today |
|---|---|---|
| `google_news` (`docs/adr/0078`) | a headline, its outlet, Google's cluster of related coverage, the feed's topic, the feed's own order | a World brief whose body is a paragraph plus a list of other outlets' headlines |
| `web_recipe` (`docs/adr/0069`) | a page read by declared selectors: title, body, and optionally `steps`, `ingredients`, `tools`, `yield`, `total_time`, `image` | a Story brief, with the method printed as one ordered list block |

Three opinions the engine already holds and cannot yet act on:

- **Design §14.1** rejected topics as a desk axis, and reserved the door: *"A topic rule can be
  added later as another rule predicate without a change of shape."* The stated reason for the
  rejection is *"a topic needs a classifier"*.
- **ADR-0100 §1** lists `rule.shapes` and ladder step 4 `desk.shape`, annotated *"none (no fact
  carries a shape)"*. A fact carries one now (`contracts/facts.py`, `ShapeFacts.shape`).
- **`paper-settings-v5-design.md`** says plainly that it does **not** persist per-paper section
  name, order, format or hide, and that those *"need their own decision"*. A reader who wants a
  Science section has nowhere to write it down.

### 0.2 Measured on this tip, not asserted

Each line was run before this text was written.

| probe | result |
|---|---|
| A recipe payload through `build_facts` | `shape=procedure`, 3 ordered steps, 2 ingredients, `makes 4 servings`, `duration_s=12000` |
| `resolve_fact("facts.shape", [facts], ())` and a claim `facts.shape == "procedure"` | resolves and **passes** — the claim vocabulary needs no new code |
| `ItemFacts.model_fields` → `FACT_PATHS` (`contracts/form_route.py:66-77`) | a new typed fact is routable by every claim, rung and section record **on the next load** |
| `forms.json` `form_routes` | two routes only: `anime.grid` (programme/watching), `news.front` (story/news) |
| a Google News payload through `desk_for` | desk `world`, reason `desk.claim`, shape `story`, kind `article` |
| `desk_rules` in `styles/magazine/desks.json` | routes by `source_name`: `["AniList", "ranking"]`, `["AniList", "story"]` |
| `desks.json` `subject_claim` rows | `["YouTube BBCNews"]`, `["@mrbeast"]`, `["Switched On Pop"]`, `["The Ankler"]`, `["Google News"]` |
| `passes_predicate` op `in` (`contracts/form_route.py:513-514`) | `str(wanted) in str(one)` — a **substring** test, so `art` matches `earth` |
| `make verify-fast` (recalled, domain `composition`) | stops on five Ruff findings in tracked backend files outside this task |

### 0.3 The naming defect

Three different things are called a recipe:

1. a **scrape recipe** — a page URL, an item selector, one selector per field (ADR-0069);
2. a **form recipe** — the composition engine's page procedure (`FormRecipe`);
3. a **cooking method** — one ADR-0097 shape, `procedure`.

The plugin ships as `web_recipe` / "Web recipe", which reads as food, and its field vocabulary
(`ingredients`, `yield`, `total_time`) is food-shaped for an adapter that is supposed to read *any*
page by selectors. ADR-0097 already renamed the contract's `yield` → `makes` for a Python reason;
the same rename serves the meaning.

## 1. Decision

### 1.1 A source states three words, and the engine names none of them

A source already declares its behaviour in its own facts adapter (ADR-0110: `Capabilities`). It
declares two more, as typed, defaulted fields on `ItemFacts`:

```python
topics: tuple[str, ...]  # the words the source itself states for this item
coverage: Coverage | None  # how many newsrooms state the same story
```

with

```python
class Coverage(CuratedModel):
    outlets: tuple[str, ...]  # DISTINCT outlets, never one outlet's entries
    first_at: AwareDatetime | None
    position: int | None  # the item's place in the feed the source returned, 1-based
```

`shape` already exists. No engine file gains a branch, a name, or a list of sources. The plugin
states the fact; the adapter types it; the engine reads paths it derives from the model.

**`Coverage.outlets` counts distinct outlets.** One newsroom filing thirty live-update entries in
one cluster is one newsroom. A count of entries prices noise.

### 1.2 A topic is an open word a section may claim

`rule.topics: tuple[str, ...]` joins the section record of ADR-0100 §1. It is **not** a taxonomy,
not an enum and not a classifier: it is a word, normalised on the way in (lower case, `-` for a
space, `[a-z0-9-]`), compared for exact membership. The reader types "science"; Google states
`SCIENCE`; a scraped page states `science`; a YouTube category states whatever YouTube says.

The claim ladder of ADR-0100 §2 **gains no step**. A topic is one more path on the existing
predicate, and it sits where material-specificity puts it: below the reader's own source move and
above a bare kind.

The predicate vocabulary gains **one op**: `has`, meaning *this fact is a list and it contains this
exact value*. It is required, because `in` is a substring test over `str(value)`
(`contracts/form_route.py:513`), so today `art` would match `earth` and `facts.topics` as a tuple
would be compared by its `repr`. `has` is two lines, closed, and it replaces the substring hack
the World desk relies on now.

### 1.3 A topic nobody claimed prints as a group head, never a section

The default paper does not grow a section per topic. A topic that the day holds and no section
claimed prints as a ruled **group head inside the wire page**: one dominant story, then
`World · Business · Science`, each with one to three briefs under a rule. This is the shape the
design already prescribes for video topics (*"a topic with three or more … is its own subsection;
smaller topics share a page"*), applied to the wire.

So: **a topic the reader asks for is a section; a topic nobody asked for is a head.** The axis
stays the reader's, which is what §14.1 rejected and what ADR-0100 protects.

### 1.4 Breadth prices a story, and prints as a ledger

`coverage` is a **salience term with a cap**, and a **printed ledger**.

- **Salience.** The term is `min(sqrt(distinct_outlets), cap)` with `cap` a style row, added to the
  editor's own weight. The editor's weight always wins; breadth can promote a story and can never
  take the lead from a story the editor ranked higher. The reason names its knob:
  `signal.breadth {outlets, term, cap}`.
- **The ledger.** On the wire page a story prints `From Reuters · Also AP, BBC, Al Jazeera +11`
  with a first-reported stamp. It is a *list*, not a callout: ADR-0112 §6b forbids a callout that
  states a count of the paper's own assets, and the honest reading of that rule is that the number
  of newsrooms belongs in a column of names, where a reader can check it.

This is the first importance signal the paper has that does not read a picture. ADR-0123 recorded
the defect it fixes: *"an honest picture multiplies a story's rank"*, and thirteen items about one
company printed as thirteen unrelated stories.

**What landed (3 December 2026).** The salience half is built and priced as a row. `breadth` is a
measured capability beside `favourite`, `continuity`, `rarity`, `freshness`, `fit` and `art`, so it
travels through `editor.signals.score` with every other term and needs no threading of its own. The
row states the price *and* the ceiling:

```json
{"term_id": "signal.breadth", "measure": "breadth", "weight": 24, "cap": 3}
```

`min(sqrt(outlets), cap)` scaled to the row's weight, so four newsrooms is two thirds of the price and
nine is all of it. The reason is `signal.breadth {outlets, term, cap}` and the style prints it. A
story that states no coverage bids nothing: the term is the source's own fact, and a day where the
source says nothing is a day the editor's weight must carry.

Breadth cannot take the lead, and the reason is structural rather than a guard: the selector's key is
`(always_first, minutes, points, id)`, so points can only reorder two stories of the same length. That
sentence has no falsifier yet and is stated here so nobody believes it is proved — the corpus day
that would prove it arrives with the ledger below.

**The ledger is built (3 December 2026).** `From Reuters · Also AP, BBC, Al Jazeera +11` prints from
four rows and one slot:

| the piece | where |
|---|---|
| the sentence | `words.json` `coverage.ledger`, `coverage.ledger_alone`, `coverage.ledger_more` |
| how many names it spends | `words.json` `coverage.names` (3) |
| the value | `item_words` slot `item.coverage`, from `facts.coverage.outlets` |
| where it prints | `blocks.json` `brief-row`, a text part that `requires` the fact |

It is a *list*, as ADR-0112 §6b asks: a reader can check the names. One newsroom prints plainly
(`Filed by Reuters`) because "also" of nothing is a sentence about the paper; no stated coverage
prints nothing and takes no room. The test asserts the ADR's own sentence character for character.

### 1.5 A method is a picture, a title and a line: the desk prints a board

ADR-0097 §4 specified numbered steps on the page. **Two measurements refused it, and the second one
is why this form is a board.**

| what | px | verdict |
|---|---|---|
| a real method: 7 steps, 390 words, 11 ingredients | 1 716 | — |
| head, deck, yield and panel | 444 | — |
| **needed for steps on the page** | **2 100** | a spread gives 1 926: **does not fit** |
| the same method at its own row (17/24) | 1 890 | fits, and both pages are full to the foot |
| sequential step heights 435 · 165 · 462 · 327 · 327 | — | **no split into two groups under 963**: no honest page break exists |

A form that only fits when a type row is shrunk to buy the fit is a form that prints badly on every
day. So:

1. **The page prints the picture, the source's title, and the source's blurb.** Nothing else. No
   steps, no ingredient panel, no quantities. A recipe is a thing a reader wants, not a document a
   reader reads on a page.
2. **The steps print in the reader**, which the title already opens
   (`frontend/src/lib/reader/ReaderModalArticle.svelte`). A method is not read in one sitting; a page
   is. Every picture and every title is a button, so the page's whole surface is the invitation.
3. **`board` is a form any desk may name, and Practical is its first consumer.** It is not a
   procedure form: a board is what a desk prints when its material is *pictures with a name* —
   a shelf of dishes, a wall of posters, a set of films, a week of covers. A desk names it in its
   `form_routes` row, so the second desk to want it is a row and not a module. The same shape
   printed as a read, a row or a listing is unchanged: the route is the desk's, never the shape's.
   A board is a collage of cells, each an image at its own size, then the
   title, then the blurb where the source stated one. A cell is a set of boxes on the `PagePlan`
   (ADR-0089), so the collage is a display list, not a grid — no row is justified, no cell is
   cropped to a uniform shape, and one picture may print as a strip at its own aspect (ADR-0112 P6).
4. **The rungs are by count, and they are style rows**: `board.cells` (the vertical rhythm),
   `board.lead_share`, `board.strip_max_aspect`, `board.blurbs` (`where_stated` or `never`). One
   pictured item prints the plate page (`method.plate`, the 1-cell rung); two or more print the
   board; a board that runs past the page continues on the next page rather than shrinking a cell.
5. **A cell with no blurb prints no blurb.** The source's absence is printed as fewer words, never
   filled (ADR-0112's rule for the cutline, applied to the board's line).
6. **The order is the source's, never a score's.** A board is a shelf; the reader browses it. Order
   by recency, and state it in the running head.

**Second consumer, named now.** Any scraped page with `steps` prints on this form: a repair guide, a
knitting pattern, a syllabus. The page shows what the item is and what it makes; the reader holds how.

#### 1.5.1 What landed, and the one word that changed the model

The route is built (`2dd`, 3 December 2026) and the word is **band**. A collage of cells whose widths
are each chosen independently cannot guarantee "no whitespace": the leftover pixels have to land
somewhere. A **band** — a contiguous run of cells, their frames and their gutters — instead has *one*
height, and that height is the only value for which the widths add up:

```
H = (W − 2·border·k − gutter·(k−1)) / (a₁ + … + a_k)
```

So a band cannot be uneven, and the only decision left is where the bands end — an ordered cut into
contiguous runs, priced by one scalar (the rhythm it keeps plus the air it leaves) and solved exactly
with memoization. `flow/settle/board.py` owns that and nothing else; it has no fonts, pictures or page.

| the piece | where | what a designer tunes |
|---|---|---|
| the filling | `flow/settle/board.py` | nothing: it is pure arithmetic over the rows |
| the route | `flow/settle/board_cells.py` | the cell block's own children |
| the page | `blocks.json` `procedure.board` | the region, the cell's stack, its glues |
| the rules | `forms.json` `board` + `board_presets` | `band_targets`, `gutter_px`, `band_gap_px`, `block_gap_px`, `border_px`, `border_tone`, `min_cell_w`, `max_band_cells`, `fill_weight`, `deviation_power`, `evenness_weight` |

**Proved where, exactly.** `test_curated_board_route.py` composes a five-method day through the
production service and checks every item's picture, words, continuation and contents page number.
`test_curated_board_second_consumer.py` gives another desk and shape the same board using style rows.
Item scenes are drawn before the book builds its contents and More, so both read the final pages. If
any item cannot be placed, the original desk remains. Mixed-shape desks still fall back to their
format; the showroom and the reader's visual experience remain unproved. GAP-10 records the seam.

**The form is a primitive, not a drawer.** `{"type": "board"}` joins `repeat` in the block language:
the same children, the same items, and the negotiation choosing the boxes instead of a uniform
grid. So a look asks for a wall (`repeat`) or a shelf (`board`) with one word, and a **second desk
needs a row**: `form_routes` names the desk and the shape, `form_recipes` names the composition, and
`blocks.json` names the cell.

**`repeat`'s row names are the board's rows.** §4 above named `board.cells` and `board.lead_share`;
the shipped model is a rhythm of band targets (`band_targets`) because a band's height is *found*,
not stated per column. The rungs are still by count and still style data: one item prints the plate,
two or more print the shelf.

**What a reader's settings can say today, and what they cannot.** Three statements reach the page
from settings, all of them already shipped:

- **whether the section prints** — the desk's room (Practical is opt-in, §1.9);
- **how much it prints** — the room's weight moves the count, and the count picks the rung, so a
  reader who asks for *more* gets a fuller shelf from the same code;
- **which rhythm** — the block's `preset`, resolved through `style.board_row`.

What is **not** wired yet, and is named so nobody assumes it: a Look cannot choose the preset. The
cascade has one step today (the block), and the second (`forms.json` `board_presets` keyed by a
Look's own row) needs the Look to reach the renderer, which the block context does not carry. That
is the next step for the showroom theme, and it is a field and a plumb, not a new mechanism.

### 1.6 A followed topic owns a ground, and the ground may be the material's own picture

A page of a topic the reader follows is **shown**, not just printed: the topic takes a *Look*
(ADR-0078's look row, ADR-0107's token sheet) of its own — stock, ink, accent and rules — and the
page prints a spine of the topics the reader follows, with the current one marked.

- **A topic maps to a Look by data**: `look_for_topic` is a style row
  (`{topic: "world", look: "harbour"}`). A topic with no row takes the house look, and the page says
  so in its reasons. No Python names a topic; no stylesheet is written per topic.
- **The Look is the whole page**, not a banner: the running head's rule, the folio, the picture
  treatments and the accent all follow it, so the page reads as a room the reader walked into.
- **A ground is a treatment, not a fill.** The owner refused a flat colour behind the wire: a
  colour field is a poster, not a room. Where a Look states one, **the ground is a picture from the
  day's own material** — enlarged past its frame, toned to the Look's ink and laid at a quiet
  opacity, with every glyph measured against the contrast it leaves (the rule the cover's type on
  art already obeys). So the page is immersive in its own news rather than in a swatch, and the
  ground is earned by the same pictures the pages print. The scale, the tone, the opacity and the
  ink floor are style rows (`ground.scale`, `ground.tone`, `ground.opacity`,
  `ground.contrast_floor`).
- **The artist's workflow, not a template**: references, then thumbnails at print size, then one
  finished page judged beside a world-class reference. A ground that a reader cannot name the
  picture of is a failed ground, and it is thrown away, not tuned.
- **One repeated figure carries the accent.** On the wire page it is the breadth numeral. That is
  why §1.4's ledger and this section are one decision: a number the reader can check is also the
  page's only colour, and the page needs no illustration to be unmistakable.
- **Immersive is not decoration.** The ground tells the reader, before a word, which room they are
  in and that they chose it. Watching already does this ("the lights go down"); a followed topic
  gets the same right, from the same rows.

**What landed (3 December 2026).** The room exists as a Look and a page shape, both data:

| the piece | where | what it states |
|---|---|---|
| the room | `looks.json` `showroom` | stock `#161c19`, chalk ink, gold accent, `board_preset: "wall"` |
| the room's colours | `tokens.json` `colour.look.showroom` | the six slots a Look reads |
| the mapping | `forms.json` `topic_looks` | `{topic: "world", look: "showroom"}` |
| the page | `blocks.json` `showroom.room` | one region, one layer, a faint ground and a wall |
| the room's price | `words.json` `options.look.values` | the showroom is a Look the **reader** may choose |

`style.look_for_topic(topic)` returns the Look *and* the row that chose it, so a page can state
`topic.look` or `topic.look_house` in its reasons: a topic with no room takes the house Look and says
so rather than pretending a room it does not have. A topic row pointing at a Look the style never
states is refused **when the style loads**.

**The ground's four numbers are block fields, not a tokens row.** §1.6 names `ground.scale`,
`ground.tone`, `ground.opacity` and `ground.contrast_floor` as style rows. Three of them are the
block's own fields (`fill`, `filter: {kind: duotone, dark: stock, light: ink}`, `opacity: 0.18`),
because the block language has no expression that would let a block *reference* a token row — a
`ground.opacity` row would be a second place to look with no second reader. `ground.contrast_floor`
is not built: the plan needs the measured contrast of the ground's own picture under the type, and
that measurement belongs with the type-on-art rule the cover already obeys, so it lands with the
page's own proof rather than with the data.

**A field fills the page, the padding insets the words.** The first render drew the ground inside the
layer's padding, which left a strip of stock at the edge and would have read as a mounted print, not
a room. A picture row that states `fill` now takes the box in both directions and the padding
insets only what stands on it. That is the rule `_layer` holds for every filled ground, so the cover
and the watch hero inherit it.

**Not built.** The spine of followed topics with the current one marked, and the route that gives a
followed topic's page this shape (`showroom.room` is a composition with no route naming it yet). The
room prints nothing on any day until that route exists, which is stated here so nobody reads this
section as a shipped page.

### 1.7 Naming: the adapter reads a page, the desk prints a method

| today | after | why |
|---|---|---|
| plugin id `web_recipe`, name "Web recipe" | **`web_page`**, "Web page" | it reads a page by selectors; it is shape-neutral |
| payload `ingredients` | **`components`** | the panel of a method: ingredients, yarn, parts |
| payload `yield` | **`makes`** | ADR-0097's own word; `yield` is a Python keyword |
| payload `total_time` | **`duration`** | a stated length, printed as a label |
| desk that claims `shape=procedure` | id `practical`, name **"Practical"** | a newspaper's word for the do-page; the reader renames it |

"Recipe" stays where it is honest and invisible to a reader: the *scrape* config (ADR-0069's own
vocabulary) and the engine's *form recipe*. The reader never sees the word.

A rename of a plugin id is a one-line manifest change plus a migration of `sources.plugin_id` for
existing rows; it ships with the merge, not as a second decision.

### 1.8 The reader's sections are records, and the store is ADR-0100's

A paper's sections are a list of ADR-0100 records stored in `profiles.layout` (JSONB, with its
generated `layout_schema`), copied from the style's preset when the paper is made — the pattern
`core/papers.py` already states: *a preset is copied into each paper as user-owned JSON and then
edited independently*. No new table, no migration beyond the rename in §1.6, and
`paper-settings-v5-design.md`'s honesty rule is kept: the panel stops saying "not saved yet".

**The claim chips are generated from the fact schema.** The "add a section" step offers one chip per
claimable fact — `shape`, `kind`, `topics`, `length`, `picture.kind`, `coverage.outlets` — derived
from `ItemFacts.model_fields`, never from a hard-coded list of sources. A new plugin that states a
new word appears in the settings surface with **no UI change and no engine change**. That is the
whole extensibility claim of this ADR, and it is one derivation, not a feature.

### 1.9 The default paper auto-adds everything by claim, not by generation

The shipped preset is five sections and a fallback:

| # | section | claim |
|---|---|---|
| 1 | News | `shape == story` |
| 2 | Practical | `shape == procedure` |
| 3 | Watching | `shape == programme` (or `kind` in episode/video) |
| 4 | Local | `shape == listing` (or `kind == event`) |
| 5 | Listening | `kind` in album/track/podcast (opt-in) |
| 6 | Practical | `shape == procedure` (opt-in: the reader opens it, like Long reads) |
| — | More | `rule.everything` |

A section the day holds nothing for is a line in the contents, never a page (ADR-0047). Practical
ships **opt-in** rather than in the printed five, because a paper with no methods should be the same
paper it was: the reader who wants a shelf of dishes opens the desk once and it stays open. This
keeps every existing day's paper byte-identical, which is what let the routing land without a
re-baseline.

Ranking, Offer and Data fall to More until a reader asks for them. **Every new source prints from
the day it is added**, because a claim is a fact and the last rung claims every fact. Nothing is
ever invisible; nothing is ever mis-sectioned. No section is generated at compose time, so a thin
day never prints seven near-empty fronts.

### 1.10 More is the paper's own suggestion surface

An item that reaches More states **the claim it failed**: `desk.unclaimed {shape}`,
`desk.unclaimed {topic}`, `desk.unclaimed {kind}`. More groups its rows by that reason instead of
by kind (`flow/more_entries.py`'s `GROUP_OF_KIND` generalised to the losing claim), so a reader who
configured nothing still meets a named group — `Rankings · 47 titles`, `Science · 6 briefs`.

Each group offers one action in settings: **Make this a section.** The group's own reason supplies
the claim, so the new section arrives pre-filled from the material the reader was already looking
at. This is the paper's recommendation engine, and it recommends nothing: it names what no section
claimed and why.

### 1.11 A knob that matched nothing says so

The engine states, per section and per edition:

| code | when |
|---|---|
| `desk.topic_empty {desk, topic, held}` | the reader claimed a topic and no item stated it |
| `desk.shape_empty {desk, shape, held}` | a section claimed a shape the day did not hold |
| `desk.unclaimed {shape \| topic \| kind}` | an item fell through every claim to More |

Settings renders the same reasons the colophon prints. A settings page that never lies extends to
the claim: a reader whose Science section is empty is told which words the day *did* state, one
click from correcting it.

### 1.12 Two source-named mechanisms retire

`desk_rules` (keyed `source_name`) and `subject_claim`/`subject_code` (keyed on an `outlet` string)
are the last two places where a *name in the style* routes an item, which is the drift ADR-0110
measured. Both retire, and each of their five shipped rows has a replacement that keeps the paper
identical:

| shipped row | replacement |
|---|---|
| `["AniList", "ranking"]`, `["AniList", "story"]` | claim `kind`/`shape` on the Watching row (AniList states `shape`) |
| `["@mrbeast"]`, `["Switched On Pop"]`, `["The Ankler"]` | the reader's own source move (`desk.stated`), which is what following a channel already means |
| `["Google News"]` on World | `topic` — a Google News item states its topic, so World claims the words it prints |

The ladder keeps its seven steps and loses two tables. Net lines removed.

### 1.13 Not a new stage, not a ranker, not a model

Nothing in this ADR is a composition stage (`composition.md`: the stage list is closed), a ranker, a
`DecisionProvider` call, or a network read. What grows, and by how much:

| closed set | growth |
|---|---|
| `ItemFacts` | 2 typed, defaulted fields |
| predicate ops | 1 (`has`) |
| ADR-0097 shapes | 0 — `procedure` is already one of the seven |
| reason codes | the codes in §1.4, §1.5, §1.9, §1.10, each with a style sentence |
| form routes | 1 (`procedure.*`, `method.plate`) |
| desk rows in the preset | 1 (`practical`) |

`PagePlan.schema_version` stays `12`: every field is additive and defaulted, and no stored plan
changes meaning (ADR-0088 rule 9).

## 2. Consequences

### Positive

- A source that arrives with a new shape or a new word prints on the day it is added, with a
  form, a section and a reason, and no engine diff.
- The paper gains its first importance signal that reads no picture, which is the defect ADR-0123
  recorded; and the first page a reader *does* rather than reads.
- The settings surface stops lying about sections, and its "add a section" list is derived, so it
  cannot fall behind the facts.
- Two source-named routing tables disappear.
- The word "recipe" stops meaning three things.

### Negative

- Two adapters and one plugin id change, with a `sources.plugin_id` migration and a re-ingest of
  affected sources before their recipes print on the new form.
- `topics` is an open word, so a typo claims nothing. §1.10 is the mitigation, and it is a printed
  reason, not a validation.
- A capped salience term is a judgement; the cap is a style row a designer must actually tune
  against real days.
- Generalising More's grouping touches `flow/more_entries.py`, a file with a live caller and a red
  test on this tip (`composition-engine-gaps.md` GAP-01).

### Neutral

- The wire page is a News-family page and takes its place in the seven primitives; it needs no new
  primitive beyond the coverage ledger, which is a `rows` primitive over stated strings.
- `Coverage` is stated by one source today. A second consumer is the case ADR-0121 §5 waits for
  before a negotiation's offer shape moves to `contracts/offers.py`; this ADR does not move it.

## 3. Alternatives considered

- **Google News as a sensor that never prints.** Rejected: it spends an ingest on invisibility, and
  the breadth the engine computed would never be shown to the reader who paid for it.
- **Topics as the desk axis** (World, Business, Science as the paper's spine). Rejected again, and
  for a stronger reason than §14.1's: a spine handed over is a paper organised by somebody else's
  taxonomy, and eight fronts of one brief is a portal. A topic is a word a section may claim, not
  the axis.
- **A classifier that labels items by topic.** Rejected: the sources state their own words, Google
  News most explicitly. A model that guesses what a publisher already declares buys nothing and
  cannot be checked.
- **A generated default paper** (one section per shape the day holds). Rejected: a thin day prints
  a list of near-empty fronts, and the reader learns to ignore the contents.
- **Reading `web_recipe`'s optional fields as food fields.** Rejected: it makes the adapter one
  shape's adapter and forces a second adapter per shape. §1.6 makes the keys shape-neutral, which
  is what makes the second consumer possible.
- **Resolving Google News links to the publisher and printing reads.** Not rejected — deferred. It
  is a network trick through JavaScript, it belongs in its own experiment, and the wire page does
  not depend on it.
- **Keeping `desk_rules` and `subject_claim` and adding topics beside them.** Rejected: three
  source-named tables is how a new source becomes an engine change, which is the drift ADR-0110
  exists to stop.

## 4. Falsifiers

Each one fails first, and each is a real consumer, not a fixture.

1. **A real recipe leaves More with a diff in `styles/magazine/*.json` only.** Adding the
   `practical` desk row and the `method.*` route moves a real scraped method out of More and prints
   its steps; no Python file changes for the routing.
2. **A board of one and a board of seven print two different pages, from data.** The count picks
   `method.plate` or `procedure.board` and the rung states why. Neither prints a step.
3. **A non-food page prints on the same form.** A repair guide scraped by the same adapter prints
   `method.card` with the same numeral and the same panel band.
4. **Breadth beats a picture on a page where neither has one.** Two Google News stories, 12
   outlets and 2, print in that order on a wire page, and the reason names the cap.
5. **Breadth cannot take the lead from the editor.** A 40-outlet story the editor ranked below
   another story does not take the lead, and the reason says the cap decided.
6. **A topic a reader claims becomes a section; a topic nobody claims becomes a head.** One diff in
   `profiles.layout`, one section printed, one group head removed.
7. **A knob that matched nothing prints the words the day did state.** The empty-section reason
   carries the topics the day held.
8. **The same wire in two Looks prints two pages and no Python changes.** `look_for_topic` gains one
   row; the page's stock, accent and rules follow it.
9. **The paper is the same after the two tables retire.** The dev paper's desks and every item's
   desk are unchanged across the migration, proved by the composed plan of a held day.

## 5. What this ADR does not decide

- **The look of the wire page and the method page.** They are drawn by the artist's process
  (`art-direction.md` §10) and judged at 100 % before the merge; this text sets the form, not the
  ink.
- **How a scraped page's shape is discovered when the plugin states none.** The layer order stands
  (the plugin's declaration, then the page's own JSON-LD, then the operator's recipe, then Story
  with a reason); each layer above the plugin's is a separate change to the fetch layer.
- **Google News read-through**, which stays an experiment with its own falsifier.
- **The recipe of a *form*** (`FormRecipe`) and the *scrape recipe* of a page — both keep their
  names; only the reader-facing plugin name changes.

## 6. References

- `docs/curated-edition-design.md` §13 ("the engine direction") and §14.1 (why topics were not the
  axis, and the door it left open)
- `docs/adr/0097-non-article-facts-and-forms.md` §4 (the Procedure form and its refusals)
- `docs/adr/0100-sections-are-records.md` §1–§2 (the record, the ladder, the store)
- `docs/adr/0112-the-news-shapes-are-seven-primitives.md` §6b (a callout is not a count of our own assets)
- `docs/adr/0123-importance-has-three-questions.md` (the defect breadth prices)
- `docs/paper-settings-v5-design.md` (the surface this makes true)
- `docs/composition-engine-gaps.md` GAP-01, GAP-09 (the red tests any lane inherits)
- `harness-local/agent-workflow/evidence/` — the page proofs and the composed day, with the merge
