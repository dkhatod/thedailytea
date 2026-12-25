---
governs: backend/app/core/music_follows.py backend/app/services/music_follows.py backend/app/api/v1/music_follows.py plugins/music_releases/ backend/app/curated/facts/adapters/music_releases.py
verified: 2026-12-25
---

# Music follows

One reader-owned "who I follow" list, keyed by MusicBrainz MBID, drives every
music consumer. Streaming services are import adapters only; none is built in
this slice.

## Canonical preference

`music_follows` is one JSONB preference row per user (cascade from `users`,
included in account export, deleted by account erase). Its schema is version 1:

``` json
{"schema": 1, "artists": [{"mbid": "<uuid>", "name": "Radiohead", "disambiguation": "UK rock band", "added_via": "manual", "added_at": "2026-12-25T04:00:00+00:00"}]}
```

- `mbid` is the canonical lowercase MusicBrainz artist MBID; a row is unique by MBID.
- `name` and `disambiguation` are a MusicBrainz (CC0) snapshot so the list stays readable offline.
- `added_via` is an open provenance slug (`^[a-z][a-z0-9_]{0,31}$`), not a closed provider enum; `added_at` is an aware ISO instant.
- No provider payload, provider ID, token or streaming metadata is stored. A future provider importer resolves to MBID transiently and discards raw payloads.

`GET /v1/me/music-follows` returns the document and a session-bound write token;
`PUT /v1/me/music-follows` replaces it and requires `X-Music-Follows-Token`. Both
answer private `no-store`. `PUT` accepts well-formed MBIDs and preserves existing
provenance; the import path below resolves and confirms identities. Every route is
user-scoped.

## Manual import and MusicBrainz confirmation

`POST /v1/me/music-follows/import/resolve` accepts pasted text or CSV
(`format: "text" | "csv"`) up to 25 lines:

- Text: `Name`, `Name | <MBID>`, or a bare `<MBID>`; blank lines and `#` lines are skipped.
- CSV: optional `name,mbid` header (first row with a name or mbid cell), or two columns name,mbid.
- A name returns MusicBrainz search candidates and `needs_confirmation`; the server never auto-picks a candidate, even when one row scores highest.
- An explicit MBID is looked up; a redirect resolves to the surviving MBID and reports `redirected_from`. Missing or malformed rows return typed reasons.
- MusicBrainz is contacted at most once per second through one shared pacer with the configured contact `MUSICBRAINZ_USER_AGENT`, and only canonical artist facts are returned (no provider fields).

`POST /v1/me/music-follows/import/commit` takes the user-confirmed `mbids`
(1-25) and requires `X-Music-Follows-Token`. It looks each one up, canonicalizes
redirects, merges idempotently by MBID and records `added_via: "manual"`. Re-importing
an existing MBID refreshes the name snapshot and keeps the first `added_at`.
Batches are bounded; a longer list is split into batches by the caller, and since
each line may be one request the request itself can take seconds. The pacer is
shared across requests in the API process; no cross-process lock exists.

## Plugin injection

A source plugin opts in with `consume_follows = true` in `plugin.toml` (SDK 1.7.0).
The host then passes the owner's canonical rows as a frozen
`tuple[FollowedArtist, ...]` on `ctx.follows` (`mbid`, `name`, `disambiguation`);
a plugin without the flag receives an empty tuple. The injected tuple is
read-only, filtered to the source owner, carries no provenance or provider data,
and never changes the source's identity or `config_hash`.

## Consumers

- **`plugins/music_releases`** (keyless): reads `ctx.follows`, one ListenBrainz `/1/explore/fresh-releases/` call intersected by `artist_mbids`, and MusicBrainz release-group browse paced at one request per second through one shared module pacer, with a persisted `ctx.state` cursor and bounded `max_artists` per run. It emits `album@1` items with stated title, artist, type, full date and MusicBrainz link; undated or wrong-type rows are dropped. `materials.json` declares `{"schema":1,"materials":{"album":["deck"]}}`. One facts adapter (`music_releases`) states the release as a listing: creator, deck from type/date and published time. The base `ItemFacts` contract requires tracks for `kind="album"` and `Draft` cannot state tracks, so the adapter does not claim an album or tracklist it does not have; no cover art, poster block or body is claimed.
- **`plugins/concerts`** (second consumer): declares `consume_follows = true` and adds `watch = "follows:artists"`. With the optional Ticketmaster key, each injected follow is resolved by exact attraction name (no ambiguous auto-pick), with the same locations, dedupe and window logic as an `artist:` watch; without a key it fails `auth_required`, and an empty follow list returns no items. Calendar watches stay keyless and unchanged.

Changing the follow importer (text, CSV or a future streaming adapter) never
changes either consumer: both read the same host-injected tuple and never branch
on `added_via` or a provider name.

## Deferred providers and provisional deletion policy

Spotify and Apple Music import adapters are deferred. Each would be import-only:
authenticate, read the user's follows or favorites, map to MBIDs through MusicBrainz
(URL relations or name candidates with confirmation), write the same canonical rows
and discard provider IDs, metadata and tokens. No provider payload enters papers.
`connections` currently permits only the existing Spotify connection and no new
adapter is wired.

**Provisional:** whether canonical follow rows imported from a streaming service
should be kept after that service is disconnected is undecided. Spotify terms
require deleting "Spotify Personal Data" within five days of disconnection; a
strict reading could cover imported artist names. Until the owner/legal reading is
recorded, a future adapter must delete its tokens and raw provider data
immediately and either keep only MusicBrainz MBID/name rows with explicit user
confirmation or mark provider-sourced rows for deletion on disconnect. No such
adapter or stored provider provenance exists today.

## Credit, terms and limits

MusicBrainz core data is CC0; supplementary data and search indexes are CC BY-NC-SA
3.0. ListenBrainz listen data is CC0. Both need a contact User-Agent and at most
one request per second. Cover art (Cover Art Archive) is not fetched. Account
export includes `preferences.music_follows`; account erase removes the row. The
plugin cannot claim an `album` fact without a tracklist; that contract gap is
recorded for the engine owner rather than filled with invented tracks.
