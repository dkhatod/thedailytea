# Music releases

Keyless new releases from the artists you follow, resolved through MusicBrainz
identity and independent open catalogs. No streaming service, account or API key
is involved.

## How it reads

The plugin declares `consume_follows = true` and reads the host-injected
`ctx.follows`: the reader's canonical MBID rows from the one `music_follows`
preference. It never stores or requests its own follow list.

- **Recent:** one keyless ListenBrainz `/1/explore/fresh-releases/` call for the
  configured `fresh_days` window; only releases whose `artist_mbids` match a
  followed MBID are kept.
- **Backfill:** MusicBrainz release-group browse for followed artists at one
  request per second, bounded by `max_artists` per run and a 45-second in-run
  budget. The cursor lives in `ctx.state`, so a large follow list is finished
  over several runs; partial runs are honest.
- Every item is `album@1` with a full stated date, type, artist credit and a
  MusicBrainz release-group link. Undated rows, unknown types and rows outside
  `include_types` are dropped rather than repaired. Duplicates by release-group
  MBID are kept once. ListenBrainz being unavailable degrades to the MusicBrainz
  backfill with a counts-only log line.

## Settings

`fresh_days` (1-90, default 14), `max_artists` (1-200, default 25),
`include_types` (album, single, ep), `limit` (1-100, default 50). `follows` is
the stable identity value `default`.

## Materials

`materials.json` declares `{"schema":1,"materials":{"album":["deck"]}}`. One
facts adapter (`backend/app/curated/facts/adapters/music_releases.py`) states
`kind="album"`, the artist as creator, and a deck built from the stated type and
release date. No cover art, poster block or body is claimed.

## Credit, terms and limits

MusicBrainz core data is CC0; supplementary data and search indexes are CC
BY-NC-SA 3.0 (only release-group facts and artist credits are kept). ListenBrainz
listen data is CC0. Both require a contact User-Agent and at most one request per
second; the plugin sends `TheDailyTea/1.0 (https://github.com/dkhatod/thedailytea)`,
spaces MusicBrainz calls by one second, and makes one ListenBrainz call per fetch.
Cover art (Cover Art Archive) is not fetched. Follow rows and provider payloads
never appear in items.

## Checks

`make ext ARGS="check plugins/music_releases"` checks the folder offline.
`uv run pytest backend/tests/test_plugin_music_releases.py` runs the fixture tests.
