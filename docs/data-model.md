# Data model

> **Partly expired (13 November 2026).** These sections describe the previous composition
> direction and are kept only until the code changes: §5 Editions, the `layout` and
> `edition_items` block columns. See `docs/curated-edition-design.md` §13.

> Source of truth for: invariants, relationships in prose, retention rules.
> The concrete DDL and the ER diagram live in `docs/schema.md`.
> End-to-end interaction sequences live in `docs/user-flows.md`.

UUID primary keys, `timestamptz` in UTC. A paper's local date is derived from
the owner's timezone when composed.

## 1. Entity sketch

``` text
users ─┬─ sessions
       ├─ profiles (papers) ─┬─ profile_sources ──► sources ─┬─ source_runs
       │                     ├─ profile_item_seen            └─ items ── item_versions
       │                     └─ editions ─┬─ edition_items ──► item_versions (RESTRICT)
       │                                  └─ edition_cuts  ──► item_versions (SET NULL)
       └─ sources            jobs, plugins, instance_settings, invites, audit_log, worker_heartbeat
```

## 2. Identity and instance

- `users`: username (unique; `^[a-z0-9_]{3,}$`, lowercase, `admin` reserved;
  ADR-0001), optional email (unique when set), password hash, timezone,
  `interests` (text array), `role` (`user` | `admin`), `onboarded_at`,
  disabled flag.
- `weather_prefs`: at most one row per user, deleted with the account. It stores
  an `F` or `C` unit, a `manual` or `device` mode, and an optional versioned
  location with a label and coordinates rounded to two decimal places. A null
  location requires `manual` mode; legacy rows default to `manual`. It stores no observations or
  forecasts. Rounding limits precision but does not anonymize a location; the
  label and approximate coordinates remain visible to the server operator.
- `appearance_prefs`: at most one row per user, deleted with the account.
  `time_preference` is `auto`, `day` or `night`; an absent row means `auto`.
  This preference is independent of weather preferences.
- `sessions`: hashed token, user, expiry, last seen.
- `invites`: hashed token, creator, expiry, used-by.
- `instance_settings`: signup mode, default quotas. Environment variables supply
  first-start defaults.
- `instance_secrets`: the instance's own credentials, encrypted with
  `SECRETS_KEY` (ADR-0128). One row per named object (`connected_accounts`: the
  Spotify app's client id and secret and the public address its sign-in returns
  to). No `user_id`: it belongs to the instance, like `instance_settings`. The
  stored row wins over the environment; the environment is the fallback.
  `updated_by` is the operator account that last wrote it and becomes `NULL` when
  that account is deleted.
- `audit_log`: append-only record of admin actions (actor, action, target,
  time; no content). **Admin content reads through admin routes also write a
  row here.** The row outlives its actor: `actor_id` is nullable and becomes
  `NULL` when the account is deleted, so the action, target and time survive.
  A null `actor_id` is expected, not a bug.
- `worker_heartbeat`: one row per worker with a last-beat time.
- `connections`: a user's connection to an outside provider (Spotify), one row
  per provider account (ADR-0118). The provider's tokens are stored
  **encrypted** with `SECRETS_KEY`, never in the clear. `status` is `connected`
  or `needs_reconnect`. Disconnecting clears the tokens and keeps the row, so a
  source that points at it works again when the same account is connected again.
- `connection_states`: one row per sign-in that has been started: the `state`
  as a hash (never the value), an encrypted PKCE verifier, where to return to,
  an expiry, and a used-at. Single use, and tied to the user who began it.

### Connected accounts (ADR-0118; migration 000000000022)

`connections` and `connection_states` both carry `user_id` with a deletion
cascade, so deleting an account deletes its connections and any sign-in it had
started. `connections` is unique on `(user_id, provider, external_account_id)`
(connecting the same account again reuses the row and its id) and on
`(id, user_id)`, so a later table that points at a connection can pin its owner
with a composite foreign key. Tokens are encrypted before they reach the
repository, and the repository's read paths that do not need them do not select
them. Every query is user-scoped: another user's connection is a 404, and a
sign-in `state` can only be used by the user who began it. Tests assert each.

## 3. Papers

