---
id: TASK-AC0005
title: "sources: AniList episodes, coming up and trending"
owner: "Andy Chang"
branch: "feat/anilist-sources"
base: "92c7363eae44e40fd9d3b19c697be5846b9997c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-05"
updated: "2026-11-09"
---

## Goal

A reader follows a public AniList user, and their paper prints three things:
- new episodes of the shows on that user's Watching list;
- a daily "Coming up on your list" box for the next days;
- the trending anime and manga.

Each part is a setting. A private or unknown profile fails visibly, and the
rest of the paper still builds.

## Non-goals

- No login: private profiles need an AniList OAuth token, which is a later story.
- No manga chapter alerts: AniList has no chapter release dates.
- No change to the composer, the rankers, the SDK, the schema or the API.
- YouTube is on hold. The team is undecided whether videos belong in a newspaper.

## Definition

- **Beyond the ask:**
  - Adult titles are never printed.
  - The plugin asks only for the parts that are on. With everything off, it
    sends no request.
  - Item ids stay the same across runs. A trending item carries no rank or
    score, so a moving rank never stores a new version.
  - Every episode has its own address, so the composer's "already printed"
    check never hides next week's episode.
  - A private profile gets its own message on the sources page and in the
    setup card. The general "Needs a login" message would send the reader
    looking for a field that does not exist.
- **Raw material:** live read-only GraphQL queries to
  `https://graphql.anilist.co` (2026-11-05):
  - a public list by username, which is case-insensitive;
  - `"Private User"` and `"Not Found."` errors with HTTP 404;
  - airing schedules by media id and time window;
  - `TRENDING_DESC` with `isAdult: false`;
  - the rate-limit header, which allows 30 a minute.

  Also the existing `all_events` pattern (config validation, generic setup
  card, `IDENTITY_KEYS`).
- **Method and tools:**
  - The plugin is tested through a MockTransport that answers by query shape.
  - A slow end-to-end test goes through the real API, the job queue, the
    worker and the composer: add, check, generate, read the paper.
  - A live run against the real API, then in the real app through the browser.
- **Independent proof:**
  - **Live accounts:** two public users return their episodes and
    schedules; `josh` fails as `auth_required` (private); a made-up name
    fails as `not_found`.
  - **In the browser:** pasting `https://anilist.co/user/VowWow/` opens the
    setup card filled in, and the source checks OK.
  - **Generated paper No. 4:** it leads with a new episode and prints the day's box.
- **Rewritten ask (owner's answers, 2026-11-05):**
  - YouTube is on hold, and AniList is built in its place.
  - The paper brings in new episodes of my shows, what's coming up this week,
    and what's trending this season.
  - Public profiles only; anime and manga both.
  - After the live run, "coming up" is one weekly schedule box, not one item
    per episode. It is built as one box per day, so a daily paper prints it
    every day.

## Plan
1. Add the plugin `plugins/anilist/`: manifest, schema and `fetch`; then `IDENTITY_KEYS`.
2. Write the plugin tests and the end-to-end add-and-generate test. Update
   the tests that list every plugin.
3. Frontend: link detection, the setup input, card copy, the group, and the
   private-profile messages.
4. Write ADR-0045 and the `docs/plugins.md` section. Run a live check in the app.

## Progress
- 2026-11-05: The owner put YouTube on hold and chose AniList (three parts,
  public only, anime and manga).
- 2026-11-05: A design change from new facts. Dhruv's open task TASK-DK0096 makes
  `feed.types: ["article"]` filter, so new episodes are `article`, not `release`.
- 2026-11-05: The end-to-end test failed. Every episode shared the show's
  address, so the composer hid all but one. Each episode now gets its own
  address (`?episode=N`).
- 2026-11-05: In the live paper, the "coming up" `event` items took the whole
  front page. The lead was an episode a week away, because `newest_first`
  ranks on the event time. The owner chose one schedule box, and it was rebuilt
  as a daily box dated the start of the reader's day.
- 2026-11-05: Found live, not in this task's code: the front page marks all
  20 items it selected as used, but places only 5. The other 15 print in no
  section of that edition. This is flagged as its own task (composer, Dhruv's area).

## Recall
### 2026-11-05T19:22:00+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `plugins/anilist/plugin.toml`, `plugins/anilist/config.schema.json`, `plugins/anilist/anilist/__init__.py`
- `backend/app/core/sources/__init__.py` (`IDENTITY_KEYS["anilist"]`)
- `backend/tests/test_plugin_anilist.py` (new)
- Updated tests:
  - `backend/tests/test_source_plugin_add_db.py` (the end to end)
  - `backend/tests/test_sources_rules.py`
  - `backend/tests/test_main.py` and `backend/tests/test_plugins_host.py` (the plugin lists)
- Frontend:
  - `frontend/src/lib/paper/sources.ts` (`parseAnilistUser`, `anilistUserFromInput`, `PLUGIN_ERRORS`, the group)
  - `frontend/src/lib/server/sourceActions.ts`
  - `frontend/src/lib/settings/pluginSetup.ts`
  - `frontend/src/lib/paper/SourceManager.svelte`
  - tests: `frontend/src/lib/paper/sources.test.ts`, `frontend/src/lib/settings/pluginSetup.test.ts`
- `docs/adr/0045-anilist-plugin.md` (new), `docs/plugins.md`
- PR: (opened by the owner)

## Claims
- kind: command_ran
  command: uv run ruff check . ; uv run lint-imports ; uv run pyrefly check .
  result: pass (ruff clean; 5/5 contracts; pyrefly only the 2 fontTools errors from main)
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: "1152 passed, 6 skipped, 3 failed. The failures already fail on main, in files this task does not touch: test_page_contract (Windows cp1252) and 2 test_plugin_all_events tests."
- kind: command_ran
  command: cd frontend ; npm run check ; npx vitest --run
  result: pass (0 errors; 981/981)
- kind: file_exists
  path: plugins/anilist/anilist/__init__.py
- kind: criterion_met
  criterion: A public AniList user's new episodes, daily coming-up box and trending titles print in the paper
  evidence: test_an_anilist_user_is_added_and_prints_in_the_paper; live paper No. 4 (lead "The Ramparts of Ice Season 2 - Episode 6", rail and Latest "Coming up on your list")
- kind: criterion_met
  criterion: A private or unknown profile fails visibly
  evidence: live josh -> auth_required "anilist profile is private"; made-up name -> not_found; test_a_list_problem_fails_the_run; errorNote and setup-card messages tested

## Blockers
- none

## Terminal Status
- **Current state:** ready for review. All changes are uncommitted; the owner commits and pushes.
- **Next action:** The owner opens the PR. Dhruv reviews ADR-0045 and the
  composer finding (front page swallows the items it selects but cannot place).
- **PR:** https://github.com/dkhatod/thedailytea/pull/new/feat/anilist-sources
- **Merge commit:**

## Verification

``` bash
uv run ruff check . ; uv run pyrefly check . ; uv run lint-imports
uv run pytest backend/tests -q
cd frontend ; npm run check ; npx vitest --run
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
