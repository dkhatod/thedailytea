# Architecture: The Daily Tea

> **Partly expired (13 November 2026).** These sections describe the previous composition
> direction and are kept only until the code changes: §6 Doc map, the `composition.md` and
> `layout-and-rendering.md` rows. See `docs/curated-edition-design.md` §13.

| | |
|---|---|
| **Status** | Living design document. Records the shape of the system, not the code. |
| **Audience** | Developers and AI agents working on the project. |
| **Role** | Hub. Each subsystem has its own spoke; see the Doc map. |

**What this document is not.** This is a living design document, not an API
reference, a deployment manual, or a specification of the current code. It
records the shape of the system — its boundaries, invariants, and extension
seams — and the reasoning behind them. For the API contract, read the exported
`openapi.json`. For deployment steps, read `docs/testing-and-deployment.md`.
For the agent harness command contract, read `harness/README.md`. When this
document and the code disagree, the code is the truth and this document has a
bug; report it.

---

## 1. Purpose and principles

Daily Paper aggregates the sources a person cares about — from Substacks to
which packages are arriving today — into a finite, distraction-free,
newspaper-style **edition** composed on a schedule the user sets. It is meant to
replace the compulsion to check a phone for fear of missing something. It is
configurable enough that any user can use it and the developers use it
themselves.

Principles, in priority order when they conflict:

1. **Finite.** An edition has an end and says so. No infinite scroll, no
   live-updating widgets. It is a newspaper, not a dashboard.
2. **Transparent.** Every item can answer "why am I here?" and every omission
   "why was I left out?" The answer is stored data, not a guess made at display
   time.
3. **Composed, not streamed.** An edition is laid out as fixed pages before it
   is read. Page assignment, continuation, and pointer targets are decided by
   the composer and frozen into the edition. The reader never re-paginates, so
   an edition composed last month renders exactly as it did.
4. **User-configured.** Sources, schedule and layout are user-owned. Layout and
   source definitions are shareable JSON. Every decision the composer makes —
   length, density, freshness, arrangement — is a setting with a default
   that needs no setup, so a reader can tune the paper without configuring it
   first.
5. **Fail small.** A failing source degrades its own slot. It never fails a
   run, an edition, or another user.
6. **Self-hostable, no lock-in.** Plain Postgres, our own auth, no required
   third-party service. Hosted vendors sit behind interfaces.
7. **Extensible without rewrites.** New source types, rankers and features are
   additive. See `docs/extension-seams.md`.
8. **Lean.** Few dependencies. Reserve only what is cheap now and painful to
   retrofit.

## 2. Glossary (core terms)

| Term | Meaning |
|---|---|
| **Paper** | A user-owned configuration: name, schedule, layout, linked sources. Stored as a `profile`. A user can have several. |
| **Edition** | One immutable, composed issue of a paper: a frozen layout and source snapshot, the included items, and the cut decisions. |
| **Section** | A lettered group of pages in a layout (A, B, C…). Owns one selection rule and a fixed page count. See `docs/layout-and-rendering.md`. |
| **Page** | A fixed portrait geometry holding one or more modules. Lettered and numbered (A1, A2…). |
| **Module** | A presentational block inside a page, with a `style`, a `span` on the 12-column grid, and a `cap`. |
| **Placement** | One item's appearance in an edition: `full` (the primary appearance), `teaser` (a continuation), or `blurb` (a pointer to another page). |
| **Source** | A user-owned instance of a plugin plus config, e.g. "RSS plugin, this URL". |
| **Plugin** | Code that fetches and normalizes data into items. Instance-level; installed by the operator. |
| **Item / item version** | An item is a stable identity, `(source, external_id)`. Each content change is a new immutable *item version*. |
| **Pool** | All ingested item versions. Also the archive. Nothing is deleted at compose time. |
| **Provenance / reasons** | Structured records `{kind, code, params}` for include or cut. Never prose. |
| **Ranker** | Orders candidates; must return a reason for each. MVP rankers are rule-based and do no I/O. |
| **Decision model** | A non-generative model returning structured probabilistic answers. Post-MVP. See `docs/composition.md`. |
| **`DecisionProvider`** | The reserved interface over any decision model (hosted, local, or rules fallback). No MVP implementation. |
| **`Summarizer`** | The reserved interface over any text summarizer. No MVP implementation; MVP uses first-sentence extraction. |
| **Operator** | Whoever runs the instance. Has filesystem access and installs plugins. Distinct from the in-app **admin** role. |
| **Worker** | The background process. Runs the scheduler, ingest jobs, compose jobs, retention, account deletion, and later inference. Has no HTTP surface. The only place plugin code runs. |

Reserved terms (Jev, Clef, `data_class`) are defined in `docs/composition.md`
and `docs/extension-seams.md`. `capabilities` was retired (ADR-0036): the
browser is a fetch-layer capability, not a manifest field.

## 3. Scope

**MVP**
- Sign up and log in; onboarding with a default paper if nothing is chosen;
  interests chosen at sign-up.
