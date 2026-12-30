---
governs: backend/app/api/v1/papers.py backend/app/api/v1/sources.py backend/app/api/v1/plugins.py frontend/src/routes/papers/[slug]/settings/ frontend/src/routes/extensions/ backend/app/services/extension_catalog.py
verified: 2026-12-30
---

# Product

The Daily Tea is a self-hosted, ad-free personal newspaper: a reader follows sources, files them per paper, and the worker composes dated editions that a reader opens from beginning to end. One reader can keep several papers; each has its own subscriptions, filing, editorial choices, schedule and Atlas. An edition is an immutable, dated snapshot.

## What is built

- **Account and papers:** own auth (Argon2id, Postgres sessions), per-user sources and papers (API wire `/v1/papers/{id}` with `paper_id`; `/profile` is the account settings page), roles `user` and `admin`. Admin-only Spotify instance credentials are the only admin content route. Every main surface sets a document title, including Settings, Extensions and the error page; the Sign in/Register tab swap updates the title in place.
- **Sources:** operator-installed plugins share one SDK ([plugins](plugins.md)); first-party plugins cover RSS, Substack, YouTube, Google News, AniList, Taizen art, Spotify, All Events and declarative web recipes. Source health and fetch runs are recorded per source. Paper Settings' Add source dialog keeps its preview, typed link and focus on a failed follow, states the server's reason and offers Change link or retry.
- **Composition:** the curated engine is the only composer. It produces one `PagePlan` per frame from a stored plan; the reader draws a projected, split, precompressed `ReaderPagePlan` wire ([composition-engine](composition-engine.md)).
- **Reading:** Newspaper, Magazine and Single-page modes; article overlay; highlights and comments; browser-local vs server preferences are in [the reader](reader.md).
- **Notebook:** signed-in `/notes` surface with notes, kept highlights/sources, set-aside comments, kept-reading search and notebook appearance prefs ([notebook](notebook.md)).
- **Home:** shows the reader's papers and opens editions; one entrance scene after login or completed setup, never replayed on ordinary navigation, with Skip/Escape and a reduced-motion bypass. Manage follows in the chosen paper; `/sources` forwards to it.
- **Paper Settings:** `/papers/[slug]/settings` is one paper's settings page: its sources from the source library, the paper's sections and their source routing with a preview of where stories would print, delivery schedule and appearance, with the paper's memory view. A direct load opens the Settings pane; `?tab=following` opens the Following list. Stopping a follow removes only that paper's link, a refused or stale removal reconciles honestly without a phantom row, and Undo restores the link through the API or reports the failure; the Sources-page remove confirmation opens above the rows it covers, closes on Escape, an outside click, Cancel or its Remove toggle, and returns focus to its trigger on Escape or Cancel. Section rows reorder by drag and drop (pointer and touch, with lifted ghost, drop placeholder, auto-scroll, Escape cancel, live announcements and Undo) while section settings keep Move up/Move down and the grip keeps an Enter/arrow/Escape keyboard path; all persist saved sibling positions through the existing PUT with Undo.
- **Extensions:** `/extensions` is the single Extensions catalog page, linked from the primary navigation: source and look/layout capability packages with permissions, trust tier, status and which papers use them; `GET /v1/extensions` is its read model ([extensions](extensions.md)).
- **Atlas and archive:** one Atlas per paper from printed appearances; `/archive` lists editions. Weather is an optional account preference; see `frontend/src/lib/weather/README.md`.

## Product model

| Scope | Owns | A change must not |
|---|---|---|
| Reader account | Creator profiles, personal connections, saved works, notebook entries, appearance | Follow a channel in any paper or expose private labels to another reader |
| Paper | Subscriptions and coverage, filing, priorities, editorial choices, delivery schedule and Atlas | Change another paper, even when both follow the same source |
| Published edition | Dated publication, material, treatment and record of editorial decisions | Change when the reader edits preferences or corrects attribution |

Current boundaries:

| Search term | Current boundary |
|---|---|
| `creator_id` | `backend/app/curated/facts/titles.py` combines a source ID with a name slug; there is no account-wide creator registry, so a critic is not recognized across a podcast and a journal. |
| `sources`, `paper_sources` | `backend/app/repositories/sources.py`: a user-scoped source and a paper link are distinct. One link per paper and source holds one set of editorial choices; tags are shared within the account. |
| `always_feature`, `pool.source_cap` | `backend/app/curated/editor/treatment.py` favours candidacy within a desk; `backend/app/services/curated_compose.py` can exclude candidates before selection. Neither implements "Essential". |
| `ScheduleIn` | `backend/app/api/v1/schedules.py` accepts weekdays and local time per paper; the account timezone applies to all papers. Read the next preparation from the response. |
| Atlas | `papers/[slug]/atlas` draws one paper from printed appearances, latest 60 editions (`frontend/src/lib/server/atlasEvidence.ts`). A place is dated by its first print, not a follow; shared names are a labelled text rule. An empty scene says plainly that no places are charted yet (or that nothing has printed by the chosen day) instead of showing the steam ornament, and on narrow screens the title, controls and limits stack without overlap or clipping. |
| `/archive` | `frontend/src/routes/archive/+page.server.ts` lists editions; it is not the personal library. Pinned marks and sources live in [data model](data-model.md). |

Database design rationale lives in [the PostgreSQL architecture](postgres-architecture.md); the live schema is [data model](data-model.md) and [schema](schema.md). New storage, retention, tracking or public sharing needs its own review ([extension seams](extension-seams.md)).
