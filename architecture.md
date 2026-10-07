# Architecture: The Daily Tea

| | |
|---|---|
| **Status** | Draft for review. All sections were approved in conversation on 2026-10-06; this file awaits written-spec approval. |
| **Next stage** | Implementation plans, one per sub-project (see §14). |
| **Audience** | Developers and AI agents working on the project. §2 defines terms that are easy to misread. |

---

## 1. Purpose and principles

Daily Paper aggregates the sources a person cares about, from Substacks to which packages are arriving today, into a finite, distraction-free, newspaper-style **edition** composed on a schedule the user sets. It is meant to replace the compulsion to check a phone for fear of missing something. It is configurable enough that any user can use it and the developers use it themselves.

Principles, in priority order when they conflict:

1. **Finite.** An edition has an end and says so. No infinite scroll, no live-updating widgets. It is a newspaper, not a dashboard.
2. **Transparent.** Every item can answer "why am I here?" and every omission can answer "why was I left out?" The answer is stored data, not a guess made at display time.
3. **User-configured.** Sources, schedule and layout are user-owned, and layout and source definitions are shareable JSON.
4. **Fail small.** A failing source degrades its own slot. It never fails a run, an edition or another user.
5. **Self-hostable, no lock-in.** Plain Postgres, our own auth, no required third-party service. Hosted vendors are replaceable behind interfaces.
6. **Extensible without rewrites.** New source types, rankers and features are additive (§12).
7. **Lean.** Few dependencies. Reserve only what is cheap now and painful to retrofit.

## 2. Glossary

| Term | Meaning |
|---|---|
| **Paper** | A user-owned configuration: name, schedule, layout and linked sources. Stored as a `profile`. A user can have several. |
| **Edition** | One immutable, composed issue of a paper: a frozen layout and source snapshot, the included items, and the cut decisions. |
| **Source** | A user-owned instance of a plugin plus config, e.g. "RSS plugin, this URL". |
| **Plugin** | Code that fetches and normalizes data into items. First-party plugins use the same contract as third-party ones. Plugins are instance-level (installed by the operator), sources are user-level. |
| **Item / item version** | An item is a stable identity, `(source, external_id)`. Each content change is a new immutable *item version*. |
| **Pool** | All ingested item versions. Also the archive: nothing is deleted at compose time. |
| **Section** | A named block in a layout. It declares a selection rule (feed, window, rank, cap) and presentation (span, style, display options). |
| **Provenance / reasons** | Structured records `{kind, code, params}` stating why an item was included or cut. Never free-form prose. |
| **Ranker** | Orders a section's candidates and must return a reason for each. MVP rankers are rule-based. |
| **Decision model** | A *non-generative* model that evaluates an item against typed questions and returns structured probabilistic answers (a choice, score or yes/no probability, with confidence). It cannot write prose. Think of it as a "smart if statement" for conditions plain rules can't express. |
| **Jev** | TypeSafe AI's hosted decision model (early access since 2026-09-15). It is closed and hosted. Output is structured decisions, not text. |
| **Clef** | Cloudflare's open-source decision models (released 2026-10-01, Apache 2.0), a self-hostable counterpart to Jev. Early project notes spelled it "Clev"; they mean the same thing. Related open options exist (Kev, SemIf, Nimble, Laya). |
| **`DecisionProvider`** | Our interface over any decision model (hosted Jev, a local model from `MODELS_DIR`, or a rules fallback). The project is not tied to one vendor. |
| **Operator** | Whoever runs the instance (filesystem, env vars, plugins, models). Distinct from the in-app **admin** role. |

Decision models are a post-MVP feature. §8 and §12 explain where they plug in.

## 3. Scope

**MVP**
- Sign up and log in; onboarding with a default paper if nothing is chosen; interests chosen at sign-up.
- Choose, aggregate and modify sources through JSON or forms; typed error handling in the adapters.
- Per-paper schedule that runs aggregation and composition.
- Printable, newspaper-like, distraction-free reading UI; access to prior editions.
- Multiple papers per user; shareable JSON bundles.
- Admin role for self-hosted instances.

**Deferred, with seams reserved (§12):** decision-model curation (Clef/Jev), user context, catalogues and moodboards, agent research, discount finder, friend tracker, sharing, community sources, expandable panels, drag-and-drop, plugin-supplied renderers, image caching, outbound email, public edition links.

**Non-goals for v1:** running user-submitted code, PyO3/Rust, cross-instance federation, free-form layout.

## 4. Tech stack

| Area | Choice |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic, `uv` |
| Quality | `pytest`, `ruff`, `Pyrefly`, `import-linter` |
| Frontend | SvelteKit, Tailwind CSS v4, shadcn-svelte (settings screens only) |
| API contract | OpenAPI exported from FastAPI, TypeScript client generated with `openapi-typescript` + `openapi-fetch` |
| Database | Plain PostgreSQL. Supabase is used as hosted Postgres in development only. No Supabase-specific features. |
| Auth | Our own: Argon2id (maintained library), server-side sessions in Postgres |
| Jobs | Postgres `jobs` table, `FOR UPDATE SKIP LOCKED` |
| Deployment | Docker images for release; native `uv` and Vite dev servers in development |

