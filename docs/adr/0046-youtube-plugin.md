# ADR-0046: YouTube sources keep everything YouTube says about a video

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-11-09
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0006, ADR-0014 (write-only secrets), ADR-0044 (a
  reader's login as a secret), ADR-0045 (AniList), docs/plugins.md §2 §4

## Context

The story: *"As a user, I'd like to be able to access YouTube sources."*

YouTube was held back earlier, because a newspaper may have no place for
video. The team then agreed on a split (2026-11-09). The backend pulls **as
much as it can** from a YouTube source. What the paper prints is decided
later, in the layout. So this plugin is about the data, not the page.

YouTube offers two sources of data. Both were checked live:

- **The public feed**, `/feeds/videos.xml?channel_id=` or `?playlist_id=`,
  with no key. It holds the newest 15 entries: the video and channel ids, the
  title, the description, one 480×360 thumbnail, the publish and update times,
  the view count, and a star rating whose count is the like count.
  - The feed has no `<content>` element. So the shared parser
    (`feedparse.parse_feed`) drops every entry, and an `rss` source of a
    YouTube feed prints nothing. That is why YouTube needs a plugin of its own.
  - **The feed endpoint has known outages.** On 2026-11-09 every feed URL
    answered 404 for a while, including channels that answered on 2026-11-05.
    Then the endpoint came back. Reports of this go back to 2024.
  - `?user=` feeds answered 404 while channel feeds answered.
- **The YouTube Data API v3** needs a key, which is free from Google Cloud. A
  key gives each video's length, comment count, tags, category, topics,
  languages, live status and times, caption availability, licence,
  definition and made-for-kids flag, plus every thumbnail size and the
  channel's own stats, for up to 50 videos. The cost is about 4 quota units
  per fetch, out of 10,000 a day.
- **Pages:** a channel page (`/@handle`, `/c/`, `/user/`, about 2.8 MB) names
  its feed in an RSS `<link>` and as `"externalId"`. A watch page (about
  1.4 MB) names the uploader in `"videoDetails":{"videoId":…,"channelId":…}`.
- **Shorts:** no field in the API or the feed marks a Short.
  `HEAD /shorts/<id>` answers 200 for a Short and 303 to the watch page for
  any other video. This was checked on 15 videos, 2 of them Shorts.

## Decision

1. **One `youtube` plugin; one source per channel or playlist.**
   - The identity is a canonical `url`: `/channel/UC…`, `/@handle` (stored
     lowercase), `/c/…`, `/user/…`, `/playlist?list=…` or `/watch?v=…`.
   - A video link follows the channel that posted it.
   - The setup card turns any YouTube link into that form, including
     `youtu.be`, `/shorts/`, `/live/`, `/embed/`, the `m.` and `music.` hosts,
     and `videos.xml`.
2. **The feed by default, and the API when the source has a key.**
   - `api_key` is an optional write-only secret (ADR-0014), like the Substack
     login (ADR-0044).
   - It travels only in the `X-Goog-Api-Key` header, only to
     `www.googleapis.com`. It never appears in a URL, an item or a failure.
3. **Failures, chosen so the paper keeps working:**
   - A feed 404 is `unreachable`, which is retried, never `not_found`. The
     endpoint's outages must not tell a reader their link is wrong.
   - A key Google refuses (`keyInvalid`, `accessNotConfigured`, or a 400
     naming the API key) fails the run as `auth_required`, so the source
     shows that the key needs replacing.
   - A spent quota, a 429 or a 5xx from the API **falls back to the feed** for
     that fetch.
   - A 403 or 404 from the API (a private or missing playlist or channel) is
     `not_found`.
   - A consent page instead of a channel page is a `parse_error`, and the
     detail says to add a key.
4. **`video@1`, keeping everything.**
   - The content fields (`title`, `body` from the description's paragraphs,
     `summary`, `url`, `published_at`) are the same from the feed and from
     the API. So adding a key later does not fork the items.
   - Everything else sits under `payload.video`, with `null` for what the
     source cannot know: ids, channel, playlist, duration, `is_short`, live
     status and times, captions, licence, definition, privacy, tags,
     category, topics, languages, recording details, thumbnails, and
     `stats {views, likes, comments, as_of}`.
   - `video.channel` holds the channel's stats (key only). `video.source`
     says `feed` or `api`, so a reader of the data knows which fields could
     be filled.
5. **Counts are snapshots.** Only the content fields are hashed for versions
   (`composition/versions.py`). So views and likes never write a version on
   their own. They hold what was read when the content last changed, and
   `as_of` says when.
6. **Shorts are flagged, not filtered.** Each video is checked with
   `HEAD /shorts/<id>`, with redirects not followed, at most 4 at once.
   `null` means the check did not answer. Whether the paper shows Shorts is a
   layout decision for later.
7. **Lookups cannot be remembered between runs.** The SDK has no writable
   `ctx.state`. So without a key, a handle, `/c/`, `/user/` or video source
   reads its YouTube page on every fetch. With a key, it costs one API call.
8. **Transcripts are out of this story.** The official captions API serves
   only the video's owner. The `captions` flag records which videos have them.

## Consequences

### Positive
- A YouTube channel or playlist can be followed with no setup. One optional
  key turns it into the richest source in the app.
- **Nothing on the page changes.** Videos render through the existing
  `Video` card, and the layout can later choose any field under
  `payload.video`.

### Negative
- **The feed path inherits YouTube's feed outages.** A source without a key
  shows "retrying" until the endpoint comes back.
- **The add check keeps a plugin source the site did not answer for.**
  - First built strictly: a first fetch that failed removed the source.
  - In the app (2026-11-09), adding a channel during an outage was refused,
    and the message said to add an API key. But a key can only be set on a
    source that exists.
  - Now, for `POST /v1/sources/plugin` only, `unreachable`, `timeout` and
    `rate_limited` on the first fetch keep the source, unchecked and failing,
    to be tried again (`TRANSIENT_FAILURES`, `verify_new_source(keep_when_down=True)`).
    Its Settings take the key at once.
  - Wrong links (`not_found`, `parse_error`) and refused keys are still
    refused.
  - This applies to every configured plugin, so Local events (`all_events`)
    keeps a city whose site is down, too. Feeds and Substacks stay strict.
- **Without a key, a handle source downloads a ~2.8 MB page every fetch.**
  The page may also be a consent page in some regions; the error then says
  to add a key.
- **One Shorts request per video per fetch:** up to 50 small `HEAD`
  requests to youtube.com.
- **Unverified without a key:** the API path is tested against Google's
  documented response shapes, not against a live key.
- **Default paper:** TASK-DK0096 will make the default front page `article`
  only. After that, videos print only in sections that ask for `video`, as the
  team intends.

### Neutral
- YouTube stays on the unsupported list, so the `rss` and Substack add
  endpoints still refuse it. The sources page sends YouTube links to this
  plugin before that check.

## Alternatives considered

- **Feed only:** simpler, but it gives none of the length, tags, comments,
  category or captions the team asked for.
- **API key required:** the most data, but no source could be added without
  Google Cloud setup.
- **Scraping the page's `ytInitialData` for more fields:** large, not
  contractual, and fragile. The API is the supported route.
- **Unofficial caption tracks:** they may break or be blocked. Left for a
  later story.

## References

- `plugins/youtube/` (`plugin.toml`, `config.schema.json`, `youtube/__init__.py`)
- `backend/tests/test_plugin_youtube.py`; `backend/tests/fixtures/youtube/`
  (trimmed recordings, 2026-11-05)
- `backend/tests/test_source_plugin_add_db.py`: end to end, add, then key,
  then API
- `frontend/src/lib/paper/sources.ts` (`parseYoutubeLink`, `youtubeFromInput`)
