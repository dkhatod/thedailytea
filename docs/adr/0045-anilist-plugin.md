# ADR-0045: AniList sources: new episodes, coming up, and trending

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-11-05
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0005, ADR-0037 (the item time axis), ADR-0013
  (identity vs settings), docs/plugins.md §2 §4

## Context

The team held YouTube back, because videos may not belong in a newspaper. AniList was
chosen in its place. AniList is where many readers track the anime they watch
and the manga they read. The owner chose three parts (2026-11-05): new
episodes of the reader's shows, episodes coming up this week, and what is
trending. Public profiles only; anime and manga both.

AniList has a public GraphQL API at `https://graphql.anilist.co`. It needs
no key, and it allows 30 requests a minute at the moment. What was checked
live (read-only queries, 2026-11-05):

- `MediaListCollection(userName, type: ANIME, status_in: [...])` returns a
  public user's list by name. The name is case-insensitive (`PCL06` finds
  `pcl06`).
- A private profile answers HTTP 404 with the GraphQL error `"Private User"`;
  an unknown one, `"Not Found."`.
- `airingSchedules(mediaId_in, airingAt_greater, airingAt_lesser)` gives each
  episode's number and air time.
- `media(sort: TRENDING_DESC, type, isAdult: false)` gives trending titles
  with a cover and an HTML description.
- Manga has no chapter release dates, so a manga has no "new" moment.

## Decision

1. **One `anilist` plugin, one source per AniList user.** The identity is
   the lowercase `username` (`IDENTITY_KEYS`). Which parts print are settings:
   `new_episodes` (on), `upcoming_days` (7; 0 is off), `trending_anime` (on),
   `trending_manga` (off), `trending_limit` (10), `timezone` (UTC), as
   `all_events` does it.
2. **Item types:**
   - An **aired episode** is `article@1`, published when it aired. The title is
     "<show>: Episode N". The summary is "Episode N of M aired Thu 05 Nov ·
     14:00." plus how far the reader has watched. The image is the cover.
   - The **episodes coming up** are one `article@1` listings box per day,
     "Coming up on your list". The summary gives the count and the next
     episode, and the body lists each episode with its air time on the
     reader's clock. It is published at the start of the reader's day. Each
     day has its own id (`schedule:<date>`) and address, so a daily paper
     prints today's box.
   - A **trending title** is `article@1`. The body is the description, and
     the trailing "(Source: …)" credit is dropped. The item has no rank, score
     or count: those move every day and would store a new version on every
     fetch.
3. **Only `article@1`.**
   - **Not one `event@1` per coming episode.** The first build did that, and
     a live paper led with an episode airing a week later. Its rail was the
     rest of the week's schedule, ahead of real news. The default front page
     ranks `newest_first` on the item's clock, and an event's clock is when it
     happens, so anything in the future outranks today. The owner chose one
     daily box: it takes one slot, and it is dated the start of the day, so it
     never outranks a story published later that day. Local events
     (`all_events`) have the same ranking problem; that is the composer's to
     fix.
   - **Not `release@1`.** Dhruv's open task TASK-DK0096 makes the default
     preset's `feed.types: ["article"]` filter, so a `release` would drop out
     of the default paper. The Release card has no picture anyway.
4. **One address per episode.** The composer hides an item whose canonical URL
   already printed. The canonical URL drops the fragment but keeps the query.
   AniList has no page per episode. So an aired episode links to
   `<show page>?episode=N`, and the day's box to
   `<user>/animelist?coming=<date>`; AniList ignores the query. A shared show
   page would hide next week's episode behind this week's (found by the
   end-to-end test).
5. **Manga only through trending.** There is no chapter date to report.
6. **Adult titles are never printed**, including from the reader's own list.
7. **Failures.**
   - A problem with the user's list fails the run, so the source shows it.
     `"Private User"` is `auth_required`, `"Not Found."` is `not_found`, 429
     is `rate_limited`, and other statuses go through `http_failure`.
   - A trending query that fails keeps the episodes. The run fails only when
     trending was the only part asked for.
   - The sources page says "This AniList profile is private" instead of
     "Needs a login". The setup card also names a private or unknown profile.
