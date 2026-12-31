---
governs: backend/migrations/versions/ backend/app/repositories/ backend/app/models/
verified: 2026-12-30
---

# Data model

What the clean 43-table baseline promises, in prose: reader-owned papers and sources, append-only publication records, reading and Notebook material, retention and erase order. The concrete catalog is in [schema](schema.md); interaction sequences live in [user flows](user-flows.md). `schema.md` is generated from a database at the single baseline revision (`0001_baseline`); the Core metadata catalog in `backend/app/models/` is the runtime model.

UUID primary keys, `timestamptz` in UTC. Every press decision reads one injected UTC instant from `app.services.clock`; `editions.local_date` is the paper-local calendar date of the intended schedule slot (schedule/catch-up) or of the compose instant (manual), never a browser or UTC date. A malformed stored paper zone is typed unavailable, never silently UTC.

## What a paper can prove

Use this distinction when designing [Atlas](product.md#product-model). It is a limit on historical claims, not a migration proposal.

| Question | Evidence to use | What it cannot establish |
|---|---|---|
| Does this paper follow the source now? | The reader's source and its `paper_sources` link (§3) | When another paper followed it, or which works qualified last month |
| Was this version printed here? | Membership in this paper's dated edition and the referenced version (§5) | That it was read, or that unprinted work never arrived |
| What did the reader clip? | The highlight and its pinned version (§7) | That the reader kept it from every paper that printed it |
| Would the work have qualified then? | Dated qualification evidence for the paper and the work at that time | Today's link and an account-wide ingestion timestamp are insufficient |

**Missing history is unknown, not zero.** A frozen source snapshot records what
was known at composition; it is not a continuous subscription timeline. A
retention rule for a clipping does not justify retaining the entire pool.

## 1. Entity sketch

``` text
users ─┬─ sessions
       ├─ papers ─┬─ paper_sources ──► sources ─┬─ source_state
       │          ├─ paper_sections            ├─ source_runs
       │          ├─ paper_source_routes ──► paper_sources
       │          ├─ paper_section_graphs
       │          └─ editions ─┬─ edition_items ──► item_versions (RESTRICT)
       │                       ├─ edition_cuts  ──► item_versions (SET NULL)
       │                       ├─ edition_page_plans
       │                       ├─ edition_pictures
       │                       ├─ edition_plan_wire
       │                       ├─ publication_requests
       │                       └─ qualifications ──► qualification_matches
       ├─ sources ─┬─ items ── item_versions
       │           ├─ connections / connection_states
       │           └─ recipes
       ├─ notes ─┬─ note_marks / note_aside_marks
       │         └─ note_sources ──► item_versions (RESTRICT)
       ├─ item_highlights ──► item_versions (RESTRICT), origin edition (SET NULL)
       ├─ item_reads / read_clearings
       └─ appearance_prefs / weather_prefs / music_follows / reader_prefs / notebook_prefs
jobs, plugins, worker_heartbeat, instance_settings, instance_secrets, auth_throttle
```

Context ownership: accounts 8, papers 5, sources 6, ingest 2, editions 9,
reading 7, plugins 1, platform 5 = **43 tables**. Composition owns no table and
no network.

## 2. Accounts and instance

- `users`: username (unique, lowercase pattern, `admin` reserved), password
  hash, timezone, role (`user` | `admin`), onboarded/disabled instants, and the
  account's `fetch_policy` (default `stealth`; `safe` is the explicit opt-out).
  There is no email column and no email feature.
- `sessions`: hashed token, user, expiry, last seen. Logout deletes rows; there
  is no `revoked_at`.
- `auth_throttle`: fixed-window counters keyed by hashed client/user keys; an
  instance allowlist table with no `user_id`.
- Preferences: `appearance_prefs`, `weather_prefs`, `music_follows`,
  `reader_prefs` and `notebook_prefs` each have one row per user and cascade from
  `users`. `weather_prefs` stores a versioned location in one `F`/`C` unit; it
  stores no observations. `music_follows` stores schema version 1 and an `artists`
  JSONB array keyed by MusicBrainz MBID with name/disambiguation snapshot and
  `added_via`/`added_at` provenance, no provider payload or provider IDs; it is
  exported with preferences, erased by account erase, and injected read-only into
  plugins that declare `consume_follows` ([music follows](music-follows.md)). The
  keep-or-delete policy for follows imported from a future streaming adapter after
  disconnect is Provisional pending owner/legal reading. `reader_prefs` carries an
  `updated_at` trigger.
- `connections` / `connection_states`: per-user encrypted OAuth grants and
  single-use sign-in state. Tokens are encrypted before storage and omitted
  from ordinary reads and exports.
- `instance_settings` and `instance_secrets`: instance-level configuration and
  encrypted credentials. `instance_secrets.updated_by` is the one allowed
  single-column `ON DELETE SET NULL` actor pointer.
- `worker_heartbeat`: liveness rows. `plugins`: the worker-scanned installed
  plugin inventory. Both are instance-level.

## 3. Papers

- `papers`: owner, name, `schedule` JSONB with generated `schedule_schema`,
  `next_compose_at` for the scheduler, `archived_at` (soft delete for a paper),
  timestamps. The owner FK is `RESTRICT`: account erase deletes rows in explicit
  order rather than by accident.
- `paper_sources`: the per-paper link to a source: alias (unique per paper),
  priority 1–5, muted, `section_key`, treatment, timestamps. Source and paper
  are both pinned with composite ownership FKs; deleting a source is
  `RESTRICT` while items or links exist, and deleting a paper cascades its
  links and sections. A new follow seeds an empty `section_key` with the
  source's declarative default section home (unknown falls to More); an
  existing paper's NULL homes are not backfilled.
- `paper_sections`: the per-paper section configuration under the same paper
  lock and composite FK. `room` is less/usual/more, with `hidden`, `position`,
  `name`, `parent_section_key`, optional `cloth`, `custom` (style choice vs
  paper-owned section), `intent` JSONB, `capabilities` JSONB (allowed capability
  tags or NULL), `required_capabilities` JSONB, `priority` (NULL = style default)
  and `cap`. A reader-owned `reader_*` section adds a `name` and a required
  `parent_section_key` whose row must be stated in the same update; a `custom` row
  must state a name, and no row parents itself. The composite self-FK
  `(paper_id, parent_section_key) → paper_sections(paper_id, section_key)` uses
  `ON DELETE SET NULL (parent_section_key) DEFERRABLE INITIALLY DEFERRED`, so
  deleting a parent detaches the child while `paper_id` and `user_id` survive. Absent
  followed-topic `topic-*` choices are preserved for a later refollow but
  `GET /v1/papers/{id}/desks` reports style desks and genuine `reader_*` sections,
  while paper-owned custom sections stay in the sections wire.
- `paper_source_routes`: per-paper source Also/Never relations
  (`relation IN ('also','never')`) to a `section_key`, composite FKs to
  `papers` and `paper_sources` with `ON DELETE CASCADE`. Home stays
  `paper_sources.section_key`; one fact, one owner.
- `paper_section_graphs`: one optional routing graph JSONB object per paper
  (groups and relations over material offers), cascaded by the paper.
- `follow_episodes` is dropped (owner decision B1): follow membership is the
  link row, with no write-only history table. No reader ever consumed it.

## 4. Sources and ingest

- `sources`: owner, plugin ID, name, config JSONB, encrypted secrets, tags,
  enabled, `removed_at` (soft removal), total `config_hash`, stated name and
  reader alias. The unique index on `(user_id, plugin_id, config_hash)` is
  total: refollow clears `removed_at` on the one row. Tags are one column and
  are replaced per source only; there is no bulk tag assignment surface. The dead
  `schedule_override`, `allow_external_processing` and `catalog_ref` fields
  are gone.
- `source_state`: worker fetch bookkeeping, 1:1 with `sources`. It carries
  `user_id` and a composite `(source_id, user_id)` FK, so it is no longer a
  user-data exception. `health`, `consecutive_failures`, `next_fetch_at` and
  opaque `state` live on the narrow row and never rewrite the config row.
- `source_runs`: one ingest attempt per row; `finished_at` is NULL exactly when
  `status = 'running'` and non-NULL otherwise. Each run records the effective
  `fetch_policy` (`safe` | `stealth`, default `stealth`) and structured `policy_reason`.
- `recipes`: per-user saved extraction recipes, unique on `(user_id, name)`.
- `items`: stable identity, unique on `(source_id, external_id)`, owned
  through `(source_id, user_id)` with `RESTRICT` on source deletion.
- `item_versions`: append-only content and observation history. The allowlist
  and its hash version live in [plugins](plugins.md); `content_hash` is the
  32-byte SHA-256 digest of those stable fields and its schema check enforces
  `octet_length(content_hash) = 32`. Latest means highest
  `revision` (never timestamps or uuid order). `source_run_id` uses the
  composite `(source_run_id, user_id) → source_runs(id, user_id) ON DELETE SET
  NULL (source_run_id)` edge, so pruning a run detaches provenance and preserves
  the owner. No UPDATE is allowed except that pointer-null transition.

## 5. Editions and publication evidence

- `editions`: immutable header with `paper_id`, sequential `number`, local date,
  `composed_at`, trigger (`schedule` | `manual` | `catchup`), nullable
  `scheduled_slot` (intended-slot evidence), `style_snapshot`,
  `source_snapshot`, `composition_plan`, `composition_version`,
  `plan_schema_version`, `renderer_version`, `artifact_manifest`,
  nullable write-once `replay_recipe` (ReplayRecipe v1: frozen
  CompositionIdentity v1, editorial or section input digests/material refs and
  engine revision; object-or-null check; NULL on editions published before it),
  cut counters, required `page_count` and notes. `status`, `geometry` and
  `type_spec` are dropped: the publication transaction is all-or-nothing and the
  page plans hold layout. `source_snapshot` records per alias the stable
  `source_id`, frozen `plugin_id`, reader `name`, publisher `stated_name`
  when stated, freshness, state/reason and owed counts; the [decision
  ledger](decision-ledger.md) reads that frozen snapshot rather than today's
  source rows.
- `edition_items`: printed membership only: one row per printed version per
  edition (`UNIQUE(edition_id, item_version_id)`), `rundown_group`, `position`
  and structured `reasons`. Display/placement columns are dropped; placements,
  order and continuations live in the frozen plans. Edition and version edges are
  composite `RESTRICT`.
- `edition_cuts`: sparse omission evidence with snapshots and structured
  reasons. Edition FK is `RESTRICT`; item-version and source pointers are
  composite column-list `SET NULL` edges, and the append guard permits only
  that null-pointer transition.
- `edition_page_plans`: one frozen page plan per edition/frame
  (`PK(edition_id, frame_id)`), composite edition `CASCADE`, write-once.
  `schema_version` belongs to the edition's `plan_schema_version`, not a
  second column.
- `edition_plan_wire`: stored publish-time gzip/ETag slices per frame/page
  (`PK(edition_id, frame_id, page_n)`), write-once. There is no on-demand
  pre-wire fallback; a missing stored slice is absent.
- `edition_pictures`: the readable recompressed picture renditions kept with an
  edition (`PK(edition_id, digest)`), write-once and owned through `(edition_id,
  user_id)`. Each row states the stored WebP digest, the source and input
  digests, the `rendition-v1` recompression (plus `enlarge-v3` when the bytes
  came from an enlarged plate), the source locator and credit, the stored
  pixels and bytes. The plan's `picture_rendition` names a stored digest or an
  explicit missing state; the reader route serves only these exact bytes for the
  edition's owner, and a missing or corrupt row never refetches the source. The
  table is a keepsake root and part of the account erase order; backups carry
  it with the edition.
- `publication_requests`: retry identity `PK(user_id, paper_id, request_key)`
  bound in the same transaction to one edition of that paper. A composite
  `(edition_id, paper_id, user_id)` FK to `editions` refuses a receipt whose
  edition belongs to another paper.
- **Replay recipe and receipt:** `editions.replay_recipe` freezes one
  `ReplayRecipe v1` at publication through the existing `CompositionIdentity v1`
  owner (`contracts/edition_replay.py`, `services/curated_recipe.py`,
  `services/section_recipe.py`); its strict JCS digest rejects floats and it
  carries no item bodies, raw URLs or source secrets. An editorial recipe carries
  the frozen editorial inputs; a stored section recipe carries the frozen section
  input, section pack/style digest binding, and compact offer material refs
  (owner `item_version_id` plus content/version digests) rebuilt from stored
  item versions. `GET /v1/editions/{id}/replay?level=render|recipe` returns the
  closed `ReplayReceipt v1` (`{kind:"replay", code, params}` scalar reasons):
  render verifies stored plan/wire/manifest/shipped artifacts and the recipe
  self-digest for every owned edition (NULL recipe stays a render match with
  `recipe_unrecorded`); recipe recomposes the editorial or section composition
  from the frozen recipe plus only the stored item versions it names and compares
  plan/wire/manifest bytes, never writing, reading live sources or fetching the
  network. A picture-bearing recipe carries an optional sorted
  `rendition_bindings` map from each printed locator's `address_sha256` to a
  digest-only stored or missing outcome; replay rebuilds the plan attachments
  through the shared `attach_rendition` helper and verifies stored rows against
  the bindings, while a recipe without bindings fails closed
  (`rendition_missing`) on a plan that already carries bound pictures. Every picture in the frozen item facts (lead, body and entry)
  contributes one sorted `materials.picture_facts` digest row (address, content digest,
  facts digest). Recipe replay resolves a missing payload fact only from the anchored
  derived store when the stored content digest matches the frozen row, ignores facts
  measured after publication, and fails closed as `unavailable` with
  `picture_facts_differs` before composing when a frozen fact is missing or changed. Owned corrupt artifacts answer a 200 diverged/unavailable receipt;
  foreign or unknown editions 404; invalid levels 422. The column is part of
  account export and erase.
- **Publication fence:** `editions(paper_id, number)` stays unique and the final
  locked transaction rechecks the decision fingerprint under the owned paper lock,
  inserts the edition bundle and enqueues ingest atomically. A manual stored
  section publication uses the same paper lock, next paper number and frozen
  snapshot fingerprint; its `composition_plan` is the closed `{"section":
  SectionComposerRecord}` summary and `publication_requests` binds an optional
  `Idempotency-Key` request key in the same transaction. Stale input or a lost
  worker lease on the `jobs` row writes no partial edition and retries at most 3
  times; `editions` and `item_versions` remain append-only, and
  `paper_sections`/link updates serialize on the paper row. The single
  `0001_baseline` remains the one baseline.
- `qualifications` / `qualification_matches`: insert-once qualification
  evidence. Composite FKs prove paper, source, item, version and edition
  ownership. Owner decision B2 keeps evidence on edition delete through nullable
  `edition_id` with composite `ON DELETE SET NULL (edition_id)`; paper/source
  cascade still erases it on account/paper erase. Match `reason` is a checked
  `{kind, code, params}` object.
- `editions`, `edition_items`, `edition_page_plans`, `edition_pictures`,
  `edition_plan_wire`, `publication_requests`, `qualifications` and
  `qualification_matches` deny every UPDATE; `item_versions`, `edition_cuts` and `qualifications` permit
  only the documented null-pointer transition while every other column is
  identical.
- `artifact_manifest`: strict frozen-edition v1 envelope stored with each edition:
  an RFC 8785 JCS `manifest_digest`, OCI-shaped descriptors for plan and gzip
  wire parts, pinned shipped font, CSS and licence descriptors checked against
  the generated `frontend/static/fonts/curated/shipped-assets-pins.json` (written by
  `scripts/export_faces.py` from the style faces rows and shipped bytes; byte pinning for
  provenance, not a legal conclusion), embedded native-face
  digests, picture locators and optional stored-rendition descriptors (reference-only
  for a missing picture; a stored rendition carries its digest, size,
  `image/webp` media type and state/credit/source-digest annotations; no
  userinfo, credential or signed query; origin plus locator hash only), compact
  `inclusions` provenance anchors
  and the publication-time `retention` promise (`smart_clean` default; the
  `permanent` variant requires pinned descriptors and fails closed without a
  pinned-byte store). Publish fails closed on missing or changed shipped bytes,
  part mismatch or invalid manifest and writes no edition row. Owned reopen
  failures are typed 503 (`edition_manifest_invalid`,
  `edition_artifact_unavailable`, `edition_renderer_unavailable`); foreign
  editions stay 404. Validation reuses one bounded per-process proof per
  `manifest_digest` only when the current content is type-identical to the
  validated snapshot; every miss and any changed, retyped or invalid manifest
  revalidates and fails closed. `GET /v1/editions/{id}/verify` reports verified/failed
  counts and failure classes with safe ids, and `GET /v1/editions/{id}/provenance`
  derives links from exact inclusion ids, marking missing links unknown. Any
  non-v1 manifest fails closed as an owned typed error; no manifest member carries
  credentials, signed URLs, item bodies or secrets.
- **Portable edition bundle:** `GET /v1/editions/{id}/bundle` derives one frozen
  edition as a single zip on demand and stores nothing new: canonical
  `manifest.json` (the artifact_manifest v1 with every locator and digest),
  exact manifest-bound `plans/frame-*.json` and `wire/frame-*/<page_n>.gz`,
  pinned `assets/` (font CSS, base WOFF2, licence texts), stored edition
  pictures under `assets/pictures/<digest>.webp` when the manifest states them,
  and a script-free `index.html` reading copy with inline fonts and the full
  manifest. Each reading-copy block keeps its text whole, including a drop cap's
  carved `initial_text` joined tight to its printed lines. A reference-only
  picture keeps its stated note and the copy never loads a remote source. Owned corrupt
  editions answer the same typed 503 as reopen and foreign editions 404;
  `uv run python scripts/verify_edition_bundle.py <bundle.zip> [--json]` is a
  stdlib-only offline verifier that recomputes every digest, checks wire slices
  against plans and rejects tampered entries, unsafe HTML and any reading-copy
  picture reference that is not a declared local picture entry present in the
  bundle.
- **Accessible EPUB twin:** `GET /v1/editions/{id}/epub` derives one frozen
  edition as a linear, reflowable EPUB 3 container from its stored
  `composition_plan.editorial` and pinned `edition_items` item versions; it
  reads no PagePlan geometry, composes nothing and stores nothing. Reading
  order is the editorial plan's (feature `order`, ALSO lines, pairings,
  rundown groups, coming up, and More counts; More items not pinned by the
  edition print as the plan's stated count). XHTML carries heading, paragraph,
  list, quote, table, code and divider semantics, picture alternatives from
  picture facts (label, caption or story title; credit stays visible, publisher
  alt is not retained), honest unavailable-picture text for missing or unsafe
  addresses, and a colophon with edition number/date, manifest digest,
  contracts, retention and omitted count. OPF metadata states modes, features,
  hazard and summary without claiming EPUB Accessibility 1.1 conformance; the
  colophon and table-of-contents nav carry the corresponding DPUB-ARIA roles
  (`doc-colophon`, `doc-toc`), the landmarks nav is title-only
  (`title="Landmarks"`; no `doc-landmarks` role exists), and both navs take
  distinct names via `title` (EPUBCheck rejects `aria-label`/`aria-labelledby`
  on `nav`). EPUBCheck 5.4 reports no errors and ACE 1.4.6 reports no leaf
  findings on the exported fixture EPUBs (its only `a11y-metadata.missing`
  entries are the four expected fields: `a11y:certifiedBy`,
  `a11y:certifierCredential`, `a11y:certifierReport`, `dcterms:conformsTo`),
  while reading-system and screen-reader behavior are not validated and no
  conformance is claimed. Pictures stay URL references with no embedded
  bytes: EPUB stores available pictures as outbound links beside the
  fact-derived text alternative because EPUB 3 does not allow remote image
  resources, and the navigation document sits in the spine non-linearly so
  landmarks can target it. Facts are rebuilt from the pinned versions with
  frozen source names and the edition's frozen source `plugin_id`, which
  selects the facts adapter; editions published before `plugin_id` was frozen
  fall back to the current source plugin. Foreign editions 404; owned corrupt
  manifest, missing editorial plan, changed inclusions or unreadable facts
  answer typed 503
  (`edition_manifest_invalid`, `edition_artifact_unavailable`). The response
  is `application/epub+zip` with a `private, no-store` attachment and
  deterministic bytes for one edition.

- **The press clock and edition calendar.** One `Clock` port
  (`backend/app/services/clock.py`) supplies the captured UTC instant per API
  request, worker tick and transaction; `create_app(clock=...)` and
  `work_tick(now=...)` are the only test seams and production reads no clock
  header, query, cookie or body. Both `editions` and `item_versions` remain
  append-only; the API exposes stored `EditionSummary.local_date` and
  `EditionDetailResponse.local_date`, and paper read shapes carry the schedule
  snapshot `timezone`, observation `as_of` and paper-local `today`
  (`PaperOut`), with `PaperStatusOut.as_of` under the same captured instant.
  `GET /v1/papers/{id}/home` returns paper, latest edition, bounded stored-date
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

## 6. Printed membership and search

- `profile_item_seen` is dropped (owner decision A3). Printed search derives
  eligibility from `edition_items` joined to `item_versions` under the same
  `user_id`: item-level across the reader's papers, any printed version counts,
  and later revisions of a printed item stay printed. Whole-pool search remains
  what `seen_only=false` asks for.
- Saved-reading search reads each latest version's stored generated
  `search_text` (title, summary and allowed body prose; list string entries)
  or the live source name. The trigram GIN index on `item_versions.search_text`
  serves selective terms and `items_user_created_idx` serves ordered paging;
  source renames and printing need no index backfill, and the generated column
  is derived at insert and ignored by the append-only guard's pointer-null
  transition. A version's search text is never updated.
- There is no second writable watermark and no follow history table. A
  published edition never changes when a reader forgets or clears reading.

## 7. Reading and Notebook

- `item_reads`: `PK(user_id, edition_id, item_id)` with composite edition/item
  `CASCADE` edges, read/seen/passed/dismissed instants, bounded depth, and
  checks requiring an act and depth only with a read.
- `read_clearings`: per-reader `paper:<paper_id>` clearing generations,
  bumped in their own transaction; late stale-generation writes are dropped and
  editions are never mutated.
- `item_highlights`: pinned to an exact version with composite `RESTRICT`;
  origin edition is composite `SET NULL (origin_edition_id)` so snapshots
  survive edition deletion. Mutable colour/note update through the standard
  `updated_at` trigger.
- `notes`, `note_marks`, `note_sources`, `note_aside_marks`: note material
  under composite ownership FKs. `note_sources.item_version_id` is NOT NULL and
  cites the exact version (`RESTRICT`); there is no latest-version fallback.

## 8. Invariants and retention

- **Tenant ownership:** every reader-owned row has `user_id`; child rows use
  composite ownership FKs. The instance allowlist is `users`, `auth_throttle`,
  `plugins`, `worker_heartbeat`, `instance_settings`, `instance_secrets`,
  and the non-FK actor pointer `jobs.user_id`. `scripts/check_tenant_scope.py`
  statically checks every repository database callable binds its SQL to
  `user_id` or sits in the justified manifest, and that paper-scoped aliases
  also bind `user_id`; `make verify-changed` runs it as an enforced obligation.
- **Append-only:** before-UPDATE triggers deny direct, `UPDATE … FROM` and
  upsert updates on frozen tables. The only allowed updates are the three
  column-list `SET NULL` pointer transitions: `item_versions.source_run_id`,
  `edition_cuts.item_version_id` / `source_id`, and
  `qualifications.edition_id`. `edition_cuts` and `item_versions` pointer
  rows must change a non-NULL pointer to NULL with every other column identical.
- **Composite SET NULL edges:** `item_versions.source_run_id`,
  `edition_cuts.item_version_id` / `source_id`, `item_highlights.origin_edition_id`,
  `qualifications.edition_id` and `paper_sections.parent_section_key` all use
  column-list `SET NULL (column)` so ownership (`user_id` / `paper_id`) survives.
  `instance_secrets.updated_by` is the single-column actor exception. Optional
  composite pointers use `MATCH SIMPLE`.
- **Triggers:** one `set_updated_at()` function drives `users`, `papers`,
  `paper_sections`, `paper_source_routes`, `paper_section_graphs`, `sources`,
  `source_state`, `connections`, `recipes`,
  `item_highlights`, `notes`, `reader_prefs`, `jobs`, `instance_settings`
  and `instance_secrets`. The inventory lives in `app.models.triggers`; live
  catalog drift tests assert it.
- **Reasons:** every stored reason array is non-empty and every item has string
  `kind`/`code` and a `params` key; match reasons are single checked objects.
- **Scheduled jobs:** `jobs.state` includes `cancelled`; cancellation writes
  `pending`/`running` jobs and refuses terminal jobs or any job with a
  `publication_requests` row. Active dedupe is partial on `pending`/`running`.
  `jobs.error` is typed JSONB `{code, category, retryable, reason?}` with a
  minimal object check; the job reader hides unknown stored codes;
  `jobs.last_error` is gone and `jobs` has `UNIQUE(id, user_id)`. Retry reuses
  `attempts`, `max_attempts`, `run_at`, `created_at` and `error`: a retryable
  failure sets `pending` with a jittered `run_at` inside the 1-hour
  `created_at` deadline, permanent errors set `failed`, and exhausted or
  deadline-expired work sets `dead`; there is no deadline or retry-config column.
- **Job replay:** `job_requests` is the idempotent replay baseline:
  `PK(user_id, verb, resource_id, idempotency_key)`, `resource_id` uuid, key
  length 1–128, lowercase 64-hex `request_digest`, `response_status` 200–299,
  object `response`, `expires_at > created_at`, composite `(user_id, job_id)`
  FK to `jobs` `ON DELETE CASCADE`, index `(user_id, job_id)`. The compose
  route reads, inserts and replaces rows with a 24-hour TTL and stores only the
  digest and `{job_id}` response; no pruner job runs yet, and the bounded queue
  health snapshot reports the expired-row count.
- **Erase and export:** `job_requests` rows are deleted explicitly before
  `jobs`; the account export packet omits replay keys, responses and digests.
- **Retention policy (owner decision `dec-storage-retention-modes-2026-12-23`):**
  policy and registry only; no cleanup/pruner job runs today. **Smart Clean**
  (default, auto-on) may prune only unreferenced, unpinned material;
  **Permanent** (opt-in) disables aggressive pruning of reader-owned material
  but still permits compression, adaptive renditions, exact-byte dedupe and
  required operational expiry. Editions and keepsakes are never deleted by
  either mode. The **10-year horizon** is a sustainability and reopen target,
  not a TTL. Choices live in `app.core.retention` and tests enforce them
  against the baseline migrations, model metadata, live catalog and schema;
  manifest v1 records the publication-time `retention.mode` in that same mode
  vocabulary and tests hold the manifest contract to the registry.

| Retention class | Baseline objects | Smart Clean | Permanent |
|---|---|---|---|
| Keepsake root | `editions` (+ `artifact_manifest`, `edition_page_plans`, `edition_pictures`, `edition_plan_wire`), `publication_requests` receipts, `edition_items` printed inclusions, `edition_cuts` records, `qualifications`/`qualification_matches` evidence, `item_highlights` clippings, `notes`/`note_marks`/`note_aside_marks`, `note_sources` | never prune; pinned versions stay | same |
| Pinned provenance | `items`, `sources`, `source_runs` reachable from a kept version or manifest inclusion | keep while referenced | same |
| Working material | unpinned `item_versions` and unprinted pool rows, including one-version feeds | eligible only when unreferenced, unpinned, outside the compose floor and past grace (proposed 14 days, owner-gated); **the latest revision has no privilege**; pruning the last version removes the whole empty item | no aggressive pruning of reader-owned rows; compress/dedupe bytes only |
| Pinned/derived bytes (manifest v1; B3 future) | manifest v1 pins shipped font, CSS and licence descriptors, stores reference-only locators for missing pictures and optional stored-rendition descriptors (bytes in `edition_pictures`); B3 adds cut-out renditions and a pinned-byte CAS | stored edition renditions and reference-only locators stay; unpinned and zero-ref cache bytes go after grace | manifest v1 fails closed (`permanent_pin_unavailable`) when pictures need pinned bytes; B3 pins only drawn renditions with exact-byte dedupe and zero-ref GC after grace |
| Operational ephemera | `sessions`, `auth_throttle`, expired `connection_states`, `job_requests` past 24 h, finished jobs/scratch, `worker_heartbeat`, temporary exports | expire per feature window | same (security/operational TTL, not reader content) |
| Reading state | `item_reads`, `read_clearings` | not a pin; dies with edition/paper/erase | same |

- **Pins versus pointers:** a `RESTRICT` edge to `item_versions` pins the version
  (`edition_items`, `item_highlights`, `note_sources`, `qualifications`).
  `edition_cuts.item_version_id` is `SET NULL (item_version_id)`: the cut
  record and snapshots stay while their edition exists and the version body is
  not pinned; `cut_retention_days` is removed and has no consumer. The registry
  in `app.core.retention` is enforced against the baseline and live catalog by
  tests; policy for jobs, heartbeat, sessions, connection states and auth
  throttle windows lives in [extension seams](extension-seams.md).
- **Saved means a registered root:** the baseline has no generic `saved` or
  `shared` flag/table; a keepsake is only a registered root above. A future
  saved/bookmark/library/sharing feature must register its pin edge in
  `PIN_RULES`/`RETENTION_REGISTRY` or the fast migration and live-catalog
  tests refuse it. Manifest v1 `inclusions` are stored inside the edition's
  `artifact_manifest` root and derive from the same printed `edition_items`;
  a new root or inclusion source registers here first.
- **Cleanup eligibility and races:** the old stub rule "never prune an item's
  latest version" deadlocked one-version feeds. A version survives because it
  is pinned, referenced by a root, or inside the compose floor; the cleanup job
  itself remains unbuilt and owner-gated, with one `23503` compose retry.

## 9. Erase, export and backups (owner decision B4)

- **Account erase deletes owned papers and editions.** The ordered statements in
  `app.services.account_erase.ERASE_ORDER` remove reading leaves, edition
  evidence in edition-first order, paper links/sections, papers, source state and
  runs, recipes and connections, then items/versions/sources, prefs, sessions and
  the user row. There is no anonymous/public keepsake after erase. The disclosure
  helper reports that owned papers/editions are deleted, backup copies expire
  after the configured retention window (default 30 days), and the erasure is
  recorded in a durable append-only tombstone log outside backups. New backups
  refuse while tombstoned rows remain live; any restore re-applies the tombstone
  deletions before serving or reopening an edition, so erased accounts cannot
  resurrect. RPO/RTO and scheduling remain pending owner policy B5.
- **Export packet scope** (`app.services.account_export.export_account`): identity
  (without password hash), preferences, papers (with schedules), links and section
  choices (room/hidden/position), non-secret source config, recipes,
  notes/marks/sources, highlights, read state/clearings, publication metadata and
  qualification evidence, stored edition picture renditions (metadata and verified
  bytes), plus a separate artifacts list with each edition's manifest, page plans
  and stored wire bytes. It omits password/token hashes,
  encrypted secrets/tokens, sessions and every cross-account row.
- **Production role split / SECURITY DEFINER erase/retention is later work**; the
  baseline relies on explicit order, composite FKs and append guards.

## 10. Known limits and pending owner design

- Durable content-addressed asset/font pinning (B3), backup/RPO/RTO and
  scheduling commitments (B5) and renderer retirement policy (B6) remain pending
  owner design; manifest v1 pins shipped asset descriptors, reference-only
  picture locators and optional stored edition picture descriptors (bytes in
  `edition_pictures`), while pinned cut-out/CAS bytes remain B3. Local backup
  retention, expiry refusal/rotation and external erasure-tombstone
  reconciliation are implemented in `scripts/db_backup.py` and
  `app.services.erasure_log`.
- Mandatory shipped font/model/dependency licences and font RFN notices remain a
  release requirement, independent of this schema baseline.
