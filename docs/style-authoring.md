# Style authoring: add a section, a subsection, a cover family or a bid term

You do not write Python. You edit four files in `backend/app/curated/styles/magazine/`.
Every row you state is checked when the paper loads. A wrong row stops the load and tells you
the file, the key, the allowed values and the fix. This guide shows one worked example of
each extension. Each example is the row the engine's own probe test uses, so each one is
proven to print.

- `desks.json` — the paper's sections, their formats, and the source claims that route an item.
- `covers.json` — the covers a day may draw.
- `bid_terms.json` — what the editor pays for one measured quality of a story.
- `words.json` — every reader-facing word. No other file holds a sentence the reader reads.

Words are one more row in `words.json`. A row that names a `name_key`, `detail_key` or
`label` that `words.json` does not state is refused at load.

## See your work

```sh
# one real morning, both frames, then look at the pages at 100%
make reel ARGS="--corpus harness-local/corpus/nightly --days day-2026-11-30"
open harness-local/evidence/edition-reel/latest/index.html

# the typed error, printed beside the spread it stopped
uv run python scripts/edition_reel/loop.py
```

The loop prints a bad row's error card next to the day it broke: file, key, allowed set,
fix. You do not need a traceback.

## 1. A subsection: YouTube inside Watching

A section that lives under another section names its parent. You add one row to `desks.json`
`desks`:

```json
{
  "id": "watching.youtube",
  "name": "YouTube in Watching",
  "parent": "watching",
  "format": "watch_grid",
  "position": 7,
  "priority": 5,
  "subject_claim": [
    {"path": "facts.outlet", "op": "eq", "value": "YouTube TechMedia"}
  ],
  "subject_code": "desk.claim",
  "claim": [{"path": "facts.kind", "op": "eq", "value": "video"}],
  "code": "desk.kind"
}
```

- `subject_claim` is tried before `claim`. It reads a typed fact about the subject, here the
  outlet. Every predicate in the list is an OR: one that holds claims the item.
- `claim` is the section's kind rule. It fires when no subject row above it fired.
- `priority` decides precedence between rows. A higher priority is tried first. `position`
  decides where the section prints, not which item it wins.
- `parent` makes it a subsection of `watching` in the contents.

Get it wrong: the outlet fact is misspelled.

```
styles/magazine/desks.json: desks['watching.youtube'].claim.path: unknown fact path
'facts.outletname'. Allowed: facts.album_id, facts.body, …, shape. Fix: name a typed fact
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
format. Allowed: agenda, briefing, digest, feature, watch_grid. Fix: name a format in the
style's formats map, or add that format row.
```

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

## What you may not do

- You may not state a fact path the contracts do not hold. Paths come from the typed models:
  `facts.*`, `entry.*`, `shape`, `entries`, `body.*`, and the six `plan.*` measures.
- You may not write a sentence outside `words.json`. A missing key is refused at load, not
  printed as English.
- You may not add a format the composer cannot draw. A format row names blocks that exist.

## Where these examples are proved

`harness-local/agent-workflow/evidence/sections-records/probe/` holds the probe test and the
script that adds exactly these four rows to a style. At base the four tests fail; with the
rows they pass, and the judge counts every change as a style row (`DOOR`), never as an engine
edit (`FRICTION 0`).