Dropped or deferred: FluidKit (too much third-party dependency; plain FastAPI plus a generated client instead), PyO3/Rust (add behind the fetch layer only if a measured bottleneck appears), Supabase Auth and row-level security (own auth; per-user scoping enforced in the repository layer).

## 5. System overview

```
Browser
   │  session cookie
   ▼
SvelteKit (web)  ── SSR pages, print view, /api proxy
   │  internal network, generated TS client
   ▼
FastAPI (api) ──────────┐
                        ├── services → repositories ──► Postgres
Worker (same image) ────┘                               (data, job queue, sessions)
   │
   ├── plugin host ──► plugins (first-party + PLUGINS_DIR) ──► shared fetch layer ──► internet
   └── ranker / DecisionProvider (rules now; Clef/Jev later; MODELS_DIR)
```

**Modular monolith**, one repo, deployed as four containers: `web`, `api`, `worker`, `postgres`. `api` and `worker` run the same backend image with different commands.

- **web (SvelteKit):** all UI, server-rendered pages, the print stylesheet, and a proxy that forwards the session cookie. **The browser never talks to FastAPI directly.** FastAPI is on the internal network only.
- **api (FastAPI):** auth, CRUD for papers, sources and layouts, reading editions, config import/export. It enqueues jobs and never scrapes.
- **worker:** scheduler tick, ingest jobs, compose jobs, retention, account deletion, and later decision-model inference. **The only place plugin code runs.**
- **postgres:** domain data, job queue, sessions.

**Backend layering, enforced by `import-linter` in CI**
- `api` and `worker` are thin entry points that call **services**, where all domain logic lives.
- Services call **repositories**, the only code that touches SQL. Repositories enforce per-user scoping.
- **Plugins** import only the plugin SDK (manifest and item types), never services or repositories. The **shared fetch layer** is their only route to the network.
- The **ranker / `DecisionProvider`** interface sits beside the composer so swapping rules for a model touches nothing else.
- `core` (auth, sources, ingestion, editions, layout) never imports `features`; features never import each other (§12).

**Data flow.** The schedule tick enqueues ingest jobs per source. Each job runs its plugin and appends item versions to the pool. A compose job applies each section's rules to the pool and writes an immutable edition with decision records. **The reading UI only ever reads editions**, never the pool, so retention and pool changes cannot alter history.

## 6. Plugins and ingestion

A plugin is a folder with a manifest and a Python module. First-party plugins (`rss`, `web_scrape`, and so on) have the same structure as anything in `PLUGINS_DIR`.

```toml
# plugin.toml
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"            # contract version it targets
produces = ["article@1"]      # item types + schema versions
data_class = "public"         # "public" | "personal"          (reserved, see §12)
capabilities = []             # e.g. "llm", "browser"; default none (reserved)
timeout_s = 30                # capped by the instance        (reserved)

[config]                       # JSON Schema: validates JSON config and drives the settings UI
schema = "config.schema.json"  # fields may be marked "secret": true or "personal": true
```

**Interface:** one function, `async fetch(ctx, config) -> FetchResult`. A result is a list of items or a typed failure. `ctx` provides:
- `ctx.http`: the shared fetch client.
- `ctx.state`: a small per-source value persisted between runs (ETag, cursor, last-seen ID), so fetches are incremental.
- `ctx.log` and `ctx.now`.

Plugins have **no database access**.

**Items use an open envelope:** `{type, schema_version, external_id, title, url, published_at, payload}`. First-party types (`article`, `release`, `status_event`) are a typed discriminated union in the OpenAPI schema. Unknown types, such as a type from a dropped-in plugin, render through the generic fallback, so plugin types need no frontend rebuild.

**Sources.** A source is a plugin ID plus config JSON, optional schedule override, tags, enabled flag and plugin `state`. Secrets live in a separate encrypted column (key from `SECRETS_KEY`), are write-only through the API and are stripped on export. Declarative sources ("this RSS feed", "this CSS selector on this page") are just config for first-party plugins, so users never submit code.

**Shared fetch layer.** The only route to the network:
- Timeouts, response size caps, per-host rate and concurrency limits.
- SSRF blocking of private, loopback and link-local ranges, checked after DNS resolution and again on every redirect.
- Conditional GETs (ETag, `If-Modified-Since`) and retry with backoff.
- A **shared response cache for unauthenticated GETs** keyed by URL, with a short TTL. Requests from a source with secrets **bypass the cache** so private content cannot leak across users.