- Choose, aggregate and modify sources through JSON or forms; typed error
  handling in the adapters.
- Per-paper schedule that runs aggregation and composition.
- Printable, newspaper-like, distraction-free reading UI with three presentations
  over the same frozen edition: **Newspaper** (two-page spreads with a compact
  shelf), **Magazine** (a turned leaf, one spread at a time) and **Single page**
  (a continuous vertical stack, the narrow-screen default). No column mode. See
  `docs/reader-rebuild-design.md`.
- Five shipping presets: The Daily, The Skim, The Weekender, The Wire, The
  Watchlist. See `docs/layout-and-rendering.md`.
- Multiple papers per user; shareable JSON bundles.
- Admin role for self-hosted instances.

**Deferred, with seams reserved:** decision-model curation, user context,
catalogues and moodboards, agent research, discount finder, friend tracker,
sharing, community sources, expandable panels, drag-and-drop, plugin-supplied
renderers, image caching, outbound email, public edition links, the Archive
preset. See `docs/extension-seams.md`.

**Non-goals for v1:** running user-submitted code, PyO3/Rust, cross-instance
federation, free-form layout.

## 4. Tech stack

| Area | Choice |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic, `uv` |
| Quality | `pytest`, `ruff`, `Pyrefly`, `import-linter` |
| Frontend | SvelteKit, Tailwind CSS v4, shadcn-svelte (settings only) |
| API contract | OpenAPI from FastAPI; TS client via `openapi-typescript` + `openapi-fetch` |
| Database | Plain PostgreSQL. Supabase as hosted Postgres in development only. No Supabase-specific features. |
| Auth | Our own: Argon2id (maintained library), server-side sessions in Postgres |
| Jobs | Postgres `jobs` table, `FOR UPDATE SKIP LOCKED` |
| Deployment | Docker images for release; native `uv` and Vite in development |

Dropped or deferred: FluidKit (too much third-party dependency), PyO3/Rust
(add behind the fetch layer only if a measured bottleneck appears), Supabase
Auth and row-level security (own auth; per-user scoping enforced in the
repository layer).

## 5. System overview

``` mermaid
flowchart TB
    Browser["Browser<br/>session cookie"]
    Web["SvelteKit (web)<br/>SSR, print, /api proxy"]
    API["FastAPI (api)<br/>auth, CRUD, enqueue"]
    Worker["Worker<br/>scheduler, ingest, compose, retention"]
    PG[("Postgres<br/>data, jobs, sessions")]
    Plugins["Plugin host<br/>first-party + PLUGINS_DIR"]
    Fetch["Shared fetch layer"]
    Decision["Ranker / DecisionProvider<br/>rules now; Clef/Jev later"]

    Browser -->|session cookie| Web
    Web -->|internal network, generated TS client| API
    API --> PG
    Worker --> PG
    Worker --> Plugins
    Plugins --> Fetch
    Fetch -->|internet| Internet((" "))
    Worker --> Decision
```

**Modular monolith.** One repo, deployed as four containers: `web`, `api`,
`worker`, `postgres`. `api` and `worker` run the same backend image with
different commands.

- **web (SvelteKit).** All UI, server-rendered pages, the print stylesheet, and
  a proxy that forwards the session cookie. **The browser never talks to FastAPI
  directly.** FastAPI is on the internal network only.
- **api (FastAPI).** Auth, CRUD for papers, sources and layouts, reading
  editions, config import/export. It enqueues jobs and never scrapes.
- **worker.** Scheduler tick, ingest jobs, compose jobs, retention, account
  deletion, and later decision-model inference. **The only place plugin code
  runs.**
- **postgres.** Domain data, job queue, sessions.

**Backend layering, enforced by `import-linter` in CI:**
- `api` and `worker` are thin entry points that call **services**, where all
  domain logic lives.
- Services call **repositories**, the only code that touches SQL. Repositories
  enforce per-user scoping.
- `app.onboarding` contains versioned, immutable starter-catalog data. Routes
  read it through onboarding services; creation and persistence stay in services.
- **Plugins** import only the plugin SDK. The **shared fetch layer** is their
  only route to the network. See `docs/plugins.md`.
- The **ranker / `DecisionProvider`** interface sits beside the composer so
  swapping rules for a model touches nothing else. See `docs/composition.md`.
- The **layout engine** (pagination and pointer resolution) sits inside the
  composer. It is I/O-free and deterministic. See `docs/composition.md`.
- `core` never imports `features`; features never import each other. See
  `docs/extension-seams.md`.

**Persistence conventions** (ADR-0008): repositories use SQLAlchemy Core
expressions. `app/models/` mirrors `docs/schema.md` as plain `Table`
definitions (no ORM); the contract stays the source of truth. Raw `text()` is
reserved for SQL Core cannot express (`FOR UPDATE`, `DISTINCT ON`). One
repository module per aggregate, split into Read and Write classes.

