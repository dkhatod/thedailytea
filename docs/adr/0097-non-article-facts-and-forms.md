# ADR-0097: A source states a shape and typed facts; the editor owns the printed form

- **Status:** accepted (owner, 23 November 2026, decision 25; Showcase lane draft, widened by Shapes-ADR and Shapes-ADR2)
- **Date:** 2026-11-23
- **Deciders:** owner (decisions 2, 8, 16, 18, 19, 20 and 21, 23 November); this draft proposes the seam below
- **Related:** ADR-0088 amendment 10 §6b, §6d, §7; ADR-0092; ADR-0093; ADR-0094; ADR-0095;
  ADR-0045; ADR-0037; `docs/plugins.md` §1 and §3; TASK-DK0465;
  `harness-local/agent-workflow/evidence/showcase/report.md`;
  `harness-local/agent-workflow/evidence/shapes-adr/report.md`;
  `harness-local/agent-workflow/evidence/shapes-adr2/report.md`
- **Doc tier:** `spec`. No implementation may land until this ADR is accepted and merged.

## Context

A local event, an AniList trending title, a recipe and an airing episode are not articles. Each
asks the reader to do something different. The reader **reads** a story, **follows** a programme,
**goes to** a listing, **compares** a ranking, **claims** an offer before it ends, **does** the
steps of a procedure and **consults** a datum. A newspaper gives those actions different forms.
Today the paper gives every source the reading form. A time, a venue, an ordinal, a price or a
step either prints as prose or prints nowhere.

The goal beyond the goal is a page that an editor made that morning: the reader sees what to do
with each item before reading a word of it. The form must be chosen, not inferred from a score,
and every printed value must be true.

Measured at `788135a5` on the open corpus and the Showcase lane's synthetic probes
(`evidence/showcase/probe-facts.txt`, `probe-blocks.txt`, composed-page PNGs):

- The live day holds 49 AniList items: 47 `kind=article` trending titles and 2 episodes.
  Forty-five trending items reach no printed primitive; 48 of the 49 sit in More. Their stored
  payload has no rank, ordinal, score or movement. See §8 for what the API does state.
- AllEvents appears in **no** open corpus day. Three synthetic events carry `starts_at`,
  `timezone` and `venue`; two parse to a `When` and a `place`; the composed page prints a title
  and a source label, with no time and no venue.
- The live day's two episodes carry no typed payload keys; the adapter parses series, number and
  total from the title and sentence. One has a total. Neither prints.
- `flow/column_items.py:328` formats `item.time` with `strftime("%H:%M")` on an aware UTC instant.
  No zone prints beside it.
- The watch front is a hero still plus tiles. It is the strongest non-article page in the paper;
  a change must keep its grammar, not replace it with a text list.

The owner ruled (23 November, decisions 2, 8, 16 and 18):

1. Plugins state typed facts. The engine owns one form per shape and chooses it.
2. Variety is modelled as **shapes** — what the reader does — not as source kinds. The closed
   vocabulary is Story, Programme, Listing, Ranking, Offer, Procedure, Data.
3. r11 keeps only the deals guard (Cover) and the Programme forms (Fronts). After r11 the landing
   order is Ranking → Listing → Offer → Procedure → Data (decision 21, which replaces 16).
4. Shape is declared per item in `payload.shape`. A missing or unknown shape falls back to Story
   with a structured reason. The manifest is unchanged (decision 18).
5. A stated value stays typed even while its form is unbuilt. Only a form with critic rules prints
   it; the facts adapter does not drop a value to save a later lane work (decision 22).

This ADR states the seam. It changes no payload, contract, manifest or source file.

## Decision

### 1. Three owners, one seam

1. **Plugin.** States the shape and the values its source gives, as typed keys in
   `Item.payload`. It states no form, no rank it did not receive and no converted time without a
   zone. It does not print anything.