**Failure handling.** Every ingest writes a `source_runs` row with status (`ok`, `partial`, `failed`), a typed error (`timeout`, `unreachable`, `parse_error`, `auth_required`, `rate_limited`, `plugin_crash`, `schema_violation`), duration and counts. Items that fail validation are dropped and counted, making the run `partial`. Repeated failures back the source off and mark it degraded. The composer then renders that source's slot as "unavailable" with the reason. A plugin crash never affects other sources or the run.

**Loading.** At worker start, built-in plugins and then `PLUGINS_DIR` (only when explicitly enabled; unset in hosted deployments) are scanned. Manifests are validated for SDK compatibility and written to the `plugins` table so the API can build settings UI. A plugin that fails to load is reported in the admin view and skipped.

**Trust model.** Plugins are operator-trusted. They are async-only with an in-process timeout in the MVP. A plugin that blocks a thread cannot be force-killed in-process, which is accepted for trusted plugins. The `fetch()` contract does not assume trust, so moving plugins into subprocesses or a sandbox later does not change it. End users never install code.

## 7. Data model

UUID primary keys, `timestamptz` in UTC. A paper's local date is derived from the owner's timezone when composed.

```
users ─┬─ sessions
       ├─ profiles (papers) ─┬─ profile_sources ──► sources ─┬─ source_runs
       │                     ├─ profile_item_seen            └─ items ── item_versions
       │                     └─ editions ─┬─ edition_items ──► item_versions (RESTRICT)
       │                                  └─ edition_cuts  ──► item_versions (SET NULL)
       └─ sources            jobs, plugins, instance_settings, invites, audit_log, worker_heartbeat
```

**Identity and instance**
- `users`: email, password hash, timezone, `interests` (text array), `role` (`user` | `admin`), `onboarded_at`, disabled flag.
- `sessions`: hashed token, user, expiry, last seen.
- `invites`: hashed token, creator, expiry, used-by.
- `instance_settings`: signup mode, default quotas. Environment variables supply first-start defaults.
- `audit_log`: append-only record of admin actions (actor, action, target, time; no content).
- `worker_heartbeat`: one row per worker with a last-beat time.

**Papers**
- `profiles`: user, name, schedule (days of week plus local time), `next_compose_at` (indexed; the worker polls it), `layout` (current layout JSON, schema-versioned), `archived_at`.
- `profile_sources`: profile, source, **alias**, priority (1 to 5), muted flag. Layouts reference *aliases*, never source IDs, which makes shared JSON portable.

**Sources and the pool**
- `sources`: user, plugin ID, name, config JSON, encrypted secrets, tags, enabled flag, optional schedule override, plugin `state`, health status, consecutive failures, `next_fetch_at`, `archived_at` (**soft delete**, so history never loses its source), `config_hash`, `allow_external_processing` (default false), `catalog_ref` (nullable).
- `source_runs`: one row per ingest (§6).
- `items`: stable identity, unique on `(source_id, external_id)`.
- `item_versions`: **append-only**. Type, schema version, title, URL, publish time, payload, content hash, fetch time. A changed hash adds a version and never updates a row.

