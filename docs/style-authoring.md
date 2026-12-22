# Style authoring: add a section, a subsection, a cover family, a bid term, a face or a mood

You do not write Python. You edit the files in `backend/app/curated/styles/magazine/`.
Most rows are checked when the paper loads: a bad format, claim, field or word row stops the
load and tells you the file, the key, the allowed values and the fix. A format's `row_block`
and `group_block` are composition checks instead (§2). This guide shows one worked example of
each extension. Each example is the row the engine's own probe test uses, so each one is
proven to print.

- `desks.json` — the paper's sections, their formats, and the source claims that route an item.
- `covers.json` — the covers a day may draw.
- `bid_terms.json` — what the editor pays for one measured quality of a story.
- `words.json` — every reader-facing word. No other file holds a sentence the reader reads.
- `faces.json` — every typeface the paper ships, the role it fills, and its licence.
- `mood.json` — the day's tone: three numbers a shape may read.

Words are one more row in `words.json`. A row that names a `name_key`, `detail_key` or
`label` that `words.json` does not state is refused at load.

## See your work

```sh
# one real morning, both frames, then look at the pages at 100%
make reel ARGS="--corpus harness-local/corpus/nightly --days day-2026-11-30"
open harness-local/evidence/edition-reel/latest/index.html

# the typed error, printed beside the spread it stopped
make reel-loop ARGS="--days day-2026-11-30"
```

The loop watches `styles/magazine/*.json`, and on each save it recomposes the day and prints a
bad row's error card next to it: file, key, allowed set,
fix. You do not need a traceback.

## 1. A subsection: YouTube inside Watching

A section that lives under another section names its parent. You add one row to `desks.json`
`desks`:

```json
{
  "id": "watching.youtube",
  "name": "YouTube in Watching",
  "parent": "watching",
  "format": "watch_channels",
  "position": 14,
  "priority": 25,
  "claim": [
    {"path": "facts.kind", "op": "eq", "value": "video"},
    {"path": "facts.outlet", "op": "in", "value": "@mrbeast"}
  ]
}
```

- `claim` is a list of typed fact predicates and the list is an OR: one predicate that holds
  claims the item. A row claims by typed facts only; the retired `subject_claim`/`subject_code`
  shorthand and source-name rules are gone.
- `priority` decides precedence between rows; `position` decides where the section prints, not
  which item it wins. A higher `priority` is tried first.
- `parent` makes it a subsection of `watching` in the contents.
- `format` must name a row in the style's `formats`; `hidden` is a style opt-in row, not a
  reader-hidden choice.

Get it wrong: the outlet fact is misspelled.

```
styles/magazine/desks.json: desks['watching.youtube'].claim.path: unknown fact path
'facts.outletname'. Allowed: facts.album_id, facts.body, …, shape. Fix: Name a typed fact
path, or add the facet to the typed facts contract.
```

## 2. A new section: Podcasts

A top-level section is the same row without a `parent`. It also names the format it prints:

```json
{
  "id": "podcasts",
  "name": "Podcasts",
  "format": "digest",
  "position": 8,
  "priority": 5,
  "claim": [{"path": "facts.kind", "op": "eq", "value": "podcast"}],
  "code": "desk.kind"
}
```

`format` must be a row in `desks.json` `formats`. That row states the blocks the section
prints, how many cells a row holds, whether it spends reading minutes, and whether its rows
group under a head. You do not add code to draw a new section.

Get it wrong: the format does not exist.

```
styles/magazine/desks.json: desks['podcasts'].format: format 'podcasts' is not a style
format. Allowed: agenda, briefing, digest, feature, watch_channels, watch_grid, wire. Fix:
Name a format in the style's formats map, or add that format row.
```

**Compatible fields.** A format row states `row_block` (a block that exists in `blocks.json`),
optional `group_block`, `detail_key`, `costs_minutes`, `rows_across`, `printed_minutes`,
`body_shape`, `module_block`, `module_block_narrow`, `group_by`, `group_label`,
`group_label_none`, `group_count`, `listing_days`, `listing_reach_days`, `prints_all`,
`rank_by` and `list_form` (`briefs` or `rows`). The load does not check `row_block` or `group_block` against `blocks.json`: a `row_block`
naming no drawn block is refused when the composer draws that desk, by `flow/desk_format.py::format_spec`
with the file, the format key, the missing block and the fix; a `group_block` naming no drawn
block is refused then by the block renderer (`the style has no block `<name>``) when a group head
draws. A `group_by` names a typed fact path and pairs with its label rows.
A route's `format` metadata in `forms.json` need not equal the desk's `format`
(`anime.grid` states `watch_grid` on the Anime `digest` desk; `news.front` states `feature`
on `briefing`); there is no route-format equality validator, and the composer reads the
format row, not the route name.

