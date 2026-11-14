> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Looks and arrangement: how every source prints, and who decides where

> **Accepted 2026-11-01.** Source of truth for: item facets, the looks
> catalogue, look resolution, the reader's arrangement controls, and the solver
> arrangement engine.
>
> Amends `docs/composer-design.md` §5.1 and §18 (the candidate set),
> `docs/layout-and-rendering.md` §5 (the renderer registry becomes a look
> registry) and `docs/paper-page-design.md` (media panels become the `tile`
> look). Those files change with ADR-0039, not before.
>
> Related tasks: TASK-DK0075 (the extensibility decisions this plan answers in
> part: decisions 1, 2 and 6, now `docs/composer-extensibility.md` §3 E1, E2 and
> E6), TASK-DK0076 (the solver, rewritten to §9 here).

## Contents

1. Intent
2. Who decides what
3. Vocabulary
4. Facets
5. The looks catalogue
6. Looks per source type
7. Resolving a block's look
8. Cohesion rules
9. The arrangement engine (solver)
10. Reasons and "Why here?"
11. Data, API and versioning
12. Frontend
13. Performance budget
14. Proof
15. Task breakdown (main track)
16. Nice to have (after the main track)
17. Alternatives considered
18. Risks and decisions

---

## 1. Intent

The paper holds many kinds of source: articles, newsletters, music, video,
podcasts, events, anime and more. Today each item **type** has one renderer,
and the composer measures by **role** (lead, story, brief, rail, panel). Video
and audio print only as panel tiles. A reader cannot say "show my Spotify
compact" or "show events as a calendar".

This design adds two things, in this order:

1. **Looks.** A small, closed catalogue of newspaper devices (story, brief,
   line, row, tile, agenda). Every source can print in more than one look. The
   reader picks a look per block, or leaves it on *Automatic*.
2. **A solver** behind the existing arrangement boundary. It searches spans
   and Automatic looks beyond the six fixed recipes, under a node budget, and
   says why it chose what it chose.

Principles, from `docs/ARCHITECTURE.md` §1:

- **Composed.** The page reads like an editor arranged it. A look is a
  newspaper device, not an app widget. A block draws one look.
- **Transparent.** Every automatic choice carries a structured reason, and the
  reader can see it ("Why here?").
- **Finite.** The search is bounded by a node count. The page contract still
  holds on every plan.

Non-goals for the whole design:

- No free-form positioning by coordinates, and no drag-and-drop canvas
  (`docs/paper-page-design.md` non-goals). Authored areas are a later, separate
  step (§16).
- No plugin-supplied renderers. Looks are core and closed
  (`docs/extension-seams.md` §3).
- No live embeds or players on the page. A tile is a picture with a
  destination.
- No source text rewritten. Facets are views of stored fields
  (`docs/composer-design.md` §12).

## 2. Who decides what

**The reader decides intent. The composer decides geometry.** The reader says
*what* goes *where in reading order* and *how it should look*. The composer
works out rows, bands, pages, splits and cuts, and says why.

| Decision | Who decides | Default | Where it is set |
|---|---|---|---|
| Which sources feed a section | Reader | Preset | Section selection (exists) |
| Section order (what comes first in the paper) | Reader | Preset | Layout order (exists, JSON only today) |
| Pages per section | Reader | Preset | `section.pages` (exists) |
| Block order inside a section (priority) | Reader | Preset | Block order (exists, JSON only today) |
| **Look of a block** | Reader, or *Automatic* | Automatic for new blocks; the type default for existing blocks | `block.look` (new, §11) |
| **Width of a block** | Reader, or *Automatic* | Automatic | `block.width` (new, §11) |
| Column span, band, row, page | Composer | Recipe or solver | Never authored |
| Look when Automatic | Composer | Type default unless a change keeps an item or closes ≥ 3 rows (§7) | — |
| What splits and where it jumps | Composer | §8 of composer design | — |
| What is cut, and why | Composer | Budget, then ceiling | — |

So the reader gets real control without managing a grid:

- **Level 0 — pick a preset.** Everything is automatic and looks right.
- **Level 1 — arrange.** Reorder sections and blocks, choose which sources
  feed them, set pages. This is the "where everything goes" control: position
  in reading order, which on a newspaper page means top to bottom, lead first.
- **Level 2 — shape a block.** Look (*Automatic*, Covers, List, Headlines…) and
  width (*Automatic*, Narrow, Half, Wide, Full).
- **Level 3 — draw the page** (later, §16). Authored areas: the reader draws
  rectangles on the page, and the composer fills them.

Width maps to spans: Narrow = 4, Half = 6, Wide = 8, Full = 12. Width is a
constraint, not a coordinate: the composer still decides the band and the
page.

> `docs/paper-page-design.md` lists "user-chosen column counts" as a non-goal.
> In that document and ADR-0017, "column count" is the text columns inside a
> story (rule 1, "Measure in columns"), which stays composer owned. Block width
> is a different control (§18, D1). The looks ADR rewords the non-goal to
> "user-chosen text column counts".

## 3. Vocabulary

One term per concept. "Presentation" already means the reader's modes
(Newspaper, Magazine, Single page; `docs/reader-rebuild-design.md`), so this
design never uses that word for an item's appearance.