**Editions**
- `editions`: profile, sequential `number`, local date, compose time, trigger (`schedule`, `manual`, `catchup`), status (`ready` | `partial`), **frozen layout**, **frozen source snapshot** (aliases, plugin, settings without secrets, and each source's health and failure reason at compose time), composer version.
- `edition_items`: *included* entries: edition, section key, position, item version, resolved display options, structured reasons. The item-version FK is **`ON DELETE RESTRICT`**, so retention cannot purge anything an edition shows. The database enforces this.
- `edition_cuts`: *cut* decisions: edition, section, item version, source, **title and URL snapshots**, structured reasons. The item-version FK is `ON DELETE SET NULL`, so a "why was this cut?" record survives pruning without pinning the pool.
- **Reasons** are one versioned JSON shape `{kind: rule|cap|window|seen|decision_model, code, params}`. A `decision_model` reason carries question, answer, probability, confidence, provider and model, so a future ranker needs no schema change.

**Seen-once**
- `profile_item_seen`: profile, item, first edition, time. Keyed per *item*, not per version, so a silently edited article does not reappear. A section may opt out (`repeat: true`).

**Instance-level**
- `plugins`: written by the worker at startup (ID, version, manifest, load status, error).
- `jobs`: kind, payload, state, `run_at`, attempts, lock owner and time, last error, **dedupe key** (so ticks never double-enqueue). Kinds: `ingest_source`, `compose_profile`, `retention`, `delete_account`.
- The **catalog** of starter sources ships as versioned files in the repo (§11), with no table in the MVP.

**Invariants**
- Editions and `item_versions` are never updated. The only deletions are retention and explicit user deletion.
- Every repository query takes a `user_id` scope. There are no unscoped reads, and tests assert this.
- **Sources belong to the user and are shared across that user's papers.** A source is ingested once per user. Nothing is shared between users, so one user's data can never appear in another's paper. Cost: two users following the same feed fetch it twice, mitigated by the shared fetch cache. `config_hash` allows a future shared ingestion layer for public sources.
- **Retention** (defaults configurable, 30 days): prune cut records, and prune `item_versions` that no edition references. **Item identity rows and `profile_item_seen` rows are kept**, so a feed that re-emits an old article cannot make it look new. Included items live as long as their edition.
- Deleting an account is an explicit job that removes editions before pool rows, because of the `RESTRICT` rule.
- Known limitation: media is stored as URLs, so old editions' images can break (§16).

## 8. Composition and provenance

The **composer is a deterministic function**: frozen layout, source snapshot, candidate pool, seen set and an injected clock in; an edition plus decision records out. It does no I/O and records its version on every edition.

**Timing.** For a scheduled edition the worker enqueues ingest jobs a configurable **lead time** (default 15 minutes) before the compose time, skipping sources that are already fresh. The compose job runs on schedule and **does not wait**. It uses what the pool holds, and a failed or stale source is flagged in the source snapshot so its slot reads "unavailable" or "last updated yesterday". Compose jobs carry a dedupe key per profile and slot.

**Pipeline** (per section, in layout order):
1. **Feed match.** Sources = union of the section's `aliases` and `tags`; if neither is given, all enabled linked sources. Then filter by `types` if given. Candidates are the latest version of each item. Muted and disabled sources are excluded.
2. **Window.** Apply the time window (`24h`, `7d`, `today`, and so on).
3. **Seen filter.** Drop items already shown in this paper unless `repeat: true`.
4. **Claim check.** An item already *included* in an earlier section is cut here. An item that was cut earlier (for example by a cap) stays available.
5. **Rank.** The section's ranker orders the survivors.
6. **Cap.** Keep the top N. A section without a cap shows everything eligible, subject to a global per-edition ceiling (default 200) so editions always stay finite.

An item appears at most once per edition; the first section in layout order wins.

**Ranker interface**

```python
class Ranker(Protocol):
    def rank(self, candidates: Sequence[Candidate], ctx: RankContext) -> list[Ranked]: ...
# Ranked = (item_version_id, score, reasons: list[Reason])   # reasons must be non-empty
```

The MVP ships `newest_first` and `source_priority` (priority descending, then newest). The composer rejects any ranker that returns an item without a reason, and a contract test enforces this for every ranker.

**Reserved decision-model stage** between steps 3 and 5. It will take typed questions from a future `curation` block, apply a user-visible probability threshold and **fail open**, recording `decision_unavailable` rather than failing the compose. Sources must permit external processing (`allow_external_processing`) before a hosted provider may see their items. The MVP schema contains only the reserved `fallback` slot (default `none`, later `older_items` for slow-news days).

**Reason codes** (stored as `{kind, code, params}`, rendered to sentences by UI templates):
- Included: `matched_feed`, `within_window`, `unseen`, `rank_newest`, `rank_priority`.
- Cut: `cut_cap`, `cut_window`, `cut_seen`, `cut_claimed_by_section`.

Cut records are written only for items that matched a section's feed but were excluded.

**Writes.** One transaction writes the edition, `edition_items`, `edition_cuts` and new `profile_item_seen` rows, then advances `next_compose_at`. Failure rolls back, so there are no half-written editions. If a worker was down, it catches up with **one** edition triggered as `catchup` and schedules the next future slot. It does not backfill.

**Schedules** are stored in the owner's timezone ("7am on weekdays" means their 7am), with tests for DST gaps and overlaps.

**Manual runs.** "Compose now" creates a real edition showing what is new since the last one. **Layout previews are dry runs**: they are not stored and do not consume seen state. Multiple editions per day are allowed (`number` is sequential, latest wins).

**Quiet days.** Empty sections collapse, with an optional per-section message. An edition with nothing new says so plainly. A paper that can say "that's all" is the anti-FOMO feature.

## 9. Layout and rendering

A layout is JSON, validated by a versioned schema. The composer reads its selection fields, and the renderer reads its presentation fields.

```json
{
  "schema": 1,
  "name": "Weekday morning",
  "sections": [
    { "key": "lead", "title": "Top story", "span": 8, "style": "lead",
      "feed": { "tags": ["tech"], "types": ["article"] },
      "window": "24h", "rank": "source_priority", "cap": 1 },

    { "key": "deliveries", "title": "Arriving today", "span": 4, "style": "list",
      "feed": { "aliases": ["parcels"] },
      "window": "today", "repeat": true, "empty": "Nothing arriving today." },

    { "key": "music", "title": "New releases", "span": 12, "style": "grid",
      "feed": { "types": ["release"] }, "window": "7d", "rank": "newest_first", "cap": 6,
      "display": { "release": { "show_cover": true } } }
  ]
}
```

**Rules**
- **Grid:** 12 columns, each section takes a `span` of 1 to 12. Sections sit in layout order, and consecutive sections whose spans fit share a row (8 + 4 above). There is no dense packing and no positioning. DOM order, reading order and layout order are identical.
- **Narrow screens:** every section becomes full width, order preserved.
- **Validation:** unknown keys are rejected on save and import. An unknown `style` falls back to `list`. Layouts migrate forward on read, so frozen layouts in old editions always render.

**Presets** ship as layout files in the repo: `front_page`, `single_column`, `compact`. They select by tag and type, never by alias, so they work for a brand-new user. Choosing one copies it into the paper, and from then on it is the user's own JSON.

**Rendering**
- **Renderer registry** keyed by item type and schema version. Each renderer declares an option schema, and the settings UI is generated from it ("show cover art" appears wherever a section contains releases). MVP renderers: `article`, `release`, `status_event`, plus the generic fallback (title, link, source, date, summary if present).
- **Editions render from their frozen layout** and `edition_items`, so a past edition looks identical years later.
- **Server-rendered.** An edition is fully readable without JavaScript. JS serves settings and previews only.

**Chrome (MVP)**
- Masthead with paper name, edition number and date.
- Footer with an item and source count and a plain **end-of-paper marker**.
- A native `<details>` "why is this here?" disclosure on each item, rendered from its reasons.
- A collapsed **"Left out"** page at the end, built from `edition_cuts`.
- Previous and next links, plus a per-paper history list by date.

**Print.** The same page with an `@media print` stylesheet and a Print button; no separate view. It sets `@page` margins, uses `break-inside: avoid` on items and `break-after: avoid` on section headers, hides app chrome and the "why" controls, and prints each link's domain beside the item.

**Accessibility and feel.** Semantic HTML with correct heading order, keyboard access, `prefers-reduced-motion` respected, light and dark themes through CSS variables, and a serif-led newspaper typographic scale. Theme and typography are **per-user settings, not part of shared layout JSON**.

**Customization (MVP):** a preset picker; a section editor with forms for title, span, cap, window, feed and display options (reordering by up/down buttons); and a **raw JSON editor** with live schema validation and **dry-run preview**.

**Sharing.** A **bundle** is a layout plus source definitions keyed by alias. Config fields marked `secret` or `personal` are stripped on export. Import validates the bundle and shows what will be created and what was omitted. A source whose plugin is not installed is created disabled, with the reason shown.

**Deferred:** expandable panels (needs a design discussion to avoid dashboard creep), drag-and-drop, free-form positioning, plugin-supplied renderers.

## 10. Auth, roles and API

### Auth
- **Passwords:** Argon2id via a maintained library; minimum length 12, no composition rules. We write no cryptography.
- **Sessions:** random 256-bit token, only its hash stored. Cookie is `httpOnly`, `Secure` outside local dev, `SameSite=Lax`. Sliding idle expiry plus an absolute maximum. A password change revokes other sessions, and users can list and revoke their sessions.
- **CSRF:** `SameSite=Lax` plus an `Origin` check on every state-changing request, enforced in the SvelteKit proxy and again in FastAPI.
- **Brute force:** per-account and per-IP login throttling with counters in Postgres. Failure responses are uniform and do not reveal whether an email is registered.
- **How FastAPI trusts requests:** it is internal-only, and the session cookie forwarded by the SvelteKit proxy is the credential. The worker has no HTTP surface.
- **`AuthProvider` interface:** email and password is the only implementation. OAuth/OIDC or passkeys can be added behind it.

### Roles
`users.role` is `user` or `admin`. The first admin is created **from a CLI command**, never from the web, and an instance with no admin shows a setup-instructions page instead of a login form.

**Admins can:** list, disable and re-enable users and change roles; create and revoke invites; reset a user's password (a one-time link shown to the admin once, which revokes that user's sessions); change signup mode and quotas; view operational metadata (plugin and model load status, queue health, failing sources instance-wide).