**Data flow.** The schedule tick enqueues ingest jobs per source. Each job runs
its plugin and appends item versions to the pool. A compose job applies each
section's rules to the pool, then paginates the selected items onto pages and
resolves pointer modules, and writes an immutable edition with decision
records. **The newspaper reading UI only ever reads editions**, never the
pool, so retention and pool changes cannot alter history. Notebook source
inspection is separate (ADR-0027): it can recover the owned immutable version a
kept mark names, or explicitly inspect an attachment's latest saved version.
Neither operation recomposes a newspaper or changes a frozen edition.

## 6. Doc map

| File | Covers | Source of truth for |
|---|---|---|
| `docs/ARCHITECTURE.md` (this file) | Purpose, principles, system overview, boundaries, MVP map, open items | The shape of the system |
| `docs/plugins.md` | Manifest, SDK, fetch layer, trust model, failure handling | How to write and run a plugin |
| `docs/data-model.md` | Tables, relationships, invariants, retention | The schema and its rules |
| `docs/composition.md` | Composer pipeline, rankers, pagination, reason codes, decision-model seam | How editions are built |
| `docs/layout-and-rendering.md` | Layout schema, sections/pages/modules, presets, renderers, print, sharing | How editions are displayed |
| `docs/auth-and-api.md` | Auth flow, roles, API conventions, endpoints | How the API behaves |
| `docs/onboarding.md` | Guided onboarding, catalog, first-edition flow | How a user gets started |
| `docs/extension-seams.md` | Every reserved seam and its future consumer | What is reserved and why |
| `docs/testing-and-deployment.md` | CI gates, test strategy, deployment, observability | How to verify and ship |
| `docs/decisions.md` | The decision log as standalone entries | Why a choice was made |
| `docs/adr/` | Architecture decision records for gated and spec changes | Long-form decisions |
| `harness/README.md` | The agent harness command contract | How the harness behaves |

Each spoke owns its content. If a fact appears in two places, one is the source
of truth and the other links to it.

## 7. MVP map and delivery shape

| MVP item | Designed in |
|---|---|
| Onboard users; default paper if nothing chosen | `docs/onboarding.md` |
| Sign up and log in | `docs/auth-and-api.md` |
| Choose interests at sign-up | `docs/onboarding.md` |
| Choose, aggregate and modify sources | `docs/plugins.md` |
| Error handling built in (adapters) | `docs/plugins.md`, `docs/composition.md` |
| Set a schedule to run aggregation | `docs/data-model.md`, `docs/composition.md` |
| Printable layout | `docs/layout-and-rendering.md` |
| Newspaper-like, simple UI | `docs/layout-and-rendering.md` |
| Access prior newspapers | `docs/data-model.md`, `docs/layout-and-rendering.md` |

The MVP is large. The implementation plan splits into five sub-projects, each
with its own plan and cycle:
1. **Foundation:** repo, tooling, CI, database, migrations, auth, roles, config.
2. **Ingestion and plugins:** plugin host, fetch layer, first-party plugins,
   scheduler.
3. **Composition:** composer, rankers, reasons, pagination, pointer resolution,
   editions, retention.
4. **Layout and rendering:** layout schema, presets, renderers, edition UI,
   print, history, column mode.
5. **Onboarding and admin:** guided onboarding, catalog, admin screens, import
   and export.

If scope must shrink, the cheapest cuts are the section-form editor, the invite
flow, and the audit log. Nothing else depends on them.

**Cross-sub-project coupling to watch:** sub-projects 3 and 4 are joined at the
layout schema and the pagination algorithm. Neither can be called done without
the other, because the composer's output *is* the renderer's input. Plan them
adjacently.

## 8. Open items and assumptions

**Open items**
- The empty final bullet of the MVP list.
- Clef's runtime and file format, to verify against primary sources before
  designing the models section. Only one secondary source has been reviewed.
- How plugins supply their own display code (the MVP uses first-party renderers
  and the generic fallback).
- Image caching (a known limitation in the MVP, a prerequisite for catalogues).
- Default catalog contents, to be chosen and verified at planning time.
- Database driver (async or sync, psycopg or asyncpg) and its pooler settings,
  decided at plan time.
- Outbound email (`Mailer` interface) and self-service password reset.
- The five shipping presets are drafts. Their contents should be validated
  against real source mixes before release; see `docs/layout-and-rendering.md`.
- The page-mode → column-mode breakpoint (proposed ~760px) is a guess until the
  reader exists.

**Assumptions to revisit**
- Trusted, in-process plugins are acceptable for v1; sandboxing is a future path.
- The 12-column span model, scoped to a page, is the right level of control.
  (Superseded the viewport-scoped reading; see decisions #20.)
- Polling, not streaming, is sufficient for "compose now".
- Cut records are retained 30 days; older editions therefore lose their "Left
  out" list while included items and reasons remain.
- Sharing is intra-instance only, now and for the foreseeable future.
- Pagination measurement uses `length_hint` from item metadata. This is
  approximate; exact measurement is deferred until content layout proves it
  insufficient.