| Term | Meaning |
|---|---|
| **Facets** | A small typed view of one item: title, subtitle, art, when… (§4). |
| **Look** | How the items of one block print: one entry of the closed catalogue (§5). |
| **Look family label** | The reader-facing name of a look for a type ("Covers", "Calendar"). |
| **Width** | The reader's column constraint for a block. |
| **Recipe** | One of the six fixed span patterns (`arrange.candidates`). |
| **Arrangement** | The spans and looks of every block in one section. |
| **Engine** | What chose the arrangement: `recipe` or `solver`. |
| **Node** | One full walk of a section (`_fit_section`) for one arrangement. |
| **Probe** | One cheap light-model estimate of an arrangement (§9.4). |

## 4. Facets

### 4.1 The shape

```python
@dataclass(frozen=True, slots=True)
class Art:
    url: str
    aspect: tuple[int, int]      # from width/height, else the type's default aspect

@dataclass(frozen=True, slots=True)
class Facets:
    title: str                   # always present (envelope title)
    subtitle: str | None = None  # artist, channel, author, venue, studio
    art: Art | None = None
    when: datetime | None = None # starts_at / airs_at / published_at, tz-aware
    when_kind: Literal["published", "starts", "airs"] = "published"
    duration_s: int | None = None
    place: str | None = None     # venue, city, platform
    badge: str | None = None     # "Ep 7", "#3", "Live", a rating
    summary: str | None = None   # source summary only; never generated
```

Rules:

- **Facets are views.** Every string is a stored field or a substring of one.
  No string is composed by the composer except fixed separators the renderer
  draws ("·").
- **Pure and typed.** `facets_of(item_type, title, payload) -> Facets` lives in
  `backend/app/composition/facets.py`, with no I/O.
- **`when` reuses the item time axis.** `itemtime.py` (ADR-0037) already owns
  which payload key is an item's time. Facets read it there; they never parse
  a second time key.
- A value with the wrong type is ignored, not raised (same rule as
  `itemtime.py`): a drifted payload never breaks a compose.

### 4.2 Adapters

One adapter per first-party type, plus a generic fallback for every other type.

| Type | subtitle | art | when | duration | place | badge |
|---|---|---|---|---|---|---|
| `article` | byline, else feed name | `payload.image` | published | — | — | `longform` tag → "Long read" |
| `event` | — | `payload.image` if present (`all_events` sets none today → plate) | `starts_at` (starts) | — | `payload.location` | — |
| `video` | channel | thumbnail (16:9 default) | published | `length_hint.duration` | — | — |
| `audio` / podcast episode | show | show art (1:1) | published | `length_hint.duration` | — | episode number |
| `release` | repository | — | published | — | — | version tag |
| `status_event` | service | — | published | — | — | status |
| *generic* | `payload.subtitle` | `payload.image` | `itemtime`, else published | `length_hint.duration` | `payload.place` | `payload.badge` |

The generic keys (`subtitle`, `image{url,width,height}`, `place`, `badge`) are
**documented conventions** in `docs/plugins.md` §3, not a manifest change. A
dropped-in plugin that fills them gets every look for free. The plugin API does
not change, and plugins still import only the SDK.

Future types (§16: `track`, `album`, `anime_episode`) add an adapter row and a
default look. They change nothing else.

## 5. The looks catalogue

Six looks. Each one has the same name in the backend registry
(`backend/app/composition/looks.py`) and the frontend registry
(`frontend/src/lib/looks/index.ts`). A parity test fails when they differ.

Each registry entry declares:

```python
@dataclass(frozen=True, slots=True)
class Look:
    name: str
    min_span: int
    max_span: int
    needs: frozenset[str]               # facet names the look uses as its anchor
    flow: Literal["columns", "stack", "grid", "grouped"]
    unit: str                           # the page-contract reading unit (§5.8)
    narrower: str | None                # the look to use when the span is too narrow
    measure: Callable[..., tuple[int, ...]]  # rows per entry, or per body block
```

### 5.1 `story` — the article (exists)

- **For:** articles, newsletters, long reads, a single event with a write-up.
- **Draws:** kicker (lead only), headline, deck, byline, plate, body in columns, jump line.
- **Spans:** 6–12. **Flow:** columns. **Narrower:** `brief`.
- **Measure:** unchanged (`rows_of` with `ROLES["story"|"lead"]`).
- **Unit:** `lead` / `story` (existing contract units).

### 5.2 `brief` — In Brief (exists)

- **For:** short news, rail entries, anything without a body worth reading on the page.
- **Draws:** headline, one or two lines of summary, source.
- **Spans:** 4–12 (a rail at 4; a brief list at 6+ sets two columns at 12).
- **Flow:** stack. **Narrower:** `line`.
- **Measure:** unchanged (the atomic brief entry in `rows_of`).
- **Unit:** `brief`.

### 5.3 `line` — listings and index (new)