- `profiles`: user, name, `schedule` (days of week plus local time) and its
generated `schedule_schema`, `next_compose_at` (indexed; the worker polls it),
`layout` (current layout JSON) and its generated `layout_schema`, `archived_at`,
`composer` — which engine composes this paper: `legacy` (the layout engine) or
`curated` (the magazine engine, ADR-0088/ADR-0089). The default stays `legacy` until
the cut-over.
- `profile_sources`: profile, source, **alias**, priority (1 to 5), muted flag.
  Layouts reference *aliases*, never source IDs, which makes shared JSON
  portable.

## 4. Sources and the pool

- `sources`: user, plugin ID, name, `config` JSON, encrypted secrets, tags,
  enabled flag, optional `schedule_override`, `archived_at` (**soft delete**, so
  history never loses its source), `config_hash`, `allow_external_processing`
  (default false), `catalog_ref` (nullable). The unique index on
  `(user_id, plugin_id, config_hash)` is **total**, not filtered by
  `archived_at`: one row per config, ever, so refollow un-archives the existing
  row instead of guessing between archived duplicates.
- `source_state`: worker-owned fetch bookkeeping, 1:1 with `sources`: `health`,
  `consecutive_failures`, `next_fetch_at`, and the plugin's opaque `state`.
  It carries **no `user_id`** (see Invariants).
- `source_runs`: one row per ingest (see `docs/plugins.md`).
- `recipes`: user, name, recipe JSON. A saved recipe is data, not code; it is
  the install input for the `web_recipe` plugin. Unique on `(user_id, name)`;
  every read is scoped, so another user's recipe is a 404 (ADR-0069).
- `items`: stable identity, unique on `(source_id, external_id)`.
- `item_versions`: **append-only**. Type, schema version, title, URL, publish
  time, payload, `length_hint`, content hash, fetch time. A changed hash adds a
  version and never updates a row. A paywalled item type's payload carries its
  classification under `paywall` (docs/plugins.md §3.2). A version's payload also
  carries each picture's measured facts (`picture_facts`, ADR-0094): a picture
  that states a subject, and a cut-out offer whose `url` is a reference to a stored
  plate (`/cutouts/<digest>.webp`) and whose `holds_px` is the print width that
  plate's edge holds. The bytes live in the disposable derived cache, never in the
  row (docs/picture-facts.md §8).

## 5. Editions