2. **Facts adapter.** Translates only the promoted keys below into typed `ItemFacts` values. It
   never invents a missing value, never repairs a contradiction by guessing, and records an
   omission as a structured `limit` reason where the engine must explain it.
3. **Editor.** Owns the shape from the declaration, the form, the desk, the lead and the
   movement. Every decision carries a structured reason. **Flow** draws the chosen form;
   **critic** refuses a row whose printed value has no stated fact; **style** owns ink and rules.

A plugin cannot select a form. A flow module cannot promote a payload key. A fact cannot become a
shape because a layout needs one. The row remains true when no form is available: it falls back
to Story with a reason.

### 2. The closed shape vocabulary

| shape | what the reader does | typical source | form at a glance |
|---|---|---|---|
| Story | follows an argument or a narrative in order; spends minutes | article, post, long video | reading column |
| Programme | follows a show or an episode: what, which and when | AniList episode, YouTube series | tile grid + chronology |
| Listing | decides where and when to go | AllEvents, event page | date rail + rows |
| Ranking | compares an order and its movement | AniList trending fetch | chart column |
| Offer | decides whether to claim now, before a stated end or at a fetch-day price | marketplace deal, shop | end-date strip |
| Procedure | does ordered steps to make or repair something | recipe, guide | numbered method |
| Data | consults one stated value and its date | API metric, status datum | data line |

Shape names are lowercase in `payload.shape` (`"story"`, `"programme"`, `"listing"`,
`"ranking"`, `"offer"`, `"procedure"`, `"data"`) and capitalised in prose. The names are data;
they are not source kinds, desks or CSS classes. One item has one shape.

### 3. Declaration, shared envelope and typed facts

**Declaration.** A plugin adds one key to the item it already publishes. The manifest keeps
`produces = ["article@1"]` (or its present value); no manifest field, SDK version or schema
version changes. Example shape declarations:

```python
payload = {
    "shape": "ranking",
    "ordinal": 3,
    "of": 25,
    "score": {"value": 81, "label": "user score"},
}
```

A declaration absent from the closed set is not an error the reader sees. The facts adapter
writes `shape = "story"` and the editor records
`{kind: "editor", code: "shape.unknown", params: {declared: value, item: item_id}}`.
A missing declaration records `{kind: "editor", code: "shape.missing", params: {item: item_id}}`.
In both cases an unknown shape falls back to Story and the printed row keeps its title, maker and
body. The fallback is never a silent rewrite of the source.

**Shared envelope** (`docs/plugins.md` §3). Every shape requires `title: str`, `external_id: str`
and a maker: a stated `creator: str` or the source name. A plugin may also state `url: str`,
`published_at: ISO-8601 instant`, `image: {url: str, alt: str}` and `length_hint` exactly as it
does today. These keys are not shape-specific and are not repeated in the tables below.

**Promotion.** For each shape the table names the closed keys that may become typed facts. Keys
not named in any table stay in the payload and do not print. A key with the wrong type, a negative
ordinal or an unparsable instant is treated as unstated and gets an omission reason. Required
means required to *use that shape's form*: when a required key is absent, the row prints as a
Story row with the reason named in that shape's section.

### 3.1 Owner answers to Q1-Q3

The owner and architect answered the three open questions on 23 November. Their answers are part
of this seam, not defaults chosen by the drafting lane.

- **Q1 — Listing time grammar (A).** `when` is required and typed. `kind = "instant"` prints a
  stated hour under a day band, with `zone`; `kind = "all_day"` prints `all day` only when the
  source says all day; `kind = "day"` is a stated day-only span with a blank hour rail and no
  `all day` label. With no `when` at all, the value that defines Listing is missing: demote to
  Story with `shape.listing.missing_when`. The page ends when the stated rows end; no placeholder
  row, invented hour or editorial time word fills the foot.
- **Q2 — Offer without an end (A).** A stated price keeps the item in Offer. Without `ends_at`,
  the row prints `price on <fetch day>` in the day position and the amount in the mark, with
  `shape.offer.missing_end`. Only an item with no stated price is not an Offer (decision 19).
