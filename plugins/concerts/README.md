# Concerts & live shows

Follow upcoming concerts near you and shows by the artists you follow, with
honest facts and a link out to the source. No API key is forced: a venue or
festival calendar works with no key, and an optional Ticketmaster Discovery
API key adds an artist watch.

## Identity

The `watch` field is the source identity; a different value is a different
source.

- `calendar:https://venue.example/calendar.ics` — reads an iCalendar feed.
  Keyless. Events keep UID, title, start time, location, venue, address and the
  event URL, and link to the venue's own page. Recurring rules (`RRULE`) are
  not expanded in this slice, and all-day or floating dates are skipped rather
  than given an invented time zone.
- `artist:<name>` — resolves one exact artist name through Ticketmaster
  Discovery, skipping ambiguous or unmatched names instead of guessing.
- `artist:tm:<id>` — follows a Ticketmaster attraction id directly.
- `follows:artists` — resolves the reader's canonical MusicBrainz follows
  injected by the host (`consume_follows = true`) through Ticketmaster's exact
  attraction name match; ambiguous or unmatched names are skipped, never
  guessed. Needs the optional Ticketmaster key. An empty follow list returns no
  items; a calendar watch does not require the key.

## Settings

- `api_key` (optional, write-only secret): Ticketmaster Discovery API key,
  needed only for `artist:` and `follows:artists` watches. Stored encrypted and never echoed.
  Without it an artist watch fails honestly with `auth_required`.
- `locations`: up to five places (city, state/region, two-letter country code,
  postal code, optional label) such as Home and Travel. Each place is one
  bounded request; events are tagged with the place that found them and
  deduplicated by provider event id. No coordinates are stored or sent.
- `artists_filter`: optional whole-phrase, case-insensitive title filter for
  calendar feeds (separate names with a new line or comma).
- `max_artists` (1–50, default 10): for a `follows:artists` watch, the most
  followed artists one fetch resolves.
- `days_ahead` (1–365, default 180) and `limit` (1–50, default 20).

## What an item contains

Every item is `event@1` with the facts the source states and a link out:
`payload.starts_at` (aware ISO 8601), `timezone` (IANA when stated),
`venue`, `location`, `address`, `price`, `open_at: "source"`,
`source_name`, plus `artist` provider id/name on Ticketmaster items and
`location_label` when a place setting matched. There are no images,
descriptions or notes. Canceled events and events without a stated aware start
are not emitted; rescheduled and postponed Ticketmaster shows keep that status
when they still state a start.

## Credit, terms and retention

- **Ticketmaster:** Event Content is owned by its organizers and/or
  Ticketmaster. Items keep minimal facts and link to the Ticketmaster event
  page, credit `Ticketmaster`, store no images or descriptions, and do not
  try to replace Ticketmaster's own experience. Ticketmaster's General Terms
  ask applications to remove Event Content within 24 hours of a request and
  cache or store it only for reasonable periods. This plugin fetches on demand
  and keeps minimal facts; the product's append-only `item_versions` table
  still needs an owner retention/removal decision before long-lived storage is
  promised. Ticketmaster's FAQ states 2 requests per second and 5,000 per day
  (its API page says 5 per second); this plugin spaces requests below the
  lower bound and sends one bounded page per place.
- **Calendar feeds:** credit the feed name (`X-WR-CALNAME`) or host as
  `source_name`, link to each event's own URL when stated, and respect the
  venue's or feed's terms and robots policy. Recurring rules are not expanded.

Spotify followed-artist import, list/file import UI, location context in
preview, and provider-name search/preview capabilities are follow-ups once the
connection_id and source capability/material contracts land. The canonical
follow list and injection contract are in [docs/music-follows.md](../../docs/music-follows.md). This plugin
stores provider-qualified artist identity (`{"provider":"ticketmaster","id":…,
"name":…}`) so a future canonical artist id provider can be added without
assuming Spotify.

## Checks

`make ext ARGS="check plugins/concerts"` checks the folder offline.
`uv run pytest backend/tests/test_plugin_concerts.py` runs the fixture tests.