- **For:** headlines-only, charts ("Top 10"), release notes, status events, the most compact choice for any type.
- **Draws:** `title · subtitle · when/badge` on one line. Option `numbered`: a numeral gutter (charts).
- **Spans:** 4–12. At 8+ the entries set in two columns, like a newspaper index.
- **Flow:** stack. **Narrower:** none (it is the floor).
- **Measure:** `lines_of(title + " · " + subtitle, line_spec at the column width)`, at most 2 lines, at a compact leading; pixel heights are summed per entry and rounded to rows once per group, exactly as briefs do (lesson 31fb26a8: summing small-type heights before rounding).
- **Unit:** `line` — max 2 lines, truncated with an ellipsis that the contract states.

### 5.4 `row` — listings with a thumbnail (new)

- **For:** podcasts, music lists, video lists, anime watch lists, compact events.
- **Draws:** a square thumbnail at the left, title (≤ 2 lines), a meta line (subtitle · duration or when · badge).
- **Spans:** 4–12. The thumbnail is 2 rows square at spans 4–6 and 3 rows at 8+ (at 8+ one line of summary may print: the "card" case without a separate look).
- **Flow:** stack. **Narrower:** `line`.
- **Missing art:** the thumbnail slot keeps its width and prints a tonal plate with the type's glyph, so the text column aligns down the block.
- **Measure:** `max(thumb_rows, text_rows) + ROW_GAP_ROWS` per entry, where `text_rows` sums the title and meta pixel heights before rounding.
- **Unit:** `row` — title max 2 lines, meta max 1 line, summary (8+) max 1 line.

### 5.5 `tile` — covers and grids (new; generalises media panels)

- **For:** album covers, video thumbnails, anime posters, photos.
- **Draws:** a picture at the block's tile aspect, then a caption: title (≤ 2 lines) and subtitle (1 line).
- **Spans:** 4–12. Tiles across: 2 at spans 4–8, 3 at 9–11, 3 or 4 at 12 (4 only for aspects 1:1 and 2:3, so a poster grid stays legible).
- **One aspect per block.** The block's tile aspect is the most common art aspect among its items (ties: the first item's). Other pictures are cropped to that box (`object-cover`, which the composer design allows as "cropped to a declared box", §5 rule 5). A grid never has ragged rows.
- **Missing art:** a typographic plate (title on tone), the same box. The grid stays whole.
- **Flow:** grid, with a header and footer as panels have today; it continues whole on the next page (ADR-0017 unchanged).
- **Narrower:** `row`.
- **Measure:** `picture_rows(tile width, block aspect) + caption_rows`, where `caption_rows` sums the title and subtitle pixel heights. This replaces `_place_panel`'s picture-only rows; panels gain captions.
- **Unit:** `tile` (exists as a placement role) — caption title max 2 lines, subtitle max 1 line.

### 5.6 `agenda` — What's on (new)

- **For:** events, anime airing schedules, release calendars: anything with a future `when`.
- **Draws:** grouped by local day: a day header ("Sat 14 Nov"), then entries with a time stub at the left, title (≤ 2 lines) and a meta line (place · badge).
- **Offered only** when the block's selection admits a type with a time axis (`itemtime`). Items without a `when` sort last, under a "Date to be announced" group. No item changes look inside the block.
- **Day grouping** uses the paper owner's timezone, which is frozen with the edition so the grouping is deterministic and a past edition never moves.
- **Spans:** 4–12. At 8+ the day groups set in two columns.
- **Flow:** grouped. **Narrower:** `row`.
- **Measure:** `DAY_HEADER_ROWS` per day change + per entry `max(stub_rows, text_rows) + gap`, pixel-summed per group.
- **Unit:** `agenda` — title max 2 lines, meta max 1 line.

### 5.7 `contents` — What's inside (ADR-0045)

- **For:** a front-page block that names the stories other sections print, with
  the page each one runs on. A paper's oldest courtesy: the contents line.
- **Draws:** one headline (≤ 2 lines), a dot leader, and the page letter the
  composer resolved after the solve.
- **Where its entries come from:** the keys `from` (section keys) and `tags`
  (item tags), not the section's feed. It prints items the named sections print
  in full, so a cut story prints no pointer at all.
- **Order:** the `from` order, then each section's own rank order. `max` is
  the pointer count.
- **Spans:** 4–12. **Flow:** stack. **Narrower:** `line`.
- **Measure:** `POINTER_MAX_LINES` headline lines plus the entry gap, per entry,
  pixel-summed. The page letter is drawn inside those rows, so it is free.
- **Unit:** `line` in `docs/page-contract.md` (§3.5 bounds the pointer itself),
  and its own `ROLE_TYPE_PX` key so the type ladder stays honest.

### 5.8 The page contract

New reading units `line`, `row`, `agenda` and captioned `tile` are added to
`docs/page-contract.md` §4 and `page_bounds.py`, with line maxima and the stated
truncation above, and to `ROLE_TYPE_PX` with **their own named type sizes**.
No look borrows another role's key (lesson 99120574: a role key that doubles as
another measurement drifts silently).

RULE-006 applies to every new look: the measurement uses the same face, size,
leading and spacing that the component draws. The browser calibration proof in
`docs/paper-page-design.md` ("Calibration") is extended to every look.

## 6. Looks per source type