- **Q3 — Procedure pieces (A).** One item is one method and one head. Bread and tap are two
  pieces, never two sections under one head. Each piece prints its stated yield, total time and
  ingredients/tools panel before its numbered steps; a quantity stays in the step margin only
  where the source paired a quantity with a step.

### 4. Shape contracts

#### Shape: Story

**Reader:** reads an argument or a narrative in order and decides how much time to give it.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `body` | list of body blocks | one of `body`/`summary` | the source's words; no editor text |
| `summary` | str | one of `body`/`summary` | a stated deck, never a body substitute in print |
| `length_hint` | `{kind: "words"\|"duration", value: int}` | no | existing envelope field; bounds apply (ADR-0093 §3) |
| `picture` | `{url: str, alt: str}` | no | from `image`; unmeasured art is never cropped (ADR-0094) |

**Form:** the reading column — a headline and standfirst, a byline and source in the facts area,
the body in measure, with the picture or the stated minutes as the mark. The position · facts ·
mark row grammar does not fit a continuous read; Story is the one shape with a column form.

**Lead, room, minutes:** may open a front and may lead the cover only by winning the lead
contest. Room is a column span and an article slot. Minutes come from a stated or counted length;
no length prints no minutes and gives no time-based lead.

**Critic refusals:** refuse minutes with no stated or counted length, a byline invented from a
source name, body text the source did not state, and a picture without a stated image.

**Reasons:** `{kind: "editor", code: "shape.story", params: {item}}`;
`{kind: "limit", code: "shape.story.no_text", params: {item}}` when neither body nor summary is
stated; `{kind: "limit", code: "shape.story.no_length", params: {item}}`.

#### Shape: Programme

**Reader:** follows a show: which episode it is, when it airs and how far the reader has got.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `series_id` | str | yes | a stable id, never a series name |
| `series` | str | yes | the name the source states for that id |
| `episode` | int > 0 | yes | the episode the source states |
| `of` | int ≥ `episode` | no | a stated total; no total prints no "of M" |
| `watched` | int ≥ 0 | no | the reader's own progress from the source |
| `airs_at` | ISO-8601 instant | no | a wall clock converted to an instant by the source |
| `zone` | IANA str | with `airs_at` | the zone the source read the hour in |
| `channel` | str | no | a stated channel or outlet |
| `duration_s` | int > 0 | no | a stated length, printed as a label |
| `image` | `{url, alt}` | no | a stated still |

**Form:** the programme grid — position = air hour or episode number; facts = series, `Episode N of M`
and channel; mark = still, stated duration or stated progress. The tile grid on the watch front
is the same form with larger stills (the existing screening room). On phone the tiles become
chronological rows under day bands.

**Lead, room, minutes:** the watch front may open with at least six rows of the same programme
and a stated extent line; the cover is reached only by winning the lead contest. A programme
spends room, not sitting minutes (a10 §6d). `duration_s` prints in the mark and is never charged
as reading minutes.

**Critic refusals:** refuse an hour without a zone, a total the source did not state, a
`watched` above the stated total, an episode without a `series_id`, and a still the source did not
state.

**Reasons:** `{kind: "editor", code: "shape.programme", params: {item, series_id}}`;
`{kind: "limit", code: "shape.programme.missing_zone", params: {item}}` hides the hour;
`{kind: "limit", code: "shape.programme.missing_total", params: {item}}`;
`{kind: "limit", code: "shape.programme.fallback", params: {item, cause}}`.

#### Shape: Listing

**Reader:** decides where and when to go, by scanning the day, then the hour, then the place.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `when` | `{kind: "instant", at: ISO-8601 instant}` \| `{kind: "all_day", date: ISO-8601 date}` \| `{kind: "day", date: ISO-8601 date}` | yes | the source's own start statement; no `when`, no Listing |
| `zone` | IANA str | with `kind: "instant"` | the zone the source read the hour in |
| `venue` | str | yes | a place the source states |
| `city` | str | no | a stated city or district |
| `price` | `{amount: str, currency: ISO-4217 str}` | no | a stated amount and currency; never inferred from "cheap" |
| `free` | bool | no | only when the source states no charge |
| `ends_at` | ISO-8601 instant | no | a stated end of the price, run or day |
| `count` | int > 0 | no | a stated "N of M" or remaining count |