- `editions`: profile, sequential `number`, local date, compose time, trigger
  (`schedule`, `manual`, `catchup`), status (`ready` | `partial`), **frozen
  layout**, **frozen source snapshot** (aliases, plugin, settings without
  secrets, and each source's health and failure reason at compose time, plus
  `paywall: {printable, refused_paid, refused_unverified}` for a source whose
  items carry a paywall claim — the gate's tally over the items it loaded, an
  audit fact about the store; the preview's reader-facing count is scoped to a
  section and rides on that section's fill reading, docs/adr/0070),
  composer version, the cut counters, and — since schema 3 — the page the
  edition was composed onto: `page_count`, `geometry` (page size and margins),
  `type_spec`, and `layout_schema` (2 or 3).

  A curated edition fills them differently, and says so rather than pretending: its
  `frozen_layout` is the **style** it was cut on (name, version, frames) with no
  `schema` key, so `layout_schema` is NULL — it has no layout. `composer_version` is
  `curated/<schema>` (today `curated/1`), `composer_plan` holds the edition's editorial
  plan and the critic's per-frame summary, and the pages themselves are in
  `edition_page_plans`. `geometry` and `type_spec` stay empty objects.
  `edition_items` still gets one row per printed item, with **no placement columns**:
  `item_reads` and the article reader join it, and a row without a page is not a
  placement (ADR-0089 §5).
- `edition_items`: placements in this edition, **one row per placement**. Schema
  3 made the row the page: `page` (`A1`, `B2`), `row` and `col` in the page
  grid, `col_span` and `row_span`, `block_key`, `role` (`main`, `filler`,
  `pull_quote`), `part`/`parts` for a split, the jump pointers
  (`continues_on_page`, `continued_from_page`) and the measured `lines`.

  A story that runs out of room is one item on several rows, one per page it
  reaches, each carrying its own `part`, its own block range (`block_start` to
  `block_end`, inclusive, indexing the item's body blocks) and the pointers to
  its neighbours. A part must name its text: a row that cannot say which blocks
  it prints would force the renderer to re-split the story, which would unfreeze
  the edition. A jump target is a *page*, not a row id: the composer chose that
  page and the printed line says so, so no self-reference can dangle.

  Uniqueness follows from that. A row with no `part` is a whole placement and
  appears once per edition; a row with a `part` appears once per part. Postgres
  expresses this as two partial unique indexes, because a single nullable key
  would let unplaced rows repeat — SQL treats NULLs as distinct.

  **A row is one line of type.** The page grid is 12 columns wide and its rows
  are the leading, so `row_span` and `lines` are the same measurement and the
  composer, the database and the renderer cannot disagree about height.

  The placement columns are **all-or-nothing** (`CHECK`): either the cell, the
  block and the role are present, or the row is a schema-2 row that predates
  pagination. Old editions keep rendering, and no row can be half-placed.

  The item-version FK is **`ON DELETE RESTRICT`**, so retention cannot purge
  anything an edition shows. `user_id` is carried for scoped deletion.
- `edition_page_plans`: a curated edition's frozen page plan, **one row per frame**
  (`a4`, `phone`). `page_plan` is the plan contract's own JSON, `schema_version` the
  number beside it, and `(edition_id, frame_id)` the primary key — so a plan is written
  once with the edition and never replaced. It lives in its own table because a plan is
  16 to 139 kB measured on the seven mockup editions, and a second frame is then a row,
  not a migration. The row dies with its edition and every read is scoped by `user_id`
  (ADR-0089 §3).
- `edition_cuts`: *cut* decisions: edition, section, item version, source,
  **title and URL snapshots**, structured reasons. The item-version FK is
  `ON DELETE SET NULL`, so a "why was this cut?" record survives pruning
  without pinning the pool.

  **Cut rows are written sparingly.** Only exclusions a reader can act on are
  itemised: `cut_cap` (with `params.source` of `"section"`, `"module"`,
  `"ceiling"`, or `"dangling_pointer"`), `cut_claimed_by_section`, and
  `duplicate_of`. Items that were merely out of the section's window
  (`cut_window`) or already shown (`cut_seen`) are **counted on the edition**
  instead (`editions.cut_window_count`, `editions.cut_seen_count`). Writing a
  row for each would re-record the entire pool on every compose: with a 7-day
  window and a daily edition, an item is out-of-window roughly six times before
  it ages out. The counters also keep the "Left out" page readable, because it
  lists decisions rather than a flood of automatic noise.

**Reasons** are one versioned JSON shape
`{kind: rule|cap|window|seen|decision_model, code, params}`. A `decision_model`
reason carries question, answer, probability, confidence, provider and model,
so a future ranker needs no schema change.

## 6. Seen-once

- `profile_item_seen`: profile, item, first edition, time, and the item's
  **canonical URL** and the transform version that produced it
  (`canonical_url_version`). Keyed per *item*, not per version, so a silently
  edited article does not reappear. A section may opt out (`repeat: true`).
- A row means **"shown in a stored edition"**, not "read".
- The **window clock** is `coalesce(published_at, items.created_at)`. Never the
  fetch time: versions are pruned and re-fetched, so a fetch-based clock would
  make an old, undated item look new after every prune. Item identity is
  permanent, so it is the safe fallback.
- The stored `canonical_url` makes the seen check independent of
  `item_versions`. Duplicate detection compares it across sources, which is how
  the same article arriving from a site feed and an aggregator is shown once.

## 7. Instance-level

- `plugins`: written by the worker at startup (ID, version, manifest, load
  status, error).
- `jobs`: kind, payload, state, `run_at`, attempts, lock owner and time, last
  error, **dedupe key** (so ticks never double-enqueue). Kinds:
  `ingest_source`, `compose_profile`, `retention`, `delete_account`.
- The **catalog** of starter sources ships as versioned files in the repo
  (`docs/onboarding.md`), with no table in the MVP.

## 8. Invariants

- Editions and `item_versions` are never updated. The only deletions are
  retention and explicit user deletion. **One documented exception:** retention
  may null a pointer it no longer holds, on the three `SET NULL` edges
  (`edition_cuts.item_version_id`, `edition_cuts.source_id`,
  `profile_item_seen.first_edition_id`). Those are the only allowed updates to
  an otherwise frozen edition.
- **Roles are editorial, in a closed set.** `role` is `main`, `filler` or
  `pull_quote`, and the set is enforced by a `CHECK`. A role says why the piece
  is on the page, not what shape it draws: the engine picks the shape from what
  arrived (ADR-0013).
- **Page budgets are minimums.** A section's declared page count is the floor it
  gets; the composer may append at most one continuation page per section per
  edition, and only when a jump needs it. Declared pages are never removed or
  reordered, so a reader's mental map survives. The last section may declare
  `pages: "dynamic"`, meaning as many pages as its content needs. This is a
  composition-time invariant, not a database one.
- **Windows live in the frozen layout, not on the edition.** Selection windows
  are per section and may differ, so they are read from `frozen_layout`. The
  edition row stores `local_date` and `composed_at` and nothing else about time
  coverage.
- Every repository query takes a `user_id` scope. There are no unscoped reads,
  and tests assert this. Every tenant-owned table carries `user_id`, and
  **composite foreign keys** to `(parent_id, user_id)` make a cross-tenant link
  impossible rather than merely untested: linking one user's paper to another's
  source is a foreign-key violation. Account deletion is one scoped
  `DELETE ... WHERE user_id = $1` per table with a "zero rows left"
  post-condition.
  - The three retention edges (`edition_cuts.item_version_id`,
    `edition_cuts.source_id`, `profile_item_seen.first_edition_id`) are
    composite too, using `ON DELETE SET NULL (column_list)` (PostgreSQL 15+).
    The null only touches the pointer, so `user_id` survives. There is no
    longer a single-column exception (ADR-0005 supersedes ADR-0003).
  - **`source_state` is the one table without `user_id`.** It is worker-owned,
    reached only through its `source_id`, and account deletion cascades to it
    from `sources`. This is deliberate, not an omission (ADR-0005).
  - `invites` is instance-level, so it is outside the scoped-delete list. Its
    `created_by` and `used_by` are `ON DELETE SET NULL`; otherwise no account
    that created or redeemed an invite could be deleted. `used_at` remains the
    durable "was used" record after `used_by` is nulled.
- **Sources belong to the user and are shared across that user's papers.** A
  source is ingested once per user. Nothing is shared between users, so one
  user's data can never appear in another's paper. Cost: two users following
  the same feed fetch it twice, mitigated by the shared fetch cache.
  `config_hash` allows a future shared ingestion layer for public sources.
- **Worker fetch state is separate from configuration.** `sources` holds what
  the user owns; `source_state` (1:1, worker-owned) holds `health`,
  `consecutive_failures`, `next_fetch_at` and the plugin's opaque `state`. A
  fetch updates only the narrow row, so it does not rewrite the wide config row
  or make `sources.updated_at` mean two different things.
  `consecutive_failures` is authoritative; `health` is derived for display.
- **Retention** (defaults configurable): prune cut records after six months
  (`cut_retention_days = 180`), and prune `item_versions` that no edition
  references. A cut record for an article the reader **saved** is kept while the
  save exists: the reader's own library is their record, and "why this story was
  not in the paper that day" belongs to it. **Item identity rows and
  `profile_item_seen` rows are kept**, so a feed that re-emits an old article
  cannot make it look new. Included items live as long as their edition.
  - **A version that is the latest for its item is never pruned.** The composer
    may be about to reference it, so pruning it would produce a foreign-key
    failure rather than a smaller database.
  - The **prune floor** sits above the longest permitted window plus a margin,
    for the same reason.
  - A compose that loses the race anyway (a `23503` foreign-key violation)
    retries once before failing, so retention and composition do not deadlock
    against each other.
  - **Every append-only table has a stated policy.** The registry in
    `backend/app/core/retention.py` covers the tables that pin `item_versions`.
    The retention job also owns the tables that pin nothing and would otherwise
    grow forever:

    | Table | Policy |
    | --- | --- |
    | `item_versions` | prune when no edition references it; never the latest version |
    | `edition_cuts` | prune rows older than the retention window (default 180 days); keep a row whose item the reader saved |
    | `jobs` | prune terminal rows (`succeeded`, `dead`) older than the dedupe window |
    | `source_runs` | prune older runs; keep the most recent run per source |
    | `worker_heartbeat` | delete rows whose `last_beat_at` is older than a few intervals |
    | `audit_log` | keep (append-only, small); archive by date only if it grows |
    | `invites` | delete expired **unused** rows; used rows are kept as the "who joined via which invite" record |
    | `profile_item_seen` | keep by default; prune is opt-in insurance (below) |
    | `item_reads` | keep while its edition exists; no prune. One row per piece of one edition the reader touched (open, depth, pass, dismiss): a dozen interactions a day is ~4k rows a year, and depth adds 2 bytes to each. It pins `item_versions` nowhere, so the registry does not carry it, and account deletion removes it with the edition (ADR-0096 §1, amendment 1 §3.4) |
    | `edition_page_plans` | keep while its edition exists; no prune. It is the edition's own drawing, and its `refs` is the memory's page index (ADR-0096 §1) |
    | `sessions` | delete expired or revoked rows |
    | `connection_states` | delete used or expired rows; a user's own are also swept when they start another sign-in |
  - **The `profile_item_seen` prune is insurance, off by default.** The seen
    check runs *after* the window filter, so a seen row whose item is older than
    the longest permitted window plus a margin cannot change a compose outcome.
    Setting a `seen_retention_days` value enables the prune. The default keeps
    every row: at self-host scale the table stays small, and losing a row can
    make a re-emitted article appear once more. A row-count metric surfaces
    growth before it matters.
- **Derived values carry their version.** `profiles.schedule_schema` and
  `profiles.layout_schema` are generated columns; `item_versions` carries
  `content_hash_version` and, with `profile_item_seen`, `canonical_url_version`.
  A change to a normalization or hashing rule is then a backfill with a known
  scope, not a guess. `updated_at` is maintained by a `set_updated_at()` trigger
  on the six mutable tables, so it cannot drift when a repository forgets it.
- Deleting an account is an explicit job that removes editions before pool rows,
  because of the `RESTRICT` rule.
- Known limitation: media is stored as URLs, so old editions' images can break
  (see `docs/ARCHITECTURE.md`, Open items).

## 9. Reading marks and the notebook

This section post-dates the numbered sections above. It records what exists
today and what is only designed, and it says which is which.

### 9.1 Marks (built)

`item_highlights` is the only annotation table. A mark belongs to one reader
and anchors on one version of one item (ADR-0014, ADR-0010).

- **Anchored on a block and a range, never a document offset.** Body text is a
  list of typed blocks (ADR-0010), and a split story prints a range of them
  (ADR-0013 §11), so a document offset would shift when a part boundary moved.
  Offsets count UTF-16 code units, as in JavaScript string lengths and slices;
  the start is inclusive and the end is exclusive. They address the text of the
  rendered block, which must remain aligned with the text used to draw its marks.
  A consumer in another language must not treat these offsets as Unicode code
  points or bytes: a character outside the basic multilingual plane takes two
  UTF-16 code units.
- **The quote travels with the mark.** `quote` is stored, so a re-render of the
  article cannot lose the words the reader pointed at.
- **A comment is a mark that carries words.** There is no comments table:
  `note IS NULL` is a bare highlight, `note` is the comment. A blank or
  whitespace-only `note` is refused at the edge with a 422, because silence is a
  bare highlight and the reader says so with `NULL`. A stored note is trimmed.
- **Colour is a closed set** — `amber`, `sky`, `rose`, `sage`, enforced by a
  `CHECK` and by the wire schema. A colour outside it has no stylesheet.
- **A range is the identity.** Marking the same range twice returns the mark
  that already exists (200, not a second row), so a selection that fires twice
  is not an error. A second *comment* on that range joins the first, separated
  by a blank line; the same words are never appended twice.
- **Scoped by `user_id` everywhere.** Another reader's mark is 404, not 403.
  Listing or creating marks also verifies ownership of the target item version;
  a foreign or missing version is 404, never a new cross-owner annotation.
- **Retention does not prune a marked version** (`RETENTION_REGISTRY`), so a
  reader's margin cannot silently lose its anchors.

### 9.2 The notebook (schema, API and product UI built)

The notebook — long-form notes, their properties, and the material kept for
them — has its tables as of migration `000000000012`, a repository and service
layer (`app/repositories/notes.py`, `app/services/notes.py`), and routes under
`/v1/notes`: notes, and keeping or releasing a mark and a source. The product
`/notes` UI uses server-loaded notes and an optimistic API queue, not the
study's browser-local content store. The study's design is reused in that
surface. The prototype vault writer remains separate: it is not an authenticated
local-vault connector or two-way sync. That work is deferred in TASK-DK0062.
ADR-0025 (accepted) decides the identity rule below.

Shape (docs/schema.md §3.6):

| Table | Holds | Key |
| --- | --- | --- |
| `notes` | `user_id`, title, body, properties, timestamps | `id` (UUID), unique `(user_id, title)` |
| `note_marks` | which mark a note keeps, and its order | `(note_id, highlight_id)` |
| `note_sources` | which attached source a note works from | `(note_id, item_id)` |
| `note_aside_marks` | which comment a note set aside (ADR-0030) | `(note_id, highlight_id)` |

- **A note is identified by its `id`, never its title.** The title is a label a
  reader may change. Wiki links resolve by id and render as the current title,
  so a rename rewrites the display without breaking the link. Duplicate titles
  are a display problem, resolved by showing more of the note, not by moving
  links.
- **Kept references belong to the note, not to the source.** Removing an
  attached source hides only its unkept browsing material. What the reader kept
  survives, with its quote and its source link, because the kept row is the
  note's own.
- **Set-aside is its own judgment** (ADR-0030). `note_aside_marks` sinks a shared
  comment out of one note's list. It is a link row, independent of a pin: a
  comment can be set aside without being pinned, so the two never share a row.
- **Deleting a mark cleans up its relationships.** A deleted highlight must not
  leave a dangling kept row in any note. The study proved this the hard way:
  undo that restores a mark under a new id loses every pin that pointed at the
  old one.
- **A comment cannot be empty** here either — the same rule as §9.1, expressed
  once in the domain and enforced at the edge.
- **Version provenance stays explicit** (ADR-0027). A kept mark names its exact
  immutable item version. An attached source names an item, not a historical
  version, and source inspection labels its latest saved version accordingly.
  Missing marked content is an error, never a title/URL/latest-version fallback.
- **A note's kept rows are links, not copies.** `note_marks` and `note_sources`
  use composite foreign keys to `(notes.id, notes.user_id)`, and to
  `(item_highlights.id, item_highlights.user_id)` and `(items.id, items.user_id)`
  for their targets. Linking another reader's note, mark or item is therefore a
  foreign-key violation, not merely an untested path, and the repository turns
  that violation into the same 404 as a missing row — so another reader's
  material cannot be kept, or probed for.

### 9.3 Notebook appearance (ADR-0026; migration 000000000013)

`notebook_prefs` has one row per authenticated `user_id`, with deletion cascade.
It stores theme, accent, writing font, integer text size (15–25px), page width,
list density and source editor mode. Closed sets and the size bounds are checked
in both the wire schema and database. Extra fields, including device geometry,
are rejected. Each repository query is user-scoped.

`GET /v1/notebook/prefs` returns `{user_id, saved, preferences}`. An absent row
returns defaults with `saved: false` without writing anything. A failed load is
not an absent row. `PUT` accepts the complete seven-field record; an atomic
`only_if_unset=true` write preserves an existing row, including a concurrent
initializer's winner. Normal appearance edits are last-accepted-write across
devices; an in-page queue serializes writes and coalesces newer edits.

Local pane visibility and margin width are stored under an account-specific
device key. A server preference load wins over any local appearance. The old
unscoped key cannot prove ownership: the UI offers explicit appearance import
only for an account without a saved row, never automatically. Resetting
appearance does not reopen or resize panes. Clearing browser storage loses only
device layout; account preferences survive while the database record survives.