**Admins cannot:** read any user's papers, sources, layouts, editions or secrets through the app, see passwords, or install plugins or models from the web (that stays operator-only on the filesystem).

**Limit, stated plainly in the docs:** this is access control *inside the app*. Whoever operates the server and holds `SECRETS_KEY` can still read the database.

**Guardrails:** the last active admin cannot be demoted or disabled; disabling a user revokes sessions and makes the worker skip their schedules and sources; admin actions go to `audit_log`. Role checks live in a FastAPI dependency. A hidden UI link is not a permission.

**Signup modes** (`instance_settings`): `open`, `invite` (needs a valid invite token), `closed` (accounts created by an admin with a one-time password link). The dev compose file defaults to `open`; the docs say to change it before exposing an instance publicly, because every user can make the server fetch URLs.

### API conventions
- REST/JSON under `/v1`. Pydantic models define the OpenAPI schema, exported to a committed `openapi.json`. **CI regenerates the TypeScript client and fails on any diff.**
- Errors are RFC 9457 `problem+json` with a stable machine-readable `code`.
- Ownership: every resource is scoped to the current user in the repository layer. Another user's resource returns **404, not 403**.
- Cursor pagination on lists. Editions are immutable, so reads send long-lived `private` cache headers and an ETag.
- Secrets are write-only. The API returns only `has_secret: true`.
- Configurable size and count caps: layout JSON, source config, sources per user, papers per user.

