---
id: TASK-AC0006
title: "sources: YouTube channels, videos and playlists"
owner: "Andy Chang"
branch: "feat/youtube-sources"
base: "25eec55e3a0c194a079d25c2412917aa892ceffb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

A reader can follow a YouTube channel or playlist. They can paste any YouTube
link; a video link follows the channel that posted it. Each video is stored as
a `video@1` item that keeps everything YouTube says about it:
- **with no setup**, what the public feed says;
- **with an optional API key**, the Data API's full detail.

What the paper prints is not part of this task.

## Non-goals

- No change to what the paper prints or to the layout. The team decides that
  later (2026-11-09).
- No transcripts. The official captions API serves only the video's owner.
- No shared key per instance: the key is per source (ADR-0014). An
  instance-wide key is a later story.

## Definition

- **Beyond the ask:**
  - **The key's whereabouts:** the key travels only in the `X-Goog-Api-Key`
    header to googleapis, never in a URL, an item or a failure.
  - **Typed failures:**
    - A refused key is `auth_required`.
    - A spent quota or a Google outage falls back to the feed.
    - YouTube's feed outages read as `unreachable` (retry), never "channel not found".
  - **Stable items:** feed and API items have the same ids and content fields,
    so adding a key never forks items.
  - **Counts:** they are snapshots that never write versions.
  - **Shorts** are flagged, not filtered.
  - **Every link form** a reader might paste is accepted, including
    `youtu.be`, `/shorts/`, `m.` and `music.`.
- **Raw material:**
  - **Live probes, 2026-11-05 and 2026-11-09:**
    - the Atom feed's `yt:` and `media:` fields;
    - the RSS `<link>` and `"externalId"` on channel pages;
    - `"videoDetails"…"channelId"` on watch pages;
    - `HEAD /shorts/<id>`: 200 for a Short, 303 otherwise, on 15 videos;
    - the feed endpoint answering 404 to every URL in on-and-off windows,
      including `?user=` feeds while channel feeds answered.
  - **Google's documented Data API v3 resources and error reasons.**
  - **`composition/versions.py` `STABLE_FIELDS`.**
- **Method and tools:**
  - Plugin tests run on trimmed recordings of the real feed and pages, with a
    path-keyed fake API, and were mutation-checked: following the Shorts
    redirect fails 7 tests; a key in the URL fails 1.
  - One slow end-to-end test goes through the real API, worker and secrets:
    add a channel, set the key, then the next fetch reads the API.
  - A live run against YouTube through the guarded fetch client, plus a run
    in the app through the browser.
- **Independent proof:**
  - **Live:** `@handle`, `/channel/`, a video link, a playlist, `/c/` and
    `/user/` all reach MKBHD's channel, and both Shorts are flagged correctly.
  - **A made-up handle** fails as `not_found`.
  - **In the app:** pasting `youtu.be/…` opens the YouTube setup card filled
    in; the feed outage produced the outage message.
- **Rewritten ask (owner and team, 2026-11-09):**
  - Pull as much as possible from a YouTube source; the paper is decided later.
  - The feed, plus an optional API key.
  - No transcripts now.
  - Accept channels, video links (follow the channel) and playlists.

## Plan
1. Write the plugin (`plugins/youtube/`) and `IDENTITY_KEYS`.
2. Write the plugin tests with recorded fixtures, then the end-to-end add →
   key → API test, then the plugin-list and identity tests.
3. Frontend:
   - link parsing and detection;
   - the setup input and messages, the card copy, the group;
   - drop YouTube from "coming soon".
4. Write ADR-0046 and the `docs/plugins.md` entry, then run the live checks.

## Progress
- 2026-11-09: On the owner's go-ahead, branched (fast-forward) from `main` with AniList merged.
- 2026-11-09: Every feed URL answered 404; pages answered. YouTube's feed has
  known outages. Decision: a feed 404 is `unreachable`. The feed came back
  later, and later went down again.
- 2026-11-09: `videos.xml?user=` 404s while channel feeds answer, so `/user/`
  links go through their page like `/c/`.
