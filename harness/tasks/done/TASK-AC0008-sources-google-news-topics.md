---
id: TASK-AC0008
title: "sources: Google News topics and search terms"
owner: "Andy Chang"
branch: "feat/google-news-sources"
base: "818f2737d00837afcf6f29b00ec0e6314a4f25d7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-29"
updated: "2026-11-29"
---

## Goal

A reader can follow a Google News topic (World, U.S., Business, Technology,
Entertainment, Sports, Science, Health) or any search, in a chosen country
edition. Each story arrives as a headline that names its outlet and the
related coverage Google clusters with it.

## Non-goals

- Top stories and locations (not chosen by the owner).
- The publisher's own link: that needs Google's private decoding endpoint.
- How headlines print. A "News in brief" look is a layout decision for later.

## Definition

- **Assumptions and readings:**
  - "Implement Google News as a source" reads as a new configured plugin,
    reached through the setup card, like AniList and YouTube.
  - The edition is a setting and not identity.
  - Google's RSS carries no article text, so "a story" means a headline.
- **Questions asked:**
  - **Which kinds?** Topics and search terms.
  - **Edition?** A per-source setting, default US English.
- **Beyond the ask:**
  - Keep Google's related-coverage cluster: who else covered the story.
  - Give each item a body (the outlet line and the related list) so the
    composer measures what prints.
  - Order newest first; Google orders by relevance.
  - Strip the " - Outlet" suffix only when it matches the source.
  - Name a URL-named outlet by its site.
- **Raw material:**
  - Live Google News RSS, 2026-11-29: search, a Technology topic and top
    stories, recorded and trimmed as fixtures.
  - The topic 302 to `/rss/topics/<id>`.
  - The article link that cannot be resolved server-side.
  - `composition/measure.py` (`item_blocks`/`item_text`).
- **Method and tools:**
  - Plugin tests on the recordings, mutation-checked: dropping the
    self-in-cluster filter fails 1 test; dropping the suffix strip fails 2.
  - A slow end-to-end test: add through `/v1/sources/plugin`, check it,
    generate, then read the edition.
  - A live run through `build_client`.
- **Independent proof:**
  - **Live:** Technology returned clustered headlines ("From CNN. Also covered
    by WIRED, PCMag and The New York Times."). The UK edition returned
    BBC-led stories, and "climate change" returned single stories.
  - **End to end:** the edition printed "Migratory Plight of These Deer…" with
    "From Newser.".
- **Rewritten ask:** a Google News plugin for topics and searches, in a chosen
  edition. Each item is a headline that carries its outlet and its coverage,
  and keeps everything the feed says.

## Plan
1. Write the plugin (`plugins/google_news/`) and `IDENTITY_KEYS`.
2. Write the plugin tests with recorded fixtures, then the plugin-list,
   identity and end-to-end tests.
3. Frontend:
   - link parsing and detection;
   - the setup input, card copy, group and error text.
4. Write ADR-0078 and `docs/plugins.md`.

## Progress
- 2026-11-29: The owner chose topics plus search, and the edition as a setting.
- 2026-11-29: Topic feeds carry related-coverage clusters too. A first count
  had looked for the wrong escaping, and said they didn't.
- 2026-11-29: **Found:** the code is at migration 0021, but both local
  databases were at 18. On 2026-11-11, migration files were sorted by name, and
  `…1200_0018_recipes.py` sorts after 0019 and 0020, so 18 was wrongly read as
  the newest. The test database is migrated to 21. The owner's database is the
  owner's step.

## Recall
### 2026-11-29T22:31:20+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- **Plugin:** `plugins/google_news/` (`plugin.toml`, `config.schema.json`, `google_news/__init__.py`)
- **Backend:** `backend/app/core/sources/__init__.py` (`IDENTITY_KEYS["google_news"]`)
- **Tests:**
  - `backend/tests/test_plugin_google_news.py` and `backend/tests/fixtures/google_news/`
  - `backend/tests/test_source_plugin_add_db.py`, `test_sources_rules.py`, `test_main.py`, `test_plugins_host.py`
- **Frontend:**
  - `frontend/src/lib/paper/sources.ts`, `server/sourceActions.ts`, `settings/pluginSetup.ts`, `paper/SourceManager.svelte`
  - tests: `sources.test.ts`, `pluginSetup.test.ts`
- **Docs:** `docs/adr/0078-google-news-sources.md`, `docs/plugins.md`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Topics, topic links and searches read the right feed in the chosen edition, and parse into headlines with their outlet and coverage | `uv run pytest backend/tests/test_plugin_google_news.py -q` | 22 passed; two mutations each caught | Google's feed shape after 2026-11-29 |
| Adding a search through the API checks it and prints its headlines | `uv run pytest backend/tests/test_source_plugin_add_db.py -q -k google` | 1 passed | the sources page's form submit in a browser |
| The live feeds work | live `fetch` through `build_client`: `topic:TECHNOLOGY`, `search:climate change`, `topic:WORLD` in `GB:en` | 15, 3 and 3 headlines; clusters on topics | in-app add on the owner's machine (needs their migration and a worker restart) |
| The sources page routes Google News links and takes topic names or words | `npx vitest --run` and `npm run check` | 1414 passed after the assertion update; 0 errors | Playwright (browsers not installed) |
| No regression | `uv run pytest backend/tests -q --ignore=backend/tests/test_recipe_desk.py` | 2368 passed, 13 failed, 2 errors: the same set that fails on a clean `main` (checked 2026-11-11; `main` unchanged since) | `test_recipe_desk.py` (cp1252 on Windows) |

## Blockers
- none

## Terminal Status
- **Current state:** ready for review. Nothing is committed; the owner commits and pushes.
- **Next action:** The owner migrates their database to 0021 and restarts the
  API and worker, then tries a topic in the app and opens the PR. Dhruv reviews
  ADR-0078.
- **PR:** https://github.com/dkhatod/thedailytea/pull/new/feat/google-news-sources
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_plugin_google_news.py backend/tests/test_sources_rules.py -q
cd frontend ; npx vitest --run
```