### Endpoints (MVP)

| Area | Endpoints |
|---|---|
| Auth and account | signup, login, logout, `GET/PATCH /me`, change password, list and revoke sessions |
| Papers | CRUD on `/profiles`, including schedule; `PUT .../layout` validates on save |
| Preview and compose | `POST .../preview` (dry run, nothing stored); `POST .../editions` (compose now, **202** with a job ID, UI polls) |
| History | `GET .../editions`, `GET /editions/{id}`, `GET /editions/{id}/cuts` |
| Sources | CRUD on `/sources`; link to papers with alias, priority, mute; `POST /sources/{id}/fetch`; `GET /sources/{id}/runs` |
| Catalog and plugins | `GET /plugins` (manifests and config schemas), `GET /catalog`, `GET /presets` |
| Sharing | `GET .../export`; `POST /profiles/import` with a `dry_run` flag |
| Onboarding | `POST /onboarding` |
| Ops | `/healthz`, `/readyz` (unauthenticated); `/v1/admin/*` |

### SvelteKit side
Page `load` functions call the API on the internal network through the generated client, forwarding the session cookie. A catch-all `/api/*` proxy serves browser-initiated calls (strips hop-by-hop headers, caps body size, performs the Origin check). The app sets security headers including a strict CSP.

### Instance configuration
One typed settings object from environment variables: `DATABASE_URL`, optional `DATABASE_DIRECT_URL` (§13), `SECRETS_KEY`, `SIGNUP_MODE` (first-start default), `PLUGINS_DIR`, `MODELS_DIR`, and the caps above. The app fails fast at startup if a required value is missing or invalid. Secrets, paths and database URLs are env-only and never editable from the web.

**Not in the MVP:** API tokens for third-party clients, public or unauthenticated edition links, social login, outbound email. A `Mailer` interface is reserved (SMTP the likely first implementation). Until then, password reset goes through the admin.

## 11. Onboarding

Onboarding is a **guided pass through the real settings screens** (interests, source picker, schedule), each shown in "guided mode" with a "skip to full settings" link. There is no separate wizard with its own code, so onboarding and settings cannot drift apart. Every step can be skipped.

1. **Account:** email, password, timezone (detected, editable).
2. **Interests:** a pick-list of catalog tags.
3. **Sources:** catalog entries matching the interests, pre-checked, with the user free to untick. With no interests chosen, the default starter set is shown.
4. **Schedule:** days and local time; default weekdays 07:00.

**Creation is one transaction** (`POST /onboarding`): it creates the first paper from the `front_page` preset, copies chosen catalog entries into normal `sources` rows with aliases, saves the schedule, sets `users.onboarded_at`, then queues ingestion and a first edition (trigger `manual`). Until `onboarded_at` is set, login redirects into onboarding. Wizard state lives in the browser, so abandoning it creates nothing.

**First edition.** The user lands on a "preparing your first paper" page that polls the job, then on the real edition view with a dismissible intro panel (what sections are, what "why is this here?" and "Left out" do, where to change schedule and layout, a link to Settings). Slow or failing sources show as "unavailable" with the reason, as everywhere else.

**Interests and transparency.** Interests only affect which sources are suggested and pre-checked. They never silently bias ranking or curation.

**The catalog** ships as versioned files in the repo. Each entry has an ID, plugin, config, tags, display name and description. Every shipped entry must work without an account or API key. CI validates entries against the schema, and a separate scheduled check flags dead feeds. Which feeds go into the default set is a content decision for planning, to be verified then. A user who skips everything still gets a working paper.

Admins use the same onboarding. Additional papers later are created from Settings (preset, blank, or imported bundle) through the same creation code.

## 12. Extension seams

Principle: make the right things additive, and reserve now only what is cheap now and painful to retrofit.

| Idea | Where it lives | What it needs later (additive) |
|---|---|---|
| **User context and decision-model categorization** | `DecisionProvider` and the reserved stage in §8 | An `item_annotations` side table (item version, question, provider, model, answer, probability, confidence, optional profile ID when user-context dependent); a `user_context` field; `labels` in layout feeds |
| **Catalogues and moodboards** | A feature module | `collections` and `collection_entries` that pin item versions under the same retention rule; free-form positions live in the *entry*, so the paper layout rule is untouched |
| **Agent research, discount finder, friend tracker** | Plugins (that is, sources) | New item types (`report`, `offer`, `person_update`) need no migration thanks to the open envelope. Price history comes free, since each price change is a new item version. Browser automation (e.g. BrowserUse) arrives as a plugin with the `browser` capability |
| **Sharing** | A feature module | A `shares` table pinning an item version, with a token and expiry, and a public read-only route |
| **Community sources** | Catalog and bundle formats | A catalog loader reading several providers (built-in, local directory, later a remote index). **Code plugins never install from the web**, so the trust model holds |
| **Models folder and discovery** | `MODELS_DIR` plus `DecisionProvider` | Instance-level, like plugins. Later: suggestions and Hugging Face download |