**Form:** the date rail, at A4 and phone — the row grammar is literal here.

1. **Position.** A day band states the date once for its rows. `kind: "instant"` prints the stated
   hour (`HH:MM`) in the rail; `kind: "all_day"` prints `all day`; `kind: "day"` prints a blank rail.
   A band with no hour on any row says so nowhere: no "time unstated", no dash, no invented hour.
2. **Facts.** Title, then venue and stated city. A repeated day numeral beside every row of a dated
   band is not a fact the source stated; the band already carries it.
3. **Mark.** `free`, a stated `price`, or a stated `count`; otherwise the mark is empty. A place the
   source did not state is not promoted into the venue line.

The hour is converted with `zone` and the zone named once in the page's extent line. `all day` is a
source value, not a default for a blank rail. A day-only `when` is a stated value and keeps its row;
a missing `when` demotes the item to Story. The page ends when the stated rows end; it does not print
a filler row or an apology to occupy the foot.

**Lead, room, minutes:** a Local front may open with at least six listings of the same date range
and a stated extent line naming that range; the cover is reached only by winning the lead contest.
Room is about 76 px on A4 and 92 px on phone per row. No sitting minutes. Rows beyond the room go to
More with a keyed count, not to the foot of this page as a truncated list.

**Critic refusals:** refuse an hour without a zone, `all day` without an explicit source claim, a
blank rail with no stated day-only `when`, a date band that contradicts a row, a repeated day numeral
inside a dated band, a venue the source did not state, and a price or count the source did not state.

**Reasons:** `{kind: "editor", code: "shape.listing", params: {item, venue}}`;
`{kind: "editor", code: "shape.listing.all_day", params: {item, date}}` when the source states all day;
`{kind: "editor", code: "shape.listing.day_only", params: {item, date}}` for a stated day-only span;
`{kind: "limit", code: "shape.listing.missing_when", params: {item}}` demotes to Story;
`{kind: "limit", code: "shape.listing.missing_zone", params: {item}}` hides the hour;
`{kind: "limit", code: "shape.listing.mismatched_date", params: {item, band, when}}` refuses the row;
`{kind: "limit", code: "shape.listing.fallback", params: {item, cause}}`.

#### Shape: Ranking

**Reader:** compares an order and asks what moved since the last paper.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `ordinal` | int 1..N | yes | the item's position in the source's returned order |
| `of` | int ≥ `ordinal` | no | a stated list length, not a page count |
| `score` | `{value: number, label: str, of?: number}` | no | a stated value on a named scale |
| `image` | `{url, alt}` | no | a stated cover thumb |

The source's `trending` (activity in the past hour) and `popularity` (users with a list entry)
are Data facts, not ranking facts. They never create an ordinal and never print as a rank.

**Form:** the chart — position = ordinal and our movement; facts = title, source and a labelled
score; mark = a cover thumb when room allows. A first appearance reads `new`, never an arrow from
zero. The score prints as a labelled value (`81 score`) or not at all.

**Lead, room, minutes:** rank `1` may lead the cover, but only if the lead contest picks it. Room
is about 54 px on A4 and 68 px on phone; the lead row is at most 78 px. No sitting minutes.

**Critic refusals:** refuse a rank with no ordinal, an arrow with no ordinal in the previous
edition, a score with no scale label, and any order derived from a score, `popularity` or
`trending`. A missing ordinal sends the row to Story with `shape.ranking.no_ordinal`.