- 2026-11-09: Found in the app, and fixed:
  - The setup card showed the `api_key` secret, but creation drops secrets
    (`configFromForm`), so a typed key was silently lost.
  - The setup card now hides secrets; the key is set in Settings.
  - A render test with the real YouTube schema covers it (mutation-checked).
- 2026-11-09: The owner hit this in the app. During a feed outage the add was
  refused, and the message said to add a key, which only a kept source can
  take. The owner chose: keep a plugin source when the site just did not answer.
  - `verify_new_source(keep_when_down=True)` is used for `POST /v1/sources/plugin`
    only. `unreachable`, `timeout` and `rate_limited` keep the source,
    unchecked and failing.
  - Wrong links and refused keys are still refused. Feeds and Substacks stay strict.
  - This also covers `all_events`: its "unreachable city is removed" test now
    expects "kept to retry", and a new test shows a city page with nothing to
    read is still refused.
  - Verified in the app during a real outage: `@mkbhd` was added, shown as
    Retrying with the feed-down note, and its Settings offer the API key.

## Recall
### 2026-11-09T06:45:22+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- **Plugin:** `plugins/youtube/plugin.toml`, `plugins/youtube/config.schema.json`, `plugins/youtube/youtube/__init__.py`
- **Backend:**
  - `backend/app/core/sources/__init__.py` (`IDENTITY_KEYS["youtube"]`, comment)
  - `backend/tests/test_plugin_youtube.py`
  - `backend/tests/fixtures/youtube/` (trimmed live recordings)
  - `backend/tests/test_source_plugin_add_db.py`, `test_sources_rules.py`, `test_main.py`, `test_plugins_host.py`
- **Frontend:**
  - `frontend/src/lib/paper/sources.ts`, `server/sourceActions.ts`, `settings/pluginSetup.ts`, `paper/SourceManager.svelte`, `settings/SourceSetupCard.svelte`
  - tests: `sources.test.ts`, `pluginSetup.test.ts`, `setup-card.render.test.ts`
  - `frontend/src/routes/sources/add-menu.e2e.ts`
- **Docs:** `docs/adr/0046-youtube-plugin.md`, `docs/plugins.md`

## Claims
- kind: command_ran
  command: uv run ruff check . ; uv run lint-imports ; uv run pyrefly check .
  result: pass (ruff clean; 5/5 contracts; pyrefly only the 2 fontTools errors from main)
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: "1228 passed, 6 skipped, 3 failed. The failures already fail on main: test_page_contract (Windows cp1252) and 2 test_plugin_all_events tests."
- kind: command_ran
  command: cd frontend ; npm run check ; npx vitest --run
  result: pass (0 errors; all tests pass)
- kind: command_ran
  command: npx playwright test src/routes/sources/add-menu.e2e.ts
  result: not run; Playwright browsers are not installed on this machine (npx playwright install)
- kind: criterion_met
  criterion: Every link form reaches the channel or playlist and stores video@1 items with everything the feed says
  evidence: live run through build_client (5 link forms + /c/ lookup), test_every_channel_link_reaches_the_channel_feed, test_a_feed_video_keeps_everything_the_feed_says
- kind: criterion_met
  criterion: An optional API key fills in the Data API's fields and never leaks
  evidence: test_the_api_fills_in_everything, test_the_key_goes_only_in_a_header, test_a_youtube_channel_is_added_and_a_key_fills_it_in (end to end); not verified against a live key

## Blockers
- none

## Terminal Status
- **Current state:** ready for review. Nothing is committed; the owner commits and pushes.
- **Next action:** The owner reviews and opens the PR. Optionally, create a
  YouTube Data API key and verify the API path live. Dhruv reviews ADR-0046.
- **PR:** https://github.com/dkhatod/thedailytea/pull/new/feat/youtube-sources
- **Merge commit:**

## Verification

``` bash
uv run ruff check . ; uv run pyrefly check . ; uv run lint-imports
uv run pytest backend/tests -q
cd frontend ; npm run check ; npx vitest --run
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