**Reserved now (all cheap):**
1. Manifest fields `data_class`, `capabilities`, `timeout_s`. `data_class` governs sharing, whether a hosted model may see an item, whether the fetch cache is bypassed, and what export strips.
2. `sources.allow_external_processing` (default false).
3. `sources.catalog_ref` (nullable), for "update available" and attribution.
4. **A retention registry** listing every table with a foreign key to `item_versions`. A test introspects the schema and **fails if any such table is missing from the registry**, so a feature cannot let retention purge saved or shared items.
5. The `core` / `features` package split enforced by `import-linter`. A feature brings its own routes, services, repositories and job kinds, registered at startup, and talks to the rest through IDs and jobs.
6. **Rule: derived data goes in side tables keyed by item version, never into `item_versions`.** Item versions stay immutable.

**Deliberately not reserved:** tables for collections, shares and annotations, and a shared `entities` table. Each is an ordinary migration later.

**Decisions recorded**
- **Items nobody fetched** (saved links, pasted notes, manual sources) go through a first-party `manual` plugin, a "Saved by me" source, so every item keeps a source and a version. Not in the MVP, but nothing special-cases a source-less item. This is also the answer to the overview's "curated vs manually added" question.
- **Sharing scope:** within one instance first, a public read-only link later. Cross-instance federation is not planned. Only `public` data-class sources would ever be shareable.
- **Decision-model hosting:** self-hosted models from `MODELS_DIR` are the default path. A hosted provider receives item content only for sources that opt in. Model files can run code on load in some formats, so docs prefer safe formats, and the operator is trusted as with plugins.
- **Image caching** is required before moodboards, since a board of broken images is useless.

## 13. Testing, deployment, observability

### Testing
- **Real Postgres in tests**, never SQLite and never a remote database. The queue, `SKIP LOCKED`, `RESTRICT` rules and retention are Postgres semantics. CI uses a service container; locally, the compose Postgres with a separate test database (or testcontainers).
- **CI gates:** `pytest`, `ruff`, `Pyrefly`, `import-linter`, `svelte-check`, Vitest, Playwright, OpenAPI and client drift check, and a **Docker build-and-boot check** (build the images, start the stack, assert `/readyz`).
- **Contract tests for every plugin and ranker:** plugins return valid items or a typed failure and touch the network only via `ctx.http`; rankers give a reason for every item.
- **Composer golden files:** fixed pool, layout, seen set and clock yield byte-identical editions and decision records.
- **Invariant tests:** no unscoped repository query returns another user's rows; the retention registry covers every table that references `item_versions`; editions and item versions are never updated.
- **Fetch-layer security tests:** SSRF through redirects, DNS rebinding, oversized responses, slow-loris timeouts.
- **Schedule tests:** timezones, DST gaps and overlaps, missed runs, double ticks.
- **Playwright flows:** onboarding, login, reading an edition, history, print rendering.
- **Plugin fixtures** are recorded responses. A live-network smoke test runs separately and cannot block a merge.

### Deployment
- **Development:** `uv` and the Vite dev server run natively. A Postgres is needed: `docker compose up postgres`, a locally installed Postgres, or a personal remote database. Each developer needs **their own database**, because a shared one causes migration collisions and workers claiming each other's jobs.
- **Release:** two published images (`backend`, used for both `api` and `worker`, and `web`), pushed by CI on tagged releases. A sample `compose.yaml` ships with them. **The bundled Postgres is an optional profile**, so an operator chooses the bundled database or any remote Postgres via `DATABASE_URL`.
- **Migrations** run as a one-shot step before `api` and `worker` start, guarded by a Postgres advisory lock.
- **Postgres version:** pin the major version in CI and compose, since a hosted dev database may differ from what operators run.
- **Pooled connections (Supabase and similar):** transaction-mode pooling (port 6543 on Supabase) does not support prepared statements, session-level `SET` or advisory locks, while session mode and direct connections behave like ordinary Postgres. Therefore **migrations and the worker use `DATABASE_DIRECT_URL`** (direct or session mode), which defaults to `DATABASE_URL`. If the API is pointed at a transaction pooler, the driver's prepared-statement cache must be disabled; the exact setting depends on the driver chosen at plan time.
- **Operator responsibilities, documented, not automated:** TLS and the public reverse proxy (only `web` is exposed; an example config is provided), backups with `pg_dump`, and a separate backup of `SECRETS_KEY` (without it, stored source secrets are unrecoverable).