**Reasons:** `{kind: "editor", code: "shape.ranking", params: {item, ordinal}}`;
`{kind: "editor", code: "shape.ranking.movement", params: {item, from_ordinal, to_ordinal, edition}}`;
`{kind: "limit", code: "shape.ranking.no_yesterday", params: {item}}` prints `new`;
`{kind: "limit", code: "shape.ranking.no_ordinal", params: {item}}`.

#### Shape: Offer

**Reader:** decides now whether to claim a thing, while a stated price is still in force.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `vendor` | str | yes | the seller the source states |
| `price` | `{amount: str, currency: ISO-4217 str}` | yes | a stated amount and currency; no stated price, no Offer |
| `fetch_day` | ISO-8601 date | yes | the day our fetch was made; a qualifier, never an invented end |
| `ends_at` | ISO-8601 instant | no | the stated end of that price |
| `zone` | IANA str | with `ends_at` | the zone the source read the end in |
| `base_price` | `{amount: str, currency: ISO-4217 str}` | no | a stated previous price; the only source of a saving |
| `free` | bool | no | only when the source states a zero price |
| `starts_at` | ISO-8601 instant | no | a stated start, already in force |
| `image` | `{url, alt}` | no | a stated product picture |

**Form:** the end-date strip — position = `ends <day>` from `ends_at`, or `price on <fetch day>`
when no end is stated; facts = what is offered and the vendor; mark = the amount with its stated
currency sign. The sign does the labelling: no `PRICE` label sits under the number. A saving prints
as `was <amount>` only when `base_price` is stated; a price without a stated base prints no saving.
A row whose source states no price falls back to Story with `shape.offer.no_price`; every row that
keeps this form carries a price.

**Lead, room, minutes:** Offer never leads and never earns a front by being an offer. Room is about
72 px on A4 and 82 px on phone per row. No sitting minutes. r11 keeps only the deals guard on the
cover: an unstated end cannot buy space there.

**Critic refusals:** refuse a price with no stated currency, an end in the past, an end without its
zone, a saving with no stated base price, a `free` claim with no stated zero price, and any Offer row
with no stated price. An unstated value prints nothing in its slot: no dash, no placeholder, no
engine explanation.

**Reasons:** `{kind: "editor", code: "shape.offer", params: {item, vendor}}`;
`{kind: "limit", code: "shape.offer.no_price", params: {item}}` demotes to Story;
`{kind: "limit", code: "shape.offer.missing_end", params: {item, fetch_day}}` qualifies the price with
the fetch day; `{kind: "limit", code: "shape.offer.missing_currency", params: {item}}` hides it;
`{kind: "limit", code: "shape.offer.stale", params: {item, ends_at}}`.

#### Shape: Procedure

**Reader:** does ordered steps to make or repair something, checking stated quantities as they go.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `title` | str | yes | the method's own name, used as its own head |
| `steps` | list of `{text: str, quantity?: {value: number, unit: str}}` | yes, ≥ 2 | list order is the step order; a quantity belongs to the step that states it |
| `ingredients` | list of `{text: str, quantity?: {value: number, unit: str}}` | no | a stated ingredient panel, printed before the steps |
| `tools` | list of str | no | a stated tool panel, printed before the steps |
| `makes` | `{value: int, unit: str}` | no | a stated output with its unit |
| `duration_s` | int > 0 | no | a stated total, printed as a label |
| `image` | `{url, alt}` | no | a stated picture of the finished thing |

**Form:** the recipe card. One item is one method with **one head per method**: a second method is
another item with another head, never a band inside the first method's steps. A piece prints, in this
order: its head; a panel with the stated yield, total time and ingredients/tools; then numbered
steps. The panel holds a quantity that the source states outside any step. A step's margin holds only
a quantity the source pairs with that step; it is empty otherwise. A short how-to uses the same form
with a tools panel and few steps. On phone the panel becomes a compact band above the same numbered
steps; the step order never changes.

**Lead, room, minutes:** a front needs a contest win and a stated duration with a printable picture;
there is no automatic Procedure front. Room is about 62 px on A4 and 74 px on phone per step plus the
panel. A stated duration is a label, never sitting minutes: the reader is doing, not reading.