**Eligibility is derived, not declared by type.** A look names what it needs (`story` needs a title and a
body; `tile` needs art and a title); an item carries what it has. A look is eligible for an item when the
item carries every field the look needs (`composition/capability.py`). The old per-type "Allowed" table is
gone: it was a second opinion nobody consulted, and it disagreed with the derivation on every kind — a
`release` carried no art yet the table allowed a `row`, and every kind carries a `when`, so `agenda` is
derivable where the table refused it.

The table below keeps the **default** per type, which is a genuine choice about what a type usually is.
The reader sees the family label, never the internal name.

| Source type | Default | Eligible (derived from the item's fields) |
|---|---|---|
| Articles, newsletters | `story` (lead/story), `brief` in a rail | with a body: story, brief, line · without: line |
| Music (track, album) | `tile` 1:1 | with art: tile, line · without art: line |
| Podcasts | `row` | with art: row, tile, line · without art: row via its own art field, else line |
| Video | `tile` 16:9 | with art: tile, row, line · without art: row, line |
| Anime | `tile` 2:3 | with art and a date: tile, row, agenda, line · with art only: tile, row, line |
| Events | `agenda` | with a date: agenda, row, line · without one: row, line |
| Releases, status events | `line` | with art: line, row · without: line |
| Photos | `tile` | art: tile (a photo has no body, so nothing that sets one) |
| Unknown plugin type | `brief` | whatever its fields carry; a type is not required to be known |

A block draws one look for all its items, so it offers the **intersection** of what its items can carry
(`block_fields`). A block with no items carries no statement about its material and refuses nothing. Its
default is the default of the block's first selected type, and otherwise `brief`.

## 7. Resolving a block's look

Deterministic. It runs once per block per arrangement, so the solver can vary it. Capability is checked
**first**: a look whose `needs` the block's items cannot meet is refused with `because: "unmet"`, the missing
fields named, and the next eligible look is tried (`docs/looks-and-arrangement-design.md`, ADR-0076).

```
resolve(block, span, items):
    fields = intersection(fields_of(item) for item in block.items)   # None when no items
    if block.look is a concrete look:
        wanted, chosen_by = block.look, "reader"
    elif block.look == "auto":
        wanted, chosen_by = <arrangement's choice for this block>, "automatic"
    else:                                 # legacy layout: no look key
        wanted, chosen_by = default_look(block), "type_default"
    look, adjusted_from, because = wanted, None, None
    while span < LOOKS[look].min_span or role_forbids(block, look):
        adjusted_from = adjusted_from or wanted
        because = "too_narrow" if span < LOOKS[look].min_span else "role"
        look = LOOKS[look].narrower       # story→brief→line, tile→row→line, agenda→row→line
    return look, chosen_by, adjusted_from, because
```

- **Role rules come first** (lesson 120b6cb4): a lead is always `story`; an
  authored rail is `brief`, `line` or `row`, never `tile` at 3 across. These
  are hard rules checked before scoring, as `honours_roles` does today.
- **Automatic prefers the default.** The solver may choose a different look for
  an Automatic block only when the change keeps an item (fewer drops) or closes
  at least `AUTO_LOOK_MIN_GAIN_ROWS = 3` rows of fill. A gain in hierarchy or
  rhythm alone never changes a look. This keeps the paper from swapping covers
  for lists every morning, with no need to read yesterday's edition.

## 8. Cohesion rules

1. **A block draws one look.** Items never switch look inside a block. Missing
   art becomes a plate; a missing `when` goes to "Date to be announced".
2. **A tile grid has one aspect.**
3. **A page uses at most three looks in one band,** so a band never becomes a
   sampler. (A soft rule: it is added to the rhythm term, §9.3.)
4. **Looks use the paper's type ladder.** The new type sizes join
   `TYPE_LADDER`; `TYPE_SIZES_PER_PAGE_MAX` still holds.
5. **Every look works in all three reader modes.** In Single page and on a
   narrow viewport: tiles go 2 across, two-column lines and agendas collapse to
   one column, rows keep their thumbnail. No look needs JavaScript; print
   keeps the structure.

## 9. The arrangement engine (solver)

### 9.1 Boundary

The solver returns **choices**, never placements:

```python
@dataclass(frozen=True, slots=True)
class Arrangement:
    name: str                    # a recipe name, or a stable encoding "8,4|6,6;tile,row"
    spans: tuple[int, ...]       # one per block
    looks: tuple[str, ...]       # one per block, after resolve()
    engine: Literal["recipe", "solver"]
```

`_fit_section` (unchanged) lays out each arrangement. Jumps, continuations,
cuts and the budget shed loop therefore exist in one place only. The contract
gate (`_enforce_contract`) runs on the winner, as today, and a solver test runs
it on every node.

### 9.2 When it runs (implicit)

There is no switch. The solver runs for a section only when its layout leaves
a choice that the recipes cannot cover:

- a block with `look: "auto"` that allows two or more looks, or
- a block `width` that no recipe honours, or
- (later, §16) authored areas.

Every other section uses the recipes, exactly as today. Existing layouts have
no `look` and no `width` keys, so **existing papers compose byte-identically**
and their golden files do not change.

### 9.3 Objective

The objective does not change: `(len(dropped), score(...), index)`, with
`score = W_FILL·fill + W_HIERARCHY·hierarchy + W_RHYTHM·rhythm`. Recipes have
indices 0–5 and solver arrangements get 6+, in generation order, so **a tie
goes to a recipe**. The "three looks per band" rule (§8.3) adds to `rhythm`.

### 9.4 Search: seeded neighbourhood search with probes

1. **Seeds.** The recipes that honour roles and widths, each with every
   Automatic block at its default look. Seeds are walked first, so the result
   is never worse than the recipe engine.
2. **Neighbours** of the current best, generated in a fixed order: for each
   block in authored order, (a) the next span step (4 → 6 → 8 → 12, then down),
   (b) the next allowed look (Automatic blocks only), (c) a band break before
   it. One change at a time.
3. **Probe before walking.** A light model estimates each neighbour from
   cached heights (rows per item, span and look) and a band packing. When the
   estimate cannot beat the best key on `(dropped, fill)`, the neighbour is
   skipped without a walk. A probe is cheap and also counted.
4. **Walk** the surviving neighbours in order (the node budget counts these
   walks). Move to a better neighbour and repeat from step 2. Stop at a local
   optimum or when the budget runs out.

This is deterministic: fixed generation order, integer keys, no randomness,
no dict iteration order, no clock.

### 9.5 Budget and fallback

| Budget | Initial value | Counted in |
|---|---|---|
| `SOLVER_NODES_PER_SECTION` | 48 walks | `_fit_section` calls |
| `SOLVER_NODES_PER_PAPER` | 384 walks | all solver sections together |
| `SOLVER_PROBES_PER_SECTION` | 2 000 | light-model estimates |

The values are calibrated by the benchmark (§13) and recorded in the ADR.
When a budget runs out, the solver **keeps the best arrangement found so far**
and records `fallback: "budget"`. Because seeds go first, that arrangement is
never worse than the recipe engine. If no seed honours the widths (an
authored width no arrangement can meet), the section uses the recipes without
widths and records `fallback: "infeasible"`, so a compose never fails.

### 9.6 Determinism traps (each one has a test)

- No wall-clock limit anywhere. Budgets are counts.
- The measurement cache is keyed by `(item_version_id, look, span, role)` and
  shared across nodes. Iteration over it is never used for ordering.
- The tie-break is the arrangement index, then nothing: indices are unique.
- The owner timezone used by `agenda` is an input frozen with the edition.
- Two machines, three runs each, byte-identical placement rows.

### 9.7 Tools

Branch-and-bound / neighbourhood search is hand-written (about 200–300 lines
in `backend/app/composition/solver.py`), with no new dependency. CP-SAT
(`ortools`, with `num_workers=1` and `max_deterministic_time`) is a §16 option,
to evaluate only if a benchmark shows that the hand-written search cannot reach
good pages within budget, for example with authored areas. z3 is not planned:
the constraints are numeric, not logical. `rectpack` packs rectangles but does
not compose a page.

## 10. Reasons and "Why here?"

Two new reason codes. Both are structured and contract-tested
(`test_ranker_reason_contract` pattern). Both are gated: ADR plus contract test.

**`presented_as`** — on every placed item:

```json
{"kind": "layout", "code": "presented_as",
 "params": {"look": "row", "chosen_by": "reader|automatic|type_default",
            "adjusted_from": "tile", "because": "too_narrow|role",
            "placeholder": "art|when|null"}}
```

**`arranged`** — on every placed item of a section (the same params for the
section):

```json
{"kind": "layout", "code": "arranged",
 "params": {"section": "listening", "engine": "recipe|solver",
            "arrangement": "lead_side | 8,4|6,6;tile,row",
            "deciding": "fill|hierarchy|rhythm|drops|role|tie",
            "margin": 6, "fallback": "budget|infeasible|null"}}
```

`deciding` is the highest-priority term on which the winner beats the best
seed. The weights are lexicographic, so exactly one term decides. `margin` is
that term's difference (rows for fill, items for drops).

**Reader copy** (the frontend owns the words; the backend sends only codes):

| Reason | Copy |
|---|---|
| `presented_as`, reader | "Shown as a list, as you set for Listening." |
| `presented_as`, automatic | "Shown as covers: they fit this page best." |
| `presented_as`, adjusted, too_narrow | "Shown as a list: covers do not fit beside the lead." |
| `arranged`, solver, fill | "Arranged to fill the page: 6 more lines than the standard layout." |
| `arranged`, solver, drops | "Arranged so 2 more stories fit today." |
| `arranged`, recipe | "Standard layout." |
| `arranged`, fallback budget | "Best layout found in the time allowed." |

**"Why here?"** Reasons are stored, and the reader can now read them:
`frontend/src/lib/layout/why.ts` turns each documented code into a sentence and
`WhyHere.svelte` shows the deciding one beside the matched source and the frozen
`presented_as` (TASK-DK0095, accepted as built rather than as designed — the
`arranged` reason waits for the solver, TASK-DK0076). The popover reads only
stored reasons and prints no item content. It is mounted where a reader has one
story in view: the article surface and the readable fallback sheet — not inside
the placed sheet, where a control would either shift a measured row or sit
unreadably small.

## 11. Data, API and versioning

- **Layout.** Two optional block keys in **schema 3** (§18, D2): `look`
  (`"auto"` or a look name) and `width` (`"auto"|"narrow"|"half"|"wide"|"full"`).
  Old layouts omit them and mean "type default, fixed" and "auto", so no
  existing layout changes meaning. Unknown values are refused on save (T4 adds
  the save-time validator) and fall back to the default on read, as
  `blocks_of` already does for a bad `style`.
- **Width and roles.** A role rule wins over a width: a lead is never Narrow
  (a story needs span ≥ 6). The composer records `presented_as.because: "role"`
  and the block prints at the nearest legal width.
- **Placement.** `display.look` (the resolved look) and `display.facets` (the
  short facet strings and the art box; never the body) are **frozen on the
  placement** (§18, D3), so a past edition prints identically even after an
  adapter changes. `edition_items` stays append-only.
- **API.** `EditionItem` gains `look` and `facets`. The OpenAPI document and
  the generated client change (`--full` gate).
  - **Order of work (T2, shipped).** `facets` is derived **on read** from the
    stored version, so every edition has it, including one composed before the
    field existed. Freezing it on the placement is T3; the read path then
    prefers the frozen copy. Deriving only at compose time would have left old
    editions without facets and forced a second adapter in the frontend.
  - **Shipped in T3.** The composer resolves a look per block, freezes it and
    the item's facets on every placement, and stores an agenda entry's day
    header label where its row was charged. The read path prefers the frozen
    copy; a placement with no `look` (an edition below version 8) keeps the
    role path it printed then, so an old paper is unchanged.
  - `look` reaches the API in T3, with the new looks. A resolved look now
    would send an authored brief to the type default and an event to `agenda`,
    which has no component yet, so the page would change.
- **Versioning.** `COMPOSER_VERSION` goes from 7 to 8 when the first new look
  ships (T3); the solver (T6) is version 9. Editions keep the version they were
  composed with.
- **Media panels.** `block.media` keeps working and maps to `look: "tile"`
  with the media type as the selection, so schema-3 layouts with panels compose
  as today until they opt into a new look.

## 12. Frontend

- `frontend/src/lib/looks/`: `Story`, `Brief`, `Line`, `Row`, `Tile`,
  `Agenda` components and `index.ts` (`lookFor(name)`). They read `facets`, so
  no look branches on item type. The per-type renderers (`Article`, `Video`…)
  stay as the **body** renderers used inside `Story` and the reader's article
  view.
- `SectionBlock.svelte` and `LeadStory.svelte` switch from `rendererFor(type)`
  to `lookFor(display.look)`, with `rendererFor` as the fallback for editions
  composed before version 8.
- **Accessibility.** A tile's image `alt` is the item title; agenda days use
  `<time datetime>`; a numbered line list is an `<ol>`; the "Why here?" popover
  is a real button with focus return.
- **Settings.** A block card shows *Look* and *Width* as menus with small
  visual previews (drawn from the reader's own items when they exist, else a
  fixture). The source card shows a shortcut: "Appears in Listening as
  Covers ▾", which edits the block. The look is stored in one place only.
- Svelte work follows `frontend/AGENTS.md` and the Svelte skills; every new
  component gets a render test.

## 13. Performance budget

Agreed with the owner: **with the solver on, a compose may cost at most 50%
more than the recipe engine, and at most 1.5 s, on the largest ADR-0032 shape**
(24 sections / 51 items; 893 ms with recipes today, measured before the
ADR-0033 change, so the baseline is re-measured first).

- The benchmark runs the ADR-0032 and ADR-0033 shapes, each with every section
  set to Automatic look and width (the worst case), and records p50 and p95
  over repeated runs.
- The budgets in §9.5 are tuned until the worst case holds the limit. If it
  cannot, the per-paper budget wins over page quality, and the ADR records the
  trade.
- The measurement cache extends to `(item, look, span, role)`; each item is
  measured once per look and span for the whole compose (TASK-DK0072 rule).

## 14. Proof

Each test name is written before code. Grouped by task.

**T1 facets and registry (no behaviour change)**
- `test_facets_are_views_of_stored_fields` — every facet string is a stored field or a substring.
- `test_facets_ignore_drifted_payload` — wrong types are ignored, never raised.
- `test_facets_when_uses_itemtime` — an event's `when` is `starts_at`.
- `test_legacy_layout_resolves_type_default` — no `look` key → type default, `chosen_by: type_default`.
- `test_roles_are_name_keyed` — `role_name` of a constructed equal role is its name.
- golden: `test_deterministic_compose` unchanged byte for byte.

**T2 frontend looks (no visual change)**
- `looks.parity.test.ts` — backend and frontend look names match.
- render tests for `Story` and `Brief` against today's snapshots.

**T3 new looks**
- `test_line_rows_sum_pixels_before_rounding`, `test_row_thumb_grows_at_wide_span`,
  `test_tile_grid_uses_one_aspect`, `test_tile_missing_art_keeps_box`,
  `test_agenda_groups_by_owner_day`, `test_agenda_undated_sorts_last`.
- `test_look_narrows_when_span_too_small` — tile at span 4 beside a lead → `row`, reason `too_narrow`.
- `test_rail_never_holds_three_up_tiles` — the role rule fires before scoring.
- contract: every new unit has a line max and a type size of its own (`test_page_contract_doc` extended).
- browser calibration: every look's used rows match its reserved rows on a composed fixture.
  **Open:** TASK-DK0093 ships the four looks and a server-render test that each draws
  its facets; the browser calibration (a composed version-8 fixture plus a
  Playwright measurement of drawn versus reserved rows) is still owed, and the
  task says so in its Blockers.

**T4 look and width choice**
- `test_block_look_round_trips`, `test_unknown_look_refused_on_save`,
  `test_source_shortcut_edits_block`; Playwright: change Spotify to List, recompose, see rows.

**T5 "Why here?"**
- render test: the popover lists the matched source and the `presented_as` copy; keyboard open/close.

**T6 solver**
- `test_solver_never_worse_than_recipes` — on a fixture pool, key(solver) ≤ key(best recipe).
- `test_search_matches_exhaustive_on_small_sections` — on sections of ≤ 4 blocks,
  an exhaustive search is the oracle; the solver must find the same key in at
  least 95% of fixture sections. This is the trigger for revisiting CP-SAT (D5).
- `test_solver_tie_goes_to_recipe`.
- `test_solver_budget_keeps_best_so_far` — forced budget of 1 node → a seed wins, `fallback: budget`.
- `test_solver_infeasible_width_falls_back`.
- `test_solver_deterministic_runs` — three runs, identical rows; CI and a second machine.
- `test_solver_only_runs_with_open_choice` — a legacy layout never calls the solver.
- `test_auto_look_needs_min_gain` — 2 rows of fill do not swap a look; 3 rows do.
- `test_arranged_reason_names_deciding_term`.
- contract gate on every node (test-only hook).
- `bench_compose_solver` — +50% / 1.5 s limit on the ADR-0032 shape.

## 15. Task breakdown (main track)

| # | Task | Issue | Depends on | Gate | Doc trigger |
|---|---|---|---|---|---|
| T1 | Facets and the look registry; `ROLES` name-keyed; legacy look resolution. No behaviour change. | TASK-DK0091 | ADR-0038 (vocabulary) | fast | gated: ADR "Looks and facets" |
| T2 | Frontend look components read facets; parity test; `Story`/`Brief` only. No visual change. | TASK-DK0092 | T1 | `--full` | — |
| T3 | New looks `line`, `row`, `tile` (from panels), `agenda`; contract units; measurement; type defaults; calibration. `COMPOSER_VERSION` 8. | TASK-DK0093 | T2 | `--full` | gated: page-contract ADR |
| T4 | Look and width on the block; source-card shortcut; previews; layout validation. | TASK-DK0094 | T3, TASK-DK0098 (editor) | `--full` | gated: layout schema |
| T5 | "Why here?" popover reading stored reasons; `presented_as` copy. | TASK-DK0095 | T3 | `--full` | — |
| T6 | Solver (TASK-DK0076): seeded neighbourhood search, probes, budgets, `arranged` reason, benchmark. `COMPOSER_VERSION` 9. | TASK-DK0076 | T3, T5 | `--full` | gated: ADR "Arrangement engine" |

T1–T5 deliver reader value without the solver. The solver then has looks to
choose between, so it is worth more.

## 16. Nice to have (after the main track)

Ordered by value for effort. Each item becomes its own task when started.

**New sources and types** (each adds an adapter row and a default look; §4.2)
1. **YouTube channels** through their public Atom feeds, as type `video`
   (thumbnail, channel, duration where present). No API key.
2. **Podcasts** through RSS enclosures, as `audio` episodes (show art, duration,
   episode number).
3. **Anime** through the public AniList GraphQL API: `anime_episode` with an
   `airs_at` time axis (extend `itemtime`, ADR-0037), poster art 2:3. Pairs
   with the `agenda` look ("Airing this week").
4. **Spotify**: new releases from followed artists, a playlist, recently
   played. Needs per-user OAuth through the fetch layer, which is a plugin-auth
   design of its own. Types `track` / `album`, 1:1 covers.
5. **Movies and TV** (TMDB, needs a key), **books** (Open Library), **sports
   fixtures and scores**, **GitHub releases** (exists as `release`).

**More looks**
6. `card` — big art beside text at story size (if `row` at 8+ proves not
   enough).
7. `stat` / scoreboard — a big number with a label (scores, prices, streaks).
8. `quote` — a pull-quote from a story on the same page (needs the
   `Summarizer` seam; links to DK0075 filler).

**Arrangement**
9. **Authored areas** (Level 3, §2): the reader draws rectangles on a page;
   compiled to constraints; a rectangle cursor in the walk for true 2D layouts
   (a rail beside two bands). Needs DK0075 decision 6 and an ADR that reopens
   ADR-0032.
10. **CP-SAT engine** behind the same `Arrangement` boundary, for authored areas,
    if the benchmark shows the hand-written search falls short.
11. **Stability across days**: prefer yesterday's arrangement and looks unless
    today's content needs a change (a soft goal that reads the previous edition).
12. **Pin**: "Always on the front page" per source, and "Lead with this source
    when it has news".

**Reader experience**
13. Live previews in the Look menu drawn from today's real items.
14. "Show me how this would look": compose a preview edition with a changed
    look before saving.
15. A "Why here?" deep view: the arrangement the solver beat, and by how much.

## 17. Alternatives considered

| Alternative | Why not |
|---|---|
| One renderer per type × look | 8 types × 6 looks = 48 components with 48 measurements; drifts (RULE-006). |
| Look stored per source | One block could mix looks: a patchwork page. The owner chose block-level storage, with a source-card shortcut. |
| Item-level look switching for missing art | Breaks the grid. Placeholders keep the block whole. |
| Solver returns placements | A second placement engine: jumps, cuts and continuations would drift apart. |
| CP-SAT first | About 50 MB and a protobuf pin before any measurement. `score` is procedural, so the model is an approximation that still needs a walk. |
| Whole-paper search | Exponential, and it breaks ADR-0032's carried sheet. |
| Strict fallback to the recipe over budget | The owner chose best-so-far; it is never worse and still deterministic. |
| A "use the solver" setting | A switch with no meaning for a reader. It runs implicitly where the layout leaves a choice. |

## 18. Risks and decisions

**Risks**

- **Calibration drift.** Four new looks means four new measurements that must
  match CSS. Mitigation: the calibration proof per look; RULE-006.
- **Automatic churn.** Looks that change daily feel random. Mitigation: the
  3-row minimum gain (§7); stability (§16.11) later.
- **Cost on large papers.** Mitigation: budgets, probes, the shared measurement
  cache, the §13 limit.
- **Layout editor dependency.** T4 needs TASK-DK0098 (the editor and its save
  path). Until it lands, T4 can ship look and width as menus on the existing
  block cards only.

**Decisions (2026-11-01).** The owner delegated these with the instruction
"you decide, with reasoning". Each one is recorded again in its ADR.

**D1 — Block width is a reader control.** Allowed, as four named steps plus
Automatic.
- The non-goal it seemed to break is about text columns inside a story
  (`paper-page-design.md` rule 1 and "Builder discretion"; ADR-0017 rule 1).
  Text columns stay composer owned (`text_columns`).
- The owner asked that a reader can choose where things go. Without width,
  Level 2 has only a look, and a reader cannot say "give Listening half the
  page".
- It is bounded: four values, a constraint and not a coordinate. Roles win
  over it, the contract still holds, and Automatic is a good default. It
  passes the configurability rule: perceivable, a good default, one sentence.
- Action: the looks ADR rewords the non-goal to "user-chosen text column
  counts".

**D2 — Additive keys in schema 3, no schema 4.**
- A schema bump is for a field whose meaning changes. Here no existing field
  changes, and an absent key keeps today's exact behaviour.
- No layout save path or validator exists yet: layouts come from presets
  (`core/papers.py`) and `blocks_of` reads tolerantly, ignoring keys it does
  not know. Old code reading a new layout simply prints the defaults.
- A bundle from a newer instance imports into an older one by the existing
  rule (unknown keys dropped and reported, `layout-and-rendering.md` §3).
- A bump would cost a migration, the generated `layout_schema` value and new
  frontend types, for no change in meaning.
- Trigger for schema 4 later: authored areas (§16.9), which change what a
  block's position means.

**D3 — Facets are frozen on the placement.**
- Editions render from frozen data; "a past edition looks identical years
  later" (`layout-and-rendering.md` §5). `display.runs` already follows this
  pattern.
- RULE-006: the strings the composer measured are the strings the page draws.
  Read-time facets would let an adapter fix change line counts under an old
  edition's reserved rows.
- An adapter fix then reaches new editions only, which matches
  `COMPOSER_VERSION`.
- Cost is small: short strings and an art box, never the body. They are
  stored like reasons and are never logged.

**D4 — The solver chooses among authored choices; it never packs freely.**
- Block order is the reader's priority lever (`_squeeze_order`) and reading
  order equals page order (`composer-design.md` §5, hard rule 6). Free
  packing would reorder blocks, break that rule and make "Why here?" hard to
  answer.
- The solver varies only spans, Automatic looks and band breaks, inside the
  authored order. Free geometry waits for authored areas, with their own
  design.

**D5 — No new dependency now.**
- The space is small: at most about 6 blocks, 4 spans, up to 4 looks. A
  single-change neighbourhood is about 30 arrangements per step, and a walk
  costs milliseconds.
- `score` is procedural (jumps, continuations, budget sheds). A CP-SAT model
  would approximate it and still need a walk per candidate. CP-SAT costs about
  50 MB and a protobuf pin, against the *Lean* principle.
- Revisit trigger, measured rather than argued:
  `test_search_matches_exhaustive_on_small_sections` falls below 95%, or the
  §13 limit cannot be met, or authored areas land.

**D6 — Search per section, not over the whole paper.**
- ADR-0032: the sheet is carried, and each section is scored on the sheet the
  previous winner left, so cross-section effects (a shared page) are already
  counted.
- A section's content depends on its own selection only (`composer-design.md`
  §5.1), so its best arrangement does not need another section's choices.
- A whole-paper search multiplies the spaces of all sections. It cannot fit
  1.5 s on 24 sections, and it would reopen ADR-0032.