8. **Budget.** Only the parts that are on are queried. That is at most one
   list query, four airing pages and two trending queries, which is well
   under the rate limit.

## Amendment 01 (22 November 2026): progress and the next airing are numbers *(owner, ADR-0088 §6b)*

AniList was the one source that stated what the reader watches, and it stated it
only as a sentence: "You've watched 6." The engine could not rank on that, so the
owner's strongest signal — **the next episode of a show the reader is caught up
on** — could not exist (`reader-walk/diagnosis.md`, R3).

Decision 2 stands, and each item now carries the same facts as keys beside the
prose, which is unchanged because existing readers depend on it:

- An **aired episode** adds `payload.media_id`, `payload.episode`,
  `payload.of` (absent when AniList states no total), `payload.watched` (the
  reader's own count, `0` when they have not started) and `payload.aired_at`
  (the ISO instant the prose rounds to a weekday and a clock time).
- The **coming-up box** adds `payload.next`: one `{media_id, episode, airs_at}`
  per episode in the box, in airing order. The prose and the body stay as they
  are.

There is **one address per episode and one box per day** unchanged, so the
content hash of an episode item changes once on the next fetch and appends one
version per episode. The facts contract gains `ItemFacts.watched`
(`0 <= watched <= of` where the total is stated); the adapter reads the keys
first and the address and the prose only for versions stored before this
amendment. `You're caught up.` states no count: it says the reader is at the
episode, not how many they watched before it, and the engine states no number it
cannot read.

## Consequences

### Positive
- An anime reader's paper says what aired and what is coming, with no account
  or key to set up.
- No SDK, schema, migration or API change. The setup card, settings card
  and add check are the existing generic ones (ADR-0037 follow-up).

### Negative
- **Public profiles only.** A private profile cannot be followed until a login
  (an AniList OAuth token as a write-only secret, ADR-0014) is its own story.
- Manga readers get trending only, not their own manga.
- A trending title prints once. After that, the "already printed" rule hides
  it while it stays trending. That is the right default for a paper, but a
  reader cannot ask to see the same chart every day.
- AniList's GraphQL schema is public but not versioned. A drifted answer
  fails as `parse_error` and does not print a wrong item.

- **Found live, not fixed here (composer):** `services/compose.py` marks every
  item the front page *selected* as used, including the ones no block had
  room for. The default front page selects 20 (its cap) and places 5 (a lead
  and four rail teasers). The other 15 are cut as `cut_cap` there, then
  skipped by "Latest" as already seen, so they print in no section. They come
  back in a later edition, 5 at a time. Any source with many fresh items
  shows it. AniList's first fetch (ten trending titles at once) made it
  plain: papers 2 and 3 printed only trending titles, and paper 4 printed the
  episodes and the box. Flagged as its own task.

### Neutral
- A trending title has no publish time, so it is dated when first seen and
  ranks above episodes that aired days ago. It prints once.

## Alternatives considered

- **Two plugins (user episodes, trending).** Trending would need an identity
  field of its own, and a setup card with nothing to type. One source per
  user, with trending as a setting, is one card.
- **`release@1` for aired episodes, `event@1` for coming ones.** See
  decision 3.
- **Coming up off by default.** Hides the problem instead of fixing it; the
  owner wants the week ahead in the paper.
- **The reader's activity feed** ("pcl06 watched episodes 2–8"). Not chosen
  by the owner. It reads as social updates, not news.

## References

- `plugins/anilist/` (`plugin.toml`, `config.schema.json`, `anilist/__init__.py`)
- `backend/tests/test_plugin_anilist.py`; `test_source_plugin_add_db.py`
  (end to end: add, check, generate, read the paper)
- `frontend/src/lib/paper/sources.ts` (`parseAnilistUser`,
  `anilistUserFromInput`, `PLUGIN_ERRORS`), `settings/pluginSetup.ts`