### Observability
- Structured JSON logs with a request or job ID on every line. Secrets and item content are never logged.
- `/healthz` (liveness) and `/readyz` (database and migration state). The worker writes a heartbeat row.
- The admin operations page reads existing tables (`jobs`, `source_runs`, `plugins`, `worker_heartbeat`): queue depth, stuck jobs, failing sources, plugin and model load status.
- Prometheus metrics and error-reporting hooks are post-MVP.

## 14. MVP map and delivery shape

| MVP item | Designed in |
|---|---|
| Onboard users; default paper if nothing chosen | §11 |
| Sign up and log in | §10 |
| Choose interests at sign-up | §11 |
| Choose, aggregate and modify sources; JSON or easy configuration | §6, §9 |
| Error handling built in (adapters) | §6, §8 |
| Set a schedule to run aggregation | §7, §8 |
| Printable layout | §9 |
| Newspaper-like, simple, distraction-free UI | §9 |
| Access prior newspapers | §7, §9 |
| *(empty final bullet in the original MVP list)* | **Not designed. Awaiting input from the project owner.** |

The MVP is large, and the implementation plan is expected to split into sub-projects, each with its own plan and implementation cycle:
1. **Foundation:** repo, tooling, CI, database, migrations, auth, roles, config.
2. **Ingestion and plugins:** plugin host, fetch layer, first-party plugins, `jobs`, scheduler, source management.
3. **Composition:** composer, rankers, reasons, editions, retention.
4. **Layout and rendering:** layout schema, presets, renderers, edition UI, print, history, customization UI.
5. **Onboarding and admin:** guided onboarding, catalog, admin screens, import and export.

If scope must shrink, the cheapest cuts are the section-form editor (keeping presets and the JSON editor), the invite flow, and the audit log. Nothing else depends on them.

## 15. Decision log

| # | Decision | Reason |
|---|---|---|
| 1 | Multi-user from day one (`user → profile → edition`) | Cheap now, painful to retrofit; keeps "any user can use it" honest |
| 2 | Editions are immutable snapshots, composed on a user schedule | History must show exactly what the user saw |
| 3 | Plugins are trusted, instance-level folders; first-party adapters use the same contract; sources are user-level config | Safe in a multi-user world without sandboxing |
| 4 | Layout is JSON sections on a 12-column flow grid, with presets | Prints well, shareable, avoids dashboard drift |
| 5 | MVP curation is explicit rules; rankers must return reasons; decision models later | Transparency as a contract |
| 6 | Worker process with Postgres as queue and scheduler; no `pg_cron`; catch up once | Isolation, no extra infrastructure, same behavior on any Postgres |
| 7 | Own auth with Argon2id and Postgres sessions; Supabase is hosting only | No vendor lock-in, easy to self-host |
| 8 | FastAPI is the only database client | One access-control boundary |
| 9 | Plain FastAPI plus generated TypeScript client; no FluidKit | Fewer third-party dependencies |
| 10 | Browser talks only to SvelteKit | No CORS, FastAPI stays internal, simple print SSR |
| 11 | Per-edition frozen layout and source snapshot; item versions are append-only; `RESTRICT` and `SET NULL` FKs | Reproducible history without pinning the pool |
| 12 | Per-user sources plus a shared fetch cache; `config_hash` reserved | Privacy first, politeness through cache |
| 13 | Decision models behind `DecisionProvider`; self-hosted models from `MODELS_DIR` | Swappable, no vendor lock-in |
| 14 | `user` and `admin` roles; admins have no content access | Required for self-hosting |
| 15 | Onboarding is guided mode over the real settings screens | No duplicated UI |
| 16 | Develop natively; release as Docker images; CI builds and boots them on every PR | Fast dev loop, Dockerfiles cannot rot |
| 17 | PyO3/Rust out of v1 | Add behind the fetch layer only if measured |

## 16. Open items and assumptions

**Open items**
- The empty final bullet of the MVP list.
- Clef's runtime and file format, to verify against primary sources before designing the models section. Only one secondary source has been reviewed.
- How plugins supply their own display code (the MVP uses first-party renderers and the generic fallback).
- Image caching (a known limitation in the MVP, a prerequisite for catalogues).
- Default catalog contents, to be chosen and verified at planning time.
- Database driver (async or sync, psycopg or asyncpg) and its pooler settings, decided at plan time.
- Outbound email (`Mailer` interface) and self-service password reset.

**Assumptions to revisit**
- Trusted, in-process plugins are acceptable for v1; sandboxing is a future path.
- The 12-column span model is the right level of control (alternative: a handful of fixed widths).
- Polling, not streaming, is sufficient for "compose now".
- Cut records are retained 30 days; older editions therefore lose their "Left out" list while included items and reasons remain.
- Sharing is intra-instance only, now and for the foreseeable future.