**Critic refusals:** refuse a headline over two methods, a step count with no steps, a quantity with
no unit, a duration with no unit, a yield the source did not state, an ingredients panel the source
did not state, a quantity moved from the panel into a step margin without a stated pair, and steps
reordered by the engine.

**Reasons:** `{kind: "editor", code: "shape.procedure", params: {item, steps}}`;
`{kind: "limit", code: "shape.procedure.missing_steps", params: {item}}` demotes to Story;
`{kind: "limit", code: "shape.procedure.missing_unit", params: {item, step}}`;
`{kind: "limit", code: "shape.procedure.no_panel", params: {item}}` when no yield, time, ingredients
or tools is stated, so the steps start under the head.

#### Shape: Data

**Reader:** consults one stated value and its date; it is data, not a story to sit through.

**Facts (closed):**

| key | type | required | truth rule |
|---|---|---|---|
| `metric` | str | yes | the name of the value, keyed on the line |
| `value` | int \| float \| str \| bool | yes | a value the source states |
| `unit` | str | with numeric `value` | the stated scale; no scale, no number |
| `as_of` | ISO-8601 date or instant | yes | when the source's value held |
| `source` | str | yes | the source that stated it |
| `comparison` | `{value: number, label: str}` | no | a stated comparison, never an engine delta |

**Form:** the data line — position = metric name; facts = the value with its unit and `as_of`;
mark = a stated comparison or an empty slot. Several lines share a keyed data box; no number prints
without its metric name on the line or in the box head.

**Lead, room, minutes:** Data never leads and has no front. Room is about 40 px on A4 and 50 px on
phone per line. No sitting minutes; a glance is not a read.

**Critic refusals:** refuse a numeric value with no unit, an undated value, an unkeyed number, a
comparison the source did not state, and a delta presented as ours when it came from the source.

**Reasons:** `{kind: "editor", code: "shape.data", params: {item, metric}}`;
`{kind: "limit", code: "shape.data.missing_unit", params: {item}}` hides the value;
`{kind: "limit", code: "shape.data.missing_as_of", params: {item}}`.

### 5. One form per shape, one row grammar

The row grammar is `position · facts · mark`. Six shapes fill it; Story uses the reading column.
One block family serves the six rows; there is no renderer per plugin and no second form per
shape.

| shape | position | facts | mark |
|---|---|---|---|
| Story | page slot, not a source value | byline, source, body | picture or stated minutes |
| Programme | air hour or episode | series, `N of M`, channel | still, stated duration or progress |
| Listing | stated hour, `all day`, or blank under a date band | title, venue, city | `free`, stated price or count |
| Ranking | ordinal and our movement | title, source, labelled score | cover thumb |
| Offer | stated end day or fetch day | what, vendor | price with its currency sign |
| Procedure | step number | panel, then step text | step-paired quantity or duration |
| Data | metric name | value, unit, `as_of` | stated comparison |

On phone the same order survives: the date rail becomes a narrow hour column, the chart keeps
its ranks, the grid becomes a day-banded chronology, the offer keeps its end column, and the
method keeps its step numbers. No cards, no dashboard, no horizontal scroll.

### 6. Desk, room and minutes as one rule

| shape | desk | lead | room | minutes |
|---|---|---|---|---|
| Story | News, Features, desk-owned | contest | article column | from stated or counted length |
| Programme | Watching | front by six rows; cover by contest | tiles + chronology | none; duration is a label |
| Listing | Local | front by six rows; cover by contest | 76 / 92 px per row | none |
| Ranking | Watching or a sourced desk | rank 1 and contest | 54 / 68 px; lead ≤ 78 px | none |
| Offer | Offers | never; no front by being an offer | 72 / 82 px per row | none |
| Procedure | Home | contest with a stated duration | 62 / 74 px per step | none |
| Data | Data | never | 40 / 50 px per line | none |