**A wall's row floor.** A desk's `wall` row (`contracts/wall_spec.py::WallSpec`) states the contact sheet's `row_floor_share` (default 0.62): a row the page would squeeze below that share of its wanted height sends its frames to the band at the foot instead of printing as stamps. Change that row alone and the printed wall moves; `size_floor` stays a separate dominance floor (shortest screen against tallest). A share outside `0 < share <= 1` is refused at load. Proof: `backend/tests/test_curated_wall_row_floor.py` (default, override on two desks and both frames, second desk, both packer passes, refusal).

**A tested twin, then one parameter change.** Copy a format row under a new key (a twin) and
point one desk at it: the paper must be identical to the original (same outputs, pricing,
template eligibility and order, rendered result and reasons modulo intentional identity). Then
change one nontrivial parameter on that row — for example `rows_across` from 2 to 3 or
`costs_minutes` — and render the same day: the paper must move in the predicted way. The twin
proves the seam is data, not a format name.

**Empty and fallback template semantics.** `TEMPLATE_ORDER` in `flow/deskflow.py` owns the one
template order per format; a format absent from it falls back to `briefing_lead`. A named
template that is unknown is skipped by `flow/page_templates.py::by_name` while the format order
still offers its fits; template search offers nothing when no template opens on the material.
A desk that states no `compositions` falls back to its `feature`/`wall` shorthand, and a
composition states its own spec and only that one. Do not add empty placeholder keys: the
contract forbids extra fields (`extra="forbid"`), so an unknown or placeholder key is refused.

