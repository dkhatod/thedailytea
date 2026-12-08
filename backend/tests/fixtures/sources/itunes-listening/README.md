# Listening fixture — a release sheet a form can compose from

| | |
|---|---|
| **Path** | `backend/tests/fixtures/sources/itunes-listening/recorded-2026-12-02.json` |
| **Source** | the public iTunes Search and Lookup API (`itunes.apple.com`), no key and no account |
| **Gives** | 24 releases (album, EP, single) with tracklists, durations, label, release date, genre, artwork address and the engine's own measured palette; 10 podcast episodes with duration, day, description, art and palette |
| **Does not give** | words: no editorial text, no native title, no credits (see *What the source lacks*) |
| **Pictures** | stated by URL and measured on the CDN copy at 3000 px; the bytes are never committed |

This fixture exists so the page can be composed from real material without a network
call and without reading anyone's account (MU0, D210). It is the shape the Listening
movement asked for in D191: *tracklists, durations and the label will be fetched*, and
the page draws its grooves, its side split, its catalogue line and its stock from them.

## Why the material is not the Spotify plugin's own output

`plugins/spotify/spotify/__init__.py` reads one connected account and returns one
`article@1` item per release with `title`, `url`, `published_at`, a one-line `summary`,
`image` and `total_tracks`. It states no tracklist, no track duration and no label. The
owner's decision (D191) sends those three facts to an enrichment; this fixture is that
enrichment's output shape, so a form can be built before the enrichment lands. A form
reads this record by field, so swapping the enrichment for the plugin's own fetch later
changes offers, never layouts (PIONEER-STANDARD §2.5).

## Schema

```
provenance            where the material came from, how many requests, the ceilings
ceilings              per-run request ceiling, artwork size, counts
releases[]            one release, as a sleeve states it
episodes[]            one podcast episode, as a listing states it
```

### `releases[]`

| Field | Type | What a form does with it | Example |
|---|---|---|---|
| `external_id` | string | the item's key; dedupes across a night | `itunes:1890301251` |
| `kind` | `album` \| `ep` \| `single` | the 7-inch / 12-inch / LP form and the rack's size band | `album` |
| `artist`, `title` | string | the kicker and the title block | `Laufey` |
| `title_raw` | string | the sleeve's own wording, before a caption abbreviates it | `Incomprehensible (Live at 3Arena, Dublin) — Single` |
| `label` | string | the catalogue line | `Vingolf Recordings` |
| `label_raw` | string | the licence clause, unedited, for provenance | `2025 Vingolf Recordings under exclusive license to AWAL …` |
| `released` | `YYYY-MM-DD` | the catalogue line's date | `2026-04-09` |
| `genre` | string | a desk's own classification | `Pop` |
| `tracks_offered` | int | the sleeve's stated count | `19` |
| `tracks_fetched` | int | what the lookup actually returned; a form compares the two and states the difference | `19` |
| `total_ms`, `total_mmss` | int, string | the catalogue line's length | `63:54` |
| `sides` | `{index, a_ms, b_ms}` | the side change: the first track of side B and both sides' length | `{index: 9, …}` |
| `tracks[]` | array | the liner notes and the grooves | see below |
| `art.url` | URL | the record's own artwork, 3000 px square | `…/3000x3000bb.jpg` |
| `art.measured_px` | `[w, h]` | whether the pixels hold the printed size (art-direction §5) | `[3000, 3000]` |
| `palette.tones` | 5 hex | the palette strip; colour lineage (§2) | `#302315 …` |
| `palette.night`, `accent`, `ink`, `deep`, `vivid` | hex | the movement's stock and its readable accent, mixed from this sleeve | `#29190f` |

### `tracks[]`

| Field | Type | Use |
|---|---|---|
| `n` | int | the liner note's number |
| `disc` | int | a double album's side; 1 when unknown |
| `title` | string | the liner note |
| `ms` | int | the groove's width: a band is a track's share of the running time |
| `mmss` | string | the duration as the sleeve prints it |

### `episodes[]`

| Field | Type | Use |
|---|---|---|
| `external_id`, `show`, `title` | string | the listing row |
| `released` | `YYYY-MM-DD` | the row's time column |
| `ms`, `mmss`, `minutes` | int / string | the running-time bar, drawn to one 0–120 min ruler |
| `summary` | string | one pull quote, cut at the episode's own first sentence |
| `art.url`, `art.measured_px` | URL, `[w, h]` | the listing's stamp |
| `palette.night`, `accent`, `ink`, `deep` | hex | the page's stock when this episode leads |

## The measured palette is the engine's

`palette.night`, `accent` and `ink` are not a mockup's opinion: they are
`app.core.picture_quality._palette` (the function the picture desk calls at ingest) run
over the same 3000 px artwork. So a page composed from this fixture can be handed the
tones the composed paper would measure, and `lineage.untraceable` stays honest.

## What the source lacks

- **The native title.** A Japanese pressing's obi prints the artist and the title in the
  artist's own script; this source returns romanised fields only, so an obi can carry the
  catalogue line but not the vertical native title. (The Anime desk gets a native title
  from AniList; a music desk would need the store's `ja` storefront or the label's sheet.)
- **Credits.** Producer, engineer, studio and matrix numbers are what a gatefold's inside
  prints. This source has none, so the inside can carry sides, durations and the label,
  never a credits block.
- **The per-track artist.** `tracks[].title` carries a feature as part of the title
  ("House featuring John Cale"), which is how the sleeve prints it, so no join is needed.
- **Images of the object.** No sleeve-back, no label scan, no inner sleeve. The record
  and the obi in the study are drawings, not photographs.

## Re-fetch

```sh
cd harness-local/review/listening-2026-12-02
uv run --project ../../../../thedailytea-wt/integration python fetch.py          # releases
uv run --project ../../../../thedailytea-wt/integration python fetch_episodes.py # episodes
uv run --project ../../../../thedailytea-wt/integration python write_fixture.py  # this file
```

Each script asserts its own request ceiling before every call (`search` 30, `lookup` 30,
`artwork` 30) and prints what it used. The run that produced this file used 22 searches,
21 lookups and 21 artwork downloads, and wrote 24 releases and 10 episodes.

## What this proves for the engine

The fixture is the input to the study in
`harness-local/review/listening-2026-12-02/index.html`: the gatefold, the sleeve page, the
record page, the double A-side, the rack, the programme and the colour field are all drawn
from these fields alone. A move that needed a fact this file does not carry could not be
drawn — that is the test the study ran.