Non-story shapes spend **room, not sitting minutes** (a10 §6d). A desk prints the rows its room
allows and sends the rest to More as a keyed count. An item neither on a front nor in More is
curated out with a ledger reason and no printed count (decision 9). A shape never earns a front
by being a shape; it must earn the lead with its facts and a printable form (decision 17).

### 7. Reason codes and refusal grammar

Choice codes are `shape.story`, `shape.programme`, `shape.listing`, `shape.ranking`,
`shape.offer`, `shape.procedure`, `shape.data` with `{kind: "editor", params: {item, ...}}`.
Fallback codes are `shape.missing`, `shape.unknown` and `shape.<name>.fallback`. Omission codes
are `shape.<name>.missing_<fact>` or the named exceptions above, always `{kind: "limit",
params: {item, ...}}`. A critic refusal is a `limit` reason with the printed primitive and the
unstated fact in `params`. Reasons are structured values, never prose.

The critic refuses, at the consuming surface (the printed primitive, not the plan):

- a time without a zone, an `all day` the source did not state, a blank rail with no stated
  day-only `when`, or a date head that contradicts a row's hour;
- a price without a stated currency or a stale end; a saving with no stated base price;
- a rank without an ordinal, an arrow with no previous edition, a score with no scale;
- a total, yield, tally or count the source did not state;
- a headline over two methods, a step count with no steps, a quantity without a unit, a panel
  quantity printed in a step margin without a stated pair, an empty slot in a row;
- any unkeyed printed number, and any count printed for items that did not print.

A missing value prints nothing in its slot. It does not print a dash, a placeholder, an apology
or an engine explanation. The reason lives in the ledger and in More's "how this paper was made"
view (decision 14), not on the page.

### 8. The AniList question, answered from the source

The open question was whether AniList states a rank, a score or movement itself. It does not state
a rank or movement; it states a sort order and two distinct numbers:

- Our AniList query asks for `media(sort: TRENDING_DESC, type: $type, isAdult: false)`
  (`plugins/anilist/anilist/__init__.py`, `TRENDING_QUERY`). The official `MediaSort` reference
  lists `TRENDING_DESC` and `POPULARITY_DESC` as enum values
  (<https://docs.anilist.co/reference/enum/mediasort>). The order the source returns is therefore
  a descending trending order at fetch time. It is an ordered list, not a set of ranked records:
  no `ordinal`, `rank` or `position` field is returned.
- The official `Media` reference defines `trending: Int` as "The amount of related activity in
  the past hour" and `popularity: Int` as "The number of users with the media on their list"
  (<https://docs.anilist.co/reference/object/media>; generated from
  `https://raw.githubusercontent.com/AniList/docs/master/docs/reference/object/media.md`,
  lines 235–253 of that file). `averageScore` is a weighted average of users' scores. These are
  three different values. None is a position in the chart.
- The current plugin's `trending_item` writes a title, url, summary, body and image into
  `payload`; it deliberately writes no rank, score or count. The 47 stored trending titles
  therefore have no ordinal to recover. No backfill may invent one.

**Decision.** From the first fetch that states it, the plugin writes `payload.shape = "ranking"`
and `payload.ordinal` as the 1-based index of the item in the returned `media` list. The editor
never infers an ordinal from `trending`, `popularity`, a score or an alphabetical order. It prints
`rank`/`of` from stated values and a score only when the source states one with a scale.

**Movement is ours.** For each item, the editor compares this ordinal with the ordinal of the same
`external_id` in the previous edition it composed (`trending:{label}:{media_id}` is a stable id).
A rise or fall prints with the delta and a reason naming both editions. No previous ordinal prints
`new`; two consecutive editions with the same ordinal print no arrow. The previous edition is our
own state, not an AniList field, and movement is never tuned after seeing a result.

### 9. Adding a shape

The vocabulary is closed. A new shape requires, in one change:

1. an accepted ADR amendment naming the shape, what the reader does, and its closed typed facts;
2. one form with its position · facts · mark anatomy, and its phone linearisation;
3. lead, room and minutes rules, critic refusals and reason codes in the same vocabulary;
4. a falsifier at the consuming surface: a printed primitive with every required fact, one with
   each unstated value, one at each frame, and one that proves an unknown declaration still
   falls back to Story.

Adding a source, a plugin or a fact value does not add a shape. A source with no existing shape
uses Story until an ADR says otherwise. In short: ADR + form + critic rules, in one change. This
is a `spec` seam: code cannot land on a draft ADR.

### 10. Landing order

r11 lands only the deals guard on the cover (Cover) and the Programme forms on the watch desk
(Fronts). After r11 the order is Ranking → Listing → Offer → Procedure → Data (decision 21,
which replaces decision 16): Ranking has 45 evidence-bearing open-corpus items, Listing has
four, and Listing's lane also adds real event sources. Each landing adds its form, its critic
rules and its falsifier in one unit. Stated values whose form is not built yet stay typed
(decision 22); they do not print until their landing. No landing raises a line ceiling or adds
a renderer per plugin.

## Consequences

### Positive

- The day's non-article material reads as a paper's listings, charts, offers and methods, not as
  missed articles. The reader sees what to do with an item before reading it.
- A new plugin states what its source gives and one shape. It needs no new renderer or desk.
- Times, prices, ranks and movement are checkable facts. A critic can refuse a lie at the surface
  that prints it. The ledger explains every omission without cluttering the page.

### Negative

- The contract will add typed fields and one `payload.shape` key. When this lands, openapi and
  the generated client must be regenerated by the owning lane.
- Historical payloads (45 live-day trending items) have no ordinal. They stay Story rows; no
  backfill can invent their rank.
- Movement needs the previous edition we composed. On a first run every ranked title reads `new`.
- A closed vocabulary slows a plugin that wants a genuinely new action. The ADR step is deliberate:
  a new form and its critic rules must be reviewed together.

### Neutral

- The mockup is static and fictional; no engine behaviour changes with this ADR.
- The display name of a source stays with ADR-0095. Shape does not name a source.

## Alternatives considered

- **One form per plugin:** clearer to draw once, but a new fork for every source and every new
  value. Rejected: the owner asked for one small vocabulary with one owner per decision.
- **Source kinds as shapes:** cheapest to label, but "anilist" tells the reader nothing about what
  to do. Rejected by decision 8.
- **A plugin form hint in the manifest:** simple, but AniList publishes a programme and a ranking
  under one `article@1`, so a manifest cannot name both. Rejected by decision 18.
- **Treat trending titles as articles with a score:** reuses today's row, but prints a ranking
  without a rank and charges sitting minutes for a glance. Rejected by evidence: 45 of 47 live
  trending titles do not print at all today.
- **Derive movement from AniList's `popularity`:** one less state to keep, but it is a count of
  users' lists, not a change in our paper's order. Rejected: it would print a lie.

## References

- `harness-local/agent-workflow/evidence/showcase/report.md` — inventory, gaps and eye review.
- `harness-local/agent-workflow/evidence/showcase/probe-facts.txt`, `probe-blocks.txt` — facts at
  each boundary and the blocks that actually print (ids and counts only).
- `harness-local/agent-workflow/evidence/shapes-adr/report.md`, `probe_shapes.py` — the seven-shape
  falsifier, AniList source evidence, PNG geometry and self-review.
- `harness-local/agent-workflow/evidence/shapes-adr2/report.md`, `probe_shapes2.py` — the eye-review
  falsifier, before/after sheet and decisions 19-21 carried into this draft.
- `docs/mockups/curated-edition/forms-catalogue.html` — fictional A4 and phone specimens for all
  printed forms, including Offer and Procedure.
- `docs/adr/0093-an-item-is-a-kind-over-facets.md`, `docs/adr/0094-a-picture-states-what-its-pixels-are.md`.