A `watch_grid` format row may also state `card_when`: typed fact predicates that make an
item's usable portrait still a grid card (`watch-grid-cell`, picture 260-306 px) instead of
a Screening Room slate row. The shipped row states `facts.kind eq episode`; a format with no
`card_when` keeps the Screening Room for every day. The format's `body_shape: program` still
chooses the programme slate where the predicates or a usable still do not hold. The new
measured fact path `plan.form_direction` is a desk composition need: it is true when the
edition names a form direction for the desk (a route the desk's row names), false otherwise.
The Anime row uses it to choose `page.atelier` (needs direction true) on directed nights and
the `page.covers` wall fallback (needs direction false) on undirected nights; the chooser
states `composition.needs_unmet` with `path: plan.form_direction` and every candidate's
reason.

## 3. A cover family: a briefing that leads

A cover family is one row in `covers.json` `families`, plus one entry in a Look's group.

```json
{
  "family_id": "briefing-lead",
  "lead_block": "cover-lead-type",
  "match_code": "briefing_lead",
  "name_key": "cover.name.briefing",
  "contents": true,
  "predicates": [{"path": "plan.brief_count", "op": "gte", "value": 20}]
}
```

```json
"look_families": {"cover": ["quiet", "briefing-lead", "video-lead", "sections",
                             "briefing", "picture-lead", "type-only"]}
```

- `predicates` read the day's measured facts: `plan.lead_present`, `plan.printed_count`,
  `plan.brief_count`, `plan.desk_count`, `plan.lead_kind`, `plan.lead_picture`. One that
  holds admits the family; the first admissible family in the group's order is drawn.
- `lead_block` must be a block `covers.json` `blocks` draws.
- `name_key` must be a row in `words.json`. It is the folio's sentence.
- Exactly one family states `"floor": true`. It is always admissible.

Get it wrong: the group names a family that does not exist.

```
styles/magazine/covers.json: look_families['cover']: unknown cover family 'briefing-lead'.
Allowed: briefing, picture-lead, quiet, sections, type-only, video-lead. Fix: name a cover
family row, or add that row.
```

## 4. A bid term: price a measured quality

The editor scores every story. Each score is one row in `bid_terms.json`:

```json
{"term_id": "slow_sit", "measure": "fit", "weight": 7}
```

- `measure` is one of the five measured qualities: `favourite`, `continuity`, `freshness`,
  `rarity`, `fit`. A row never states a new measurement; it prices one.
- `weight` is what the quality is worth today. The editor adds it and prints the
  measurement's own reason with the story, so the reader can check the claim.

The five rows the paper ships are the design's own prices. Change a number to change the
paper's taste. Add a row to give one quality more weight for a reader who wants it.

Get it wrong: the measure is not one of the five.

```
styles/magazine/bid_terms.json: bid_terms['slow_sit'].measure: no measured capability named
'slowness'. Allowed: continuity, favourite, fit, freshness, rarity. Fix: name a measured
capability, or add its measurement in editor/signals.py.
```

## 5. A face: a movement brings its own display type

The house hand never changes. Its faces set the running head, the folio, the captions and the
body text. A movement may bring its own faces for the title, the numerals and the credits. Every
face is a row, so adding one changes no engine and no component.

One cut is one file. A cut is a static instance: its weight and its optical size sit in the
file, and the reader names the cut and nothing else. `faces.json` holds two blocks:

- `fonts` — one row per cut: `file`, `metrics_id` (the committed width table), `family` (the
  text or display scale), `typeface`, `licence`, `bytes`, `weight`, `opsz`, `roles` and `scope`.
- `faces` — the `fallback` tail of every stack, and `roles[scope][role]`: the cut a role prints
  in that scope. `house` states every role. A movement states only the roles it brings.

The six roles are `display` (a title, a nameplate), `numeral` (a figure set as an object),
`billing` (the small credits a poster sets), `native` (a title in its own script), `body` (the
text a reader reads) and `furniture` (the paper's own marks: running head, folio, section
label, rule label). `body` and `furniture` are pinned to the `house` scope. A caption is not a
mark: it prints the text face through its own type role.

To give the Watching movement a condensed display face:

1. Add the cut to `scripts/instance_curated_fonts.py` `CUTS`, then make the file and its width
   table: `uv run python scripts/instance_curated_fonts.py archivo-narrow-600`.
2. Add one row to `faces.json` `fonts` with the file's bytes and its licence.
3. Name it in `faces.json` `faces.roles.watching`: `{"display": "archivo-narrow-600"}`.
4. Write the reader's sheet: `uv run python scripts/export_faces.py`.

The exporter writes `frontend/src/lib/curated/curated-fonts.css`: one `@font-face` per cut,
family `curated-<cut id>`, and one variable per role per scope. The house hand is
`--curated-face-<role>`. A movement is `--curated-face-<scope>-<role>`. A page of section
`watching` reads the movement's variables. A page of `watching.youtube` reads
`watching-youtube` first, then `watching`, then the house hand. The pins are in the renderer:
`Page.svelte` sets the four movement roles and no others.

What the paper ships today:

| cut | roles | scope | bytes |
|---|---|---|---|
| `fraunces-600-opsz44`, `-400-opsz44` | display, billing, furniture | house | 26,936 / 26,824 |
| `fraunces-600-opsz96` | numeral, display | house | 25,832 |
| `newsreader-400-opsz16`, `-600-opsz16` | body | house | 35,260 / 38,188 |
| `newsreader-400i-opsz16` | body | house | 38,448 |
| `archivo-narrow-600` | display, numeral | watching | 17,816 |
| `archivo-narrow-400` | billing | watching | 17,432 |
| `shippori-mincho-kana-400` | native | watching | 62,176 |
| `shippori-mincho-regular-400` (source) | — | watching | 3,164,376 |

All are OFL-1.1. The licence text sits beside each file in
`frontend/static/fonts/curated/`. A row's `bytes` is checked against the file at test time.

**Coverage.** A row ships the characters its coverage states. The kana Mincho states `kana` in
its cut id: the kana, the Japanese punctuation and ASCII. A kanji is not in it, so the tail sets
it: the tail names a Mincho before a gothic, and the platform draws the kanji. The whole
Shippori Mincho is 8,677,284 bytes. The kana subset is 62,176. The JIS X 0208 kanji set is
2,612 KB as one file, which a phone must not load for one title. A kanji title therefore needs
a split by `unicode-range` or a per-edition subset. That work is not built.

**Get it wrong.** A movement remaps the body role.

```
faces.house_hand_pinned: styles/magazine/faces.json: faces.roles.watching.body names
'archivo-narrow-400'; the house hand fixes `body` to the house scope (art-direction §1, §8);
allowed in a movement: display, numeral, billing, native; Fix: move the cut to
faces.roles.house, or give the movement a display, numeral or billing role.
```

A role names a cut that no row states: `faces.unknown_face`. A face that does not list the role
a scope gives it: `faces.role_not_stated`. A house scope that leaves a role unstated:
`faces.role_unmapped`. A type role that prints an unmeasured face: `cut ... has no metrics id`.

## 6. The mood: three numbers the day states

`mood.json` states the day's tone as three numbers between 0 and 1:

```json
{"saturation": 0.5, "density": 0.5, "playfulness": 0.5, "code": "mood.neutral"}
```

- `saturation` — how much colour the ground may carry. 0 is grey, 1 is full.
- `density` — how much a page may pack. 0 is air, 1 is tight.
- `playfulness` — how far a move may stray from the plain grid. 0 is grave, 1 is loud.

A shape reads `style.mood` and decides. It reads a number, so it needs no range check. The
neutral row is also the default, so a style with no mood row composes exactly as the paper does
today. `style.mood.reason()` states the row as `{kind: "mood", code, params}`, with the three
numbers in `params`. The sentence beside the code is a `words.json` template.

The engine does not measure the day yet (ORDER.md C4 is the contract; the measurement is a
later layer). Change a number to change the tone a shape will read. Do not add a parameter here: a
shape that needs a new one needs a study first.

## 7. A page part: a native-title spine on any section

Any section, subsection or custom section row may state `page_parts`, boxes of style
primitives drawn on the pages that section owns, after its own page procedure. Each part binds
to the page's own items whose typed facts resolve every `{slot}` in its primitives; no engine
line names the section, source or item. The shipped Watching row declares two spines, right
then left margin, for the first two show titles on a page:

```json
"page_parts": [
  {
    "item_index": 0,
    "box": {"a4": [735, 107, 44, 909], "phone": [368, 60, 22, 320]},
    "primitives": [
      {"type": "text", "style": "section.spine", "text": "{entry.native}",
       "writing_mode": "vertical", "z": 4}
    ]
  }
]
```

- `box` is page-space per frame; `primitives` are the plate vocabulary (`text`, `shape`,
  `picture`, `writing_mode`, `z`, effects). The part renders with the frame's own type cell
  (`frame.type_scale`), so the phone column of a token row is what prints there; a vertical run
  that shrinks to fit its box keeps the stated leading ratio and never sets `line_px` below
  `size_px`.
- `item_index` chooses among the page's distinct slotted answers in print order (default 0), so
  episodes of one show print one spine and the next part takes the next show. A part with no
  matching item prints nothing and states no finding; a printed part records `page.part`.
- A custom section or subsection needs only a `desks.json` row with `page_parts`; a second
  desk/source or a reader-chosen custom id uses the same row with no Python change. The
  `section.spine` type role lives in `tokens.json`; tune its size and leading there.
- Proof: `backend/tests/test_curated_page_parts.py` (data-only move/disable, second desk/source,
  dynamic custom section/subsection ids, duplicate and unowned mutations, phone+A4 type cell and
  leading on both refetched nights);

## What you may not do

- You may not state a fact path the contracts do not hold. Paths come from the typed models:
  `facts.*`, `entry.*`, `shape`, `entries`, `body.*`, and the six `plan.*` measures.
- You may not write a sentence outside `words.json`. A missing key is refused at load, not
  printed as English.
- You may not add a format the composer cannot draw. A format row names blocks that exist;
  prove a new format as a twin first and change one parameter to show the paper moves.
- You may not state a family in a component. `frontend/src/lib/curated/curated-fonts.css` is
  generated from `faces.json`, and a test fails when a component names a shipped family.
- You may not move a house-hand role — `body` or `furniture` — into a movement's scope.

## Where these examples are proved

The section, format and claim rows are proved by `backend/tests/test_curated_desk_records.py`
(an unknown format or fact path names the file, key, allowed set and fix; sections claim by
typed facts only), `backend/tests/test_curated_style_fixture.py` (the style validates and the
fixture editions agree) and `backend/tests/test_curated_desk_forms.py` (a desk's stated
composition rows draw their pages). The old sections-records probe path is retired; these
tests are the current proof.

The face and mood examples are proved by `backend/tests/test_curated_faces.py`. It adds one
face row and one role mapping to a fixture style and checks that the reader's sheet grows with
no code change. It also checks that the committed sheet is exactly what the style exports, that
a movement cannot remap the house hand, and that the neutral mood states its reason.
