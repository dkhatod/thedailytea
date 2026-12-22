---
governs: backend/migrations/versions/ backend/app/repositories/
verified: 2026-12-21
---

# Data model

**TL;DR:** what the database promises, in prose: identity, sources, editions and the tables behind them.

> **The legacy composer is deleted** (ADR-0088 amendment 38, 16 Dec 2026): migration 0043 drops
> its columns and deletes every stored edition not produced by the current curated composer. The
> curated engine is the one composition path; see [the composition engine](composition-engine.md).
> Retention in §8 is policy, not a running job.

> Source of truth for: invariants, relationships in prose, retention rules.
> The concrete DDL and the ER diagram live in `docs/schema.md`.
> End-to-end interaction sequences live in `docs/user-flows.md`.

UUID primary keys, `timestamptz` in UTC. Every press decision reads one injected
UTC instant from `app.services.clock`; `editions.local_date` is the paper-local
calendar date of the intended schedule slot (schedule/catch-up) or of the compose
instant (manual), never a browser or UTC date. A malformed stored paper zone is
typed unavailable, never silently UTC.

For proposed changes rather than current guarantees, see the [target architecture](postgres-architecture.md) and [implementation brief](postgres-implementation-brief.md).

## What a paper can prove

Use this distinction when designing [Atlas](product-architecture.md#remembering-and-making). It is a limit on historical claims, not a migration proposal.

| Question | Evidence to use | What it cannot establish |
|---|---|---|
| Does this paper follow the source now? | The reader’s source and its link to this profile (§4) | When another paper followed it, or which works qualified last month |
| Was this version printed here? | Membership in this paper’s dated edition and the referenced version (§5) | That it was read, or that unprinted work never arrived |
| What did the reader clip? | The highlight and its pinned version (§9) | That the reader kept it from every paper that printed it |
| Would the work have qualified then? | Dated evidence of the paper’s coverage and the work at that time | Today’s link and an account-wide ingestion timestamp are insufficient |

**Missing history is unknown, not zero.** A reader follows a critic in June. A May edition contains a guest essay by that critic. Show the May appearance. Do not draw a May follow, infer a month of missed reviews or erase the appearance when the reader unfollows in July. If a date range has only partial evidence, identify the gap rather than drawing a trend through it.

A frozen source snapshot can establish what was recorded at composition. It is not a continuous subscription history or a list of everything eligible between editions. There is no general paper-level receipt history today. Before choosing storage, compare recording qualification at intake with replaying historical coverage. Try an unprinted work, a corrected version, two overlapping scopes and an unlink followed by a new follow. Define what one record means, how it checks ownership, which evidence survives deletion, and when it expires. Backfill only facts supported by dated evidence. A retention rule for a clipping does not justify retaining the entire pool.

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
`archived_at`. The legacy `layout` (+ generated `layout_schema`) and `composer`
(+ its CHECK) columns were dropped by migration 0043 (ADR-0088 am.38): every
paper composes on the curated engine, which reads no per-paper engine flag.
- `profile_desks`: one row per paper and desk. `room`, `hidden` and `position` describe the section, not any one source. A section can contain many sources.
- `profile_sources`: profile, source, **alias**, priority (1 to 5), muted flag,
  `desk`, `treatment`. This row is the **per-paper link**: alias, priority,
  mute, desk and treatment are stated on it, so the same source can be
  featured in one paper and listed in another (ADR-0092 amendment). Layouts
  reference *aliases*, never source IDs, which makes shared JSON portable.
  Removing a link affects only that paper. Archiving a source (below) is a
  different, account-wide act: it sets `sources.archived_at` and leaves link
  rows in place, so re-following the source un-archives the row and dormant
  links become live again. Whether that resurrection is intended per paper
  is unresolved; do not rely on it as a per-paper removal.

## 4. Sources and the pool

- `sources.stated_name` and the reader’s `display_alias` belong to the account source. Do not confuse a display name with the paper-local `profile_sources.alias` or a verified creator identity.
- `sources`: user, plugin ID, name, `config` JSON, encrypted secrets, tags,
  enabled flag, optional `schedule_override`, `archived_at` (**soft delete**, so
  history never loses its source), `config_hash`, `allow_external_processing`
  (default false), `catalog_ref` (nullable). The unique index on
  `(user_id, plugin_id, config_hash)` is **total**, not filtered by
  `archived_at`: one row per config, ever, so refollow un-archives the existing
  row instead of guessing between archived duplicates. The follow's
  lifecycle (`created` / `restored`) is derived from that winning write
  under a row lock, never a preflight read, and the write returns the
  row's `updated_at` (bumped on every follow): shared fetch health in
  `source_state` is reset **only on genuine restoration** — reusing an
  active source for a second paper is a health no-op, because that health
  belongs to every paper already following it. A first-fetch check may
  archive the source only while its token still matches
  (`archive_if_unchanged`); a check started before a remove+refollow
  cannot archive the restored row.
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
  version and never updates a row. The allowlist and its hash version live in
  docs/plugins.md §3.5. A paywalled item type's payload carries its
  classification under `paywall` (docs/plugins.md §3.2). A version's payload also
  carries each picture's measured facts (`picture_facts`, ADR-0094): a picture
  that states a subject, and a cut-out offer whose `url` is a reference to a stored
  plate (`/cutouts/<digest>.webp`) and whose `holds_px` is the print width that
  plate's edge holds. The bytes live in the disposable derived cache, never in the
  row (docs/picture-facts.md §8).
- `item_versions.revision`: per-item observation order (1..n, unique on
  `(item_id, revision)`), assigned under the item-row lock at store time.
  **Latest means highest revision everywhere** — never `fetched_at` (ties
  within a batch) or uuid order. `source_run_id` names the run that
  delivered the version. The store is fenced by job attempt: a stale
  attempt (reaped and reclaimed) inserts nothing, and two concurrent
  identical batches append one version between them (locked re-read).
  Genuine content reversion (A disclosed, then B, then A again in a fresh
  fetch) still appends — distinguishing that from a redelivery needs a
  plugin-stated delivery key, which does not exist yet.
- `follow_episodes`: membership history the hard-deleted link cannot
  prove. A row opens in the same transaction as a real link insertion and
  closes on unlink (one unlink writer serves the API and onboarding);
  at most one open per `(user_id, profile_id, source_id)`. Archive is
  disablement, not unlinking, and closes nothing. Backfilled from
  current links at their `created_at`; earlier history stays unknown.

## 5. Editions

- `editions`: profile, sequential `number`, local date, compose time, trigger
  (`schedule`, `manual`, `catchup`), status (`ready` | `partial`), **frozen
  layout**, **frozen source snapshot** (aliases, plugin, settings without
  secrets, and each source's health and failure reason at compose time, plus
  `paywall: {printable, refused_paid, refused_unverified}` for a source whose
  items carry a paywall claim — the gate's tally over the items it loaded, an
  audit fact about the store; the preview's reader-facing count is scoped to a
  section and rides on that section's fill reading, docs/adr/0070),
  composer version, the cut counters, and `page_count`, `geometry`, `type_spec`.

  Every stored edition is a curated one: `frozen_layout` holds the **style** it was
  cut on (name, version, frames; the field keeps its historical name),
  `composer_version` is `curated/<schema>` (today `curated/13`), `composer_plan`
  holds the edition's editorial plan and the critic's per-frame summary, and the
  pages themselves are in `edition_page_plans`. `geometry` and `type_spec` stay
  empty objects. `edition_items` gets one row per printed item, with **no placement
  columns**: `item_reads` and the article reader join it, and a row without a page
  is not a placement (ADR-0089 §5).

- **The press clock and edition calendar.** One `Clock` port
  (`backend/app/services/clock.py`) supplies the captured UTC instant per API
  request, worker tick and transaction; `create_app(clock=...)` and
  `work_tick(now=...)` are the only test seams and production reads no clock
  header, query, cookie or body. Both `editions` and `item_versions` remain
  append-only; the API exposes stored `EditionSummary.local_date` and
  `EditionDetailResponse.local_date`, and paper read shapes carry the schedule
  snapshot `timezone`, observation `as_of` and paper-local `today`
  (`PaperOut`), with `PaperStatusOut.as_of` under the same captured instant.
  `GET /v1/profiles/{id}/home` returns paper, latest edition, bounded stored-date
  counts and status at one `as_of` (`HomeObservationResponse`). Scheduled and
  catch-up editions use the intended slot's paper-local day; manual editions use
  the paper-local compose day, while `composed_at` and `trigger` stay the real
  print facts. Retry with the same publication key returns the prior edition
  unchanged.
- **Scheduler policy and zone edits.** `app.core.scheduler_policy` owns the
  configurable lead (default 15 minutes), grace floor (default 5 minutes; grace is
  `max(lead, floor)`), exact on-time boundary and strict-after next slot: one
  ingest+compose pair per slot, one catch-up across downtime, no backfill, and a
  manual compose never moves `next_compose_at`. An account timezone change updates
  future paper schedule snapshots and next slots in one transaction: published
  editions stand, claimed/running scheduled pairs finish pinned to their old slot
  and captured zone, wholly pending future scheduled pairs are superseded whole,
  manual jobs are untouched, and an unprovable pair refuses the edit with typed
  `pending_job_conflict` (409).
- **Only the current curated edition is readable; the rest are deleted.** Migration
  0043 (ADR-0088 am.38) deletes every stored edition whose `composer_version` is
  not `curated/<SCHEMA_VERSION>` — legacy rows and older curated ones alike — with
  their `edition_page_plans`, `edition_items` and `edition_cuts` rows; `item_versions`
  stay (source content). The API answers a plain 404 for any stored edition the
  current reader cannot render, never a second error contract. The legacy
  `layout_schema` and `composer_reasons` columns were dropped; `frozen_layout`,
  `composer_plan` and `composer_version` stay because the curated composer owns them.
- **Legacy placements only.** `edition_items` has one row per placement in this model. Schema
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
- **Publication is a single INSERT.** Counters and layout geometry ride
  the edition insert itself; nothing UPDATEs an `editions` row after
  inserting it (§8's append-only rule holds literally, trigger-none
  included in tests).
- `publication_requests`: one row per publication *act*, keyed by
  `(user_id, profile_id, request_key)` and bound to its edition in the
  same transaction. The worker passes `job:<id>`, stable across a
  crash-and-reap rerun of the same job, so a retry after commit returns
  the prior edition and writes nothing. A distinct act (a new job) is a
  new key and publishes normally.
- `qualifications` + `qualification_matches` (stage 1): one decision per
  (paper, exact version, evidence fingerprint) for every version an
  edition printed or cut, with the row's structured reasons as matches.
  The fingerprint (`evidence_key`) hashes the layout and per-source
  priority at plan time, so changing only paper B's instructions mints
  B's new decision while A's stands; as-of reads answer matched-then
  vs matched-now (`repositories/qualifications.py`). Composite FKs prove
  version→item→source and match→decision: a wrong-parent decision cannot
  be recorded. Pool items neither printed nor cut have no decision row
  yet, and overlapping-rule precedence is deliberately unsettled.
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
  error, **dedupe key** (so ticks never double-enqueue). Kinds the worker
  dispatches today: `ingest`, `compose` (`backend/app/worker.py`, `_job`).
  `retention` and `delete_account` are designed kind names only; the worker
  rejects any other kind as unknown, so neither job runs today (§8).
- The **catalog** of starter sources ships as versioned files in the repo
  (`docs/onboarding.md`), with no table in the MVP.

## 8. Invariants

- Editions and `item_versions` are never updated. The only deletions are
  retention and explicit user deletion (both designed, not yet jobs — see the
  Retention bullet below). **One documented exception:** retention
  may null a pointer it no longer holds, on the three `SET NULL` edges
  (`edition_cuts.item_version_id`, `edition_cuts.source_id`,
  `profile_item_seen.first_edition_id`). Those are the only allowed updates to
  an otherwise frozen edition.
- **Latest version means highest `revision`.** Timestamps tie within a
  batch and uuids are random; revision is the only version order, assigned
  under the item lock so concurrent stores cannot fork it. The superseded
  fetched-at index was dropped (migration 0040).
- **Membership transitions are atomic with their history.** Link/unlink
  and follow-episode open/close commit together under the paper lock;
  a half-applied transition cannot exist.
- **Ingest stores are fenced by job attempt.** A reaped-and-reclaimed
  attempt stores nothing (`jobs` state/locked_by/attempts checked at
  store time), so a delayed duplicate cannot become current.
- **Read-state writes are generation-fenced, per scope.** `read_clearings`
  holds a generation for the reader-wide scope (`user`) and one per paper
  (`paper:<profile_id>`); every forget bumps its scope in its own
  transaction. Edition detail carries both; act writes presenting either
  stale are dropped, so cleared reading cannot be recreated by in-flight
  writes — and a per-paper forget no longer fences other papers' acts.
  Writes presenting no generation are accepted unfenced (older clients),
  by explicit exception.
- **Job dedupe keys include the reader** (`kind:user:profile:slot`):
  an active-job collision across readers is impossible by construction,
  not merely improbable by uuid.
- **Legacy placement roles.** `role` is `main`, `filler` or
  `pull_quote`, and the set is enforced by a `CHECK`. A role says why the piece
  is on the page, not what shape it draws: the engine picks the shape from what
  arrived (ADR-0013).
- **Legacy page budgets are minimums.** A section's declared page count is the floor it
  gets; the composer may append at most one continuation page per section per
  edition, and only when a jump needs it. Declared pages are never removed or
  reordered, so a reader's mental map survives. The last section may declare
  `pages: "dynamic"`, meaning as many pages as its content needs. This is a
  composition-time invariant, not a database one.
- **Legacy windows live in the frozen layout.** Selection windows
  are per section and may differ, so they are read from `frozen_layout`. The
  edition row stores `local_date` and `composed_at` and nothing else about time
  coverage.
- Scope reader queries by `user_id`. Check where ownership is enforced.
  The composite foreign keys on `profile_sources` reject a link between
  different users. In contrast, `item_highlights.item_version_id` references
  the version ID alone. The [highlights repository](../backend/app/repositories/highlights.py)
  checks ownership before writing. A foreign key alone would not protect that path.
  - The three retention edges (`edition_cuts.item_version_id`,
    `edition_cuts.source_id`, `profile_item_seen.first_edition_id`) are
    composite too, using `ON DELETE SET NULL (column_list)` (PostgreSQL 15+).
    The null only touches the pointer, so `user_id` survives. There is no
    longer a single-column exception (ADR-0005 supersedes ADR-0003).
  - **`source_state` inherits ownership through its source.** It is worker-owned,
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
  **Designed policy — the retention job is not written.** There is no
  retention service and no dispatched retention job kind; the setting
  `cut_retention_days` exists with no consumer. What exists today is the
  registry in `backend/app/core/retention.py`, which guards the foreign-key
  edges a future pruner must respect. Every prune rule below, including the
  policy table, states intent for that future job, not current behaviour:
  today nothing is pruned by a job. "Saved" here also needs a definition
  before implementation: the only built save is a highlight (ADR-0014), and
  no code joins cut records to highlights.
  - **A version that is the latest for its item is never pruned.** The composer
    may be about to reference it, so pruning it would produce a foreign-key
    failure rather than a smaller database.
  - The **prune floor** sits above the longest permitted window plus a margin,
    for the same reason.
  - A retry on a foreign-key race is a design option, not a worker guarantee.
  - **Every append-only table has a stated policy.** The registry in
    `backend/app/core/retention.py` covers the tables that pin `item_versions`.
    The retention job also owns the tables that pin nothing and would otherwise
    grow forever:

    | Table | Policy |
    | --- | --- |
    | `item_versions` | prune when no edition references it; never the latest version |
    | `edition_cuts` | prune rows older than the retention window (default 180 days); keep a row whose item the reader saved ("saved" undefined in code — see above) |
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
    No seen-row prune setting exists today. Removing a row can make a re-emitted article appear again.
- **Derived values carry their version.** `profiles.schedule_schema` is a
  generated column; `item_versions` carries
  `content_hash_version` and, with `profile_item_seen`, `canonical_url_version`.
  A change to a normalization or hashing rule is then a backfill with a known
  scope, not a guess. Check each table’s migration for a `set_updated_at()` trigger. Where it is absent, the writer must advance `updated_at` itself, as it does for highlights.
- **Planned account deletion:** remove editions before pool rows because of
  `RESTRICT`. The worker does not dispatch this job (§7).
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
- **Capture verifies the bytes it promises.** The range must fall inside
  its block's rendered text (offsets are UTF-16 code units, §9.1 above)
  and `quote` must equal that slice, or the mark is refused 422
  (`highlight_range`); blocks with no extractable text keep the client's
  quote. A claimed `edition_id` origin must have actually printed that
  version (`highlight_origin` 422 otherwise); absent origin stays NULL —
  unattributed is a fact, never a guess from today's state.
- **Origin is snapshotted at capture.** `origin_title`, `origin_url` and
  `origin_source_name` copy the version's naming when the mark is made,
  and kept marks read those first (`COALESCE` over the live join), so a
  kept excerpt still names where it came from after the version row is
  gone. A kept *source* (`note_sources`) likewise cites the exact
  `item_version_id` it cited when kept — never the latest fetch.
- **A marked version is not prunable by design** (`RETENTION_REGISTRY` lists
  `item_highlights` among the tables pinning a version), so a reader's margin
  cannot silently lose its anchors once the retention job exists. No such
  job runs today (§8); the registry is the guard a future pruner must obey.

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
  "Latest saved version" means the newest stored version at read time; it does
  not mean a version the reader bookmarked. Missing marked content is an
  error, never a title/URL/latest-version fallback.
- **A note's kept rows are links, not copies of the work.** The passage text
  itself is copied onto the highlight row (§9.1), and deleting that highlight
  cascades its pins away, so a kept passage survives exactly as long as its
  highlight row. `note_marks` and `note_sources`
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
