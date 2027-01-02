---
governs: backend/app/api/v1/sources.py backend/app/api/v1/source_shapes.py backend/app/api/v1/source_tags.py backend/app/services/sources.py backend/app/services/plugins.py backend/app/plugins/sdk.py
verified: 2027-01-02
---

# Plugins and ingestion

A plugin is a folder with `plugin.toml` and a Python module; first-party and third-party plugins share one structure. The SDK is `app.plugins.sdk` (version 1.8.0) plus the shared plugin helpers `app.plugins.feedparse`, `app.plugins.feedpages`, `app.plugins.fullstory` and `app.plugins.recipe`. Plugins stay behind the SDK boundary: they import only the SDK and helpers, never app internals or each other.

- **Front door:** `make ext ARGS="list"` lists every plugin, `ARGS="new source <id> --dir plugins"` scaffolds a first-party plugin from the checked recipe (`--dir <plugins-dir>` for an operator folder), and `ARGS="check [<folder>]"` checks one folder or the whole repo offline ([extension seams](extension-seams.md)).
- **Extensions catalog:** The user-facing Extensions catalog and package/capability model live in [extensions](extensions.md); source plugins currently appear as source capabilities derived from their loaded manifest (the manifest does not declare capability packages yet).
- **Material offers:** A source plugin declares what material its items offer in an optional `materials.json` beside `plugin.toml`. Data only: `{"schema": 1, "materials": {"<item type>": ["<capability tag>", ...]}}`. The material kind is the produced item type slug and capability tags are open labels the section contract maps to drawing procedures ([paper sections](paper-sections.md)). Adding or removing the file or one plugin folder changes offers and routing with no engine/UI branch; a plugin without a declaration contributes no offers and the routing preview states `routing.material_undeclared`. Loader errors carry fixes: `unreadable`, `bad_schema`, `bad_kind`, `bad_capabilities`, `bad_capability`, `duplicate_capability`.

## Manifest

```toml
# plugin.toml
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"            # SDK contract range
produces = ["article@1"]      # item types + schema versions
data_class = "public"         # "public" | "personal" (reserved)
timeout_s = 30                # fetch budget enforced by the host
consume_follows = false       # optional: receive the reader's canonical follows on ctx.follows

[config]                      # JSON Schema Draft 2020-12; drives settings UI + API validation
schema = "config.schema.json" # fields may be "secret": true or "readOnly": true

[auth]                        # optional connected account
provider = "spotify"          # only provider so far

[capabilities]                # optional source-provider capability descriptor
url_extract = true            # URL/handle detection or generic feed fallback
setup_input = "name"          # name | words | handle_or_link | url | city | connect
render = false                # optional: plugin may call ctx.render

[capabilities.name_search]    # optional typed name lookup
mode = "name"                 # name (provider lookup) | query (compose identity from words)
requires = "none"             # none | api_key | connected_account

[capabilities.preview]        # optional live preview before adding
name = true
url = true

[credit]                      # optional attribution metadata; absent keeps credit metadata off
text = "Data from Example"    # required with the table; single line, rendered as text
url = "https://example.org/data"  # optional absolute http(s) link
```

- **Capabilities descriptor (`GET /v1/plugins`):** Exposes `capabilities` as `{url_extract, connect, setup_input, identity_keys, name_search, preview, render, auth_kind, auth_requirements}`. `connect` is derived from `[auth]`, `identity_keys` from the schema's `readOnly` fields, and auth requirements from the schema's `secret` fields and the plugin's `[auth]` declaration: each requirement carries `kind` (`optional_key|required_key|account_login`), `config_keys`, `label`, `benefit`, `required`, `secret`, `help`, `action` (`save_key|connect_account`) and `provider`; `auth_kind` summarises the strongest requirement (`required_key`, else `account_login`, else `optional_key`) or `none`. Schema properties may add an optional `auth: {benefit, help}` annotation; otherwise the existing `title`/`description` carry label and help. `[auth]` may carry optional `label`/`benefit`/`help` for the account-login button. A plugin without `[capabilities]` answers an honest unsupported descriptor; adding or removing a loaded plugin changes the catalogue and preview/search behaviour with no backend edit.
- **`[credit]`:** Opt-in, default-off; a manifest without the table states no credit and changes no source's output. When declared, the host validates text and URL at load time (`bad_credit` on failure), freezes `credit` into a new edition's `frozen_sources` snapshot (text, plus URL when stated), and renders it default-ON once per surface in the reader, colophon and footers — a safe external link with `rel="noopener noreferrer"`, or text alone when no URL is stated. Existing frozen editions keep their stored snapshot bytes and ETags unchanged. Operator placement/opt-out configuration, terms warning and rendering details are owned by [the reader](reader.md#credits-and-attribution).
- **Secrets & identity (`config.schema.json`):** `secret: true` fields are write-only and stored encrypted (key from `SECRETS_KEY`); the API reports only whether it is set and never echoes it. Every top-level property marked `"readOnly": true` is an **identity key**, and those keys alone feed `config_hash`: changing an identity value is a different source; changing any other property is a setting. The schema must declare at least one identity field, each listed in `required` (or having a `default`) and not `secret`; otherwise the worker refuses the plugin at manifest load with `missing_identity` or `bad_config_schema` and records it as skipped. No backend file names a plugin's identity keys. A catalog schema without an identity field answers `422 plugin_identity_missing`; a config missing an identity key answers `422 invalid_config` with `{field, code: "required"}`.
- **`[auth]`:** Sources carry `connection_id`; the host loads the connection through the source's owner, refreshes tokens and passes `access_token` per call only. A connection needing sign-in fails as `auth_required`; the provider being down is `unreachable`.
- **`consume_follows = true`:** Opts a source into read-only host injection of the owner's canonical `music_follows` rows as `ctx.follows` (a frozen `tuple[FollowedArtist, ...]`; SDK 1.7.0). A plugin without the flag receives `()`. The injected list is user-scoped and carries MBID, name and disambiguation only; it is not part of source identity or `config_hash`. Host storage, import and the two consumers are in [music follows](music-follows.md).

## Declared facts and behaviours

SDK 1.8.0 adds two optional closed manifest tables. A plugin without them loads unchanged and declares no facts or behaviours.

- **`[facts]`:** Carries `contract = "facts@1"` (the exact `FACTS_CONTRACT_VERSION`) and a non-empty unique `capabilities` list inside the closed set `ordered_rows, start_times, picture, prose, form, shape, procedure`. The capability names are additive within `facts@1`: `form` declares the printed form, `shape` declares the reader shape and its defining values (`ordinal`, `of`, `score`, `metrics`), and `procedure` declares the generic method block.
- **`[behaviours]`:** Carries a unique `capabilities` list inside `own_channel, group_rows`; it replaces the boolean `Capabilities`/`CAPABILITIES` adapter table. First-party `youtube`/`anilist` declare theirs in `plugin.toml` while services carry the declaration on `StoredVersion`.
- **Manifest refusals:** Unknown or malformed tables are refused at manifest load with fix-bearing kinds `manifest_facts_contract_incompatible`, `manifest_unknown_fact_capability`, `manifest_bad_facts`, `manifest_unknown_behaviour` and `manifest_bad_behaviours` ([extension seams](extension-seams.md)).

A facts-declaring plugin emits typed blocks under `payload.facts`, validated by the canonical owner `backend/app/curated/contracts/plugin_facts.py`:

| Block | Shape / rule |
|---|---|
| `zone` | IANA zone, required when `start_times` is present |
| `kind` | Optional declared kind word; selects one kind-policy row or the generic fallback; identity metadata like `zone`, so no capability is needed |
| `prose` | Prose block: `title`, `meta`, `deck`, `byline`, `reading_minutes`, `body` and `credits` |
| `ordered_rows` | Reuses `OrderedRow` |
| `start_times` | Reuses `SectionEvent` with `end`, `venue`, `body` and `credits` |
| `picture` | An http(s) URL plus stated words only, never measurements or layout keys |
| `form` | One closed printed form: `article, commerce, transcript, code, notice, event, video, audio`; it wins over the form judge's English heuristic fallback |
| `shape` | One closed shape: `story, programme, listing, ranking, offer, procedure, data`; `ranking` requires `ordinal` (and accepts `of` and `score`), `data` requires `metrics`, and other shapes refuse those keys |
| `procedure` | `steps` (at least two non-empty strings), optional `ingredients`, `tools`, `makes: {value, unit}` and positive `duration_s`; requires `shape = "procedure"` and the `procedure` capability |

- **Validation:** A block undeclared by the manifest is refused (`facts_undeclared`); a present declared block must be complete and valid while an omitted declared block is legal; a declared item without `payload.facts` is `facts_invalid`. Refusals are scalar `{kind, code, params}` reasons and carry no item content. There is no schema bump: `SCHEMA_VERSION` stays 16 and no new table, column or migration is added. When a manifest declares no facts (every retained stored payload), `build_facts` keeps the existing adapters, generic envelope and `ItemFacts` bytes unchanged: the declared prose fields `meta`, `credits` and `form` default empty/absent and are omitted from serialized facts; legacy adapters stay untouched.
- **Kind policy registry:** `backend/app/curated/contracts/kind_policy.json` is the one typed data-row owner per kind; `kind_policy.py` validates and reads it. A row declares editor eligibility (`feature`, `reading`, `coming_up`, `length_unit`), rundown group, facet adapter/aspect, source form, frontend renderer default, reader label and selector/source-envelope flags. `ItemKind` is an open kind word; unknown types and declared kinds with no row use the fallback row generically, and a plugin-declared `kind` keeps its word while taking that policy. The source selector vocabulary, default rundown groups, editor mode/feature checks, generic facts kind, form mapping, facet adapter/aspect and renderer default all read the registry, and a row's `facets.aspect` applies through every facet adapter when the picture states no size; `frontend/src/lib/generated/kindPolicy.ts` is generated from it by `scripts/export_style_rows.py` (`--check` in `make faces-check`, drift-tested by `test_curated_kind_policy_exports.py`) and carries `kindKey`/`rendererForType`/`labelForType` helpers that normalize a stored versioned type word (`festival@1`) to its row. Adding a kind is a registry row plus plugin data whose produced type word (before `@version`) matches the row's `kind`, with no core or frontend code edit; `kindPolicy.ts` is `scripts/export_style_rows.py`'s second output. A declared `payload.facts.kind` keeps its word, takes its row or fallback policy, sets the offer kind even when the envelope type differs, and the reader entry serializes that effective kind word (else the stored type word before `@version`) for the generated lookup. Remaining next-rung limits: `facts/build.py` still branches on `event` for draft time and `article` for counted reading minutes, and `contracts/facts.py` keeps episode/album invariants; wire those through row/shape predicates before claiming a new kind needs no core edit for timing, counted length or those invariants.
- **Declared prose and procedure consumption:** `facts/adapters/generic.py::declared_draft` turns `prose.body` into body blocks, `prose.reading_minutes` into a stated read `Length`, `payload.length_hint` into the stated word/duration length when prose states no reading minutes, and carries `prose.meta` and `prose.credits` onto `ItemFacts` and `section_facts`. A declared `procedure` populates the existing `ShapeFacts` `steps`, `ingredients`, `tools`, `makes` and `duration_s` (step and ingredient quantities come from the one `facts/shape_facts.py` parser), and `shape = "procedure"` reaches the existing magazine `procedure.board` form route through `contracts/form.py`/`contracts/shapes.py` and the existing route predicates; no adapter table row is needed. A declared `form` is returned by `judge_form`/`form_of` with `basis = "source"` and evidence `declared_form`; the English heuristics remain the single fallback owner when no form is declared.
- **SDK projection:** The stdlib-only `backend/app/plugins/sdk_facts.py` is generated from the canonical contract and re-exported by `app.plugins.sdk` (typed dicts `ProcedureBlockFact`, `MakesFact`, `ScoreFact` and `MetricFact` join the existing projections); regenerate with `uv run python -m app.curated.contracts.plugin_facts_projection --write`. `backend/tests/test_plugin_fact_s1_sdk_drift.py` fails when the committed projection is stale or imports beyond `typing`.
- **Offers & composition:** For a declared-facts item, `build_facts` uses the generic declared draft instead of the `ADAPTERS` table, and `offer_from_declared` in `backend/app/curated/facts/material_offers.py` projects blocks into the shared `SectionOffer`/`SectionFacts` shape: canonical offer capability order `ordered_rows, start_times, prose, picture, form, shape, procedure`, `rows_complete` true when ordered rows are stated, events retaining venue/end/credits, and stated picture words plus optional host picture facts. Installed section packs map canonical block capability names as data in `capability_blocks`; `festival_programme` and `release_room` declare both alias and canonical keys, and declaration capabilities (`form`, `shape`, `procedure`) ride the offer without requiring a new section block form. The dropped-in witness fixtures `backend/tests/fixtures/plugins/festival_schedule_demo/` (ordered rows and start-time events through `festival_programme`) and `backend/tests/fixtures/plugins/recipe_procedure_demo/` (declared form, procedure shape, prose meta/credits/reading minutes and `length_hint`, rendering a section plan through `night_out` and selecting the existing `procedure.board` form route) load through `PluginHost` with no plugin-specific engine branch and no `materials.json` requirement.
- **First-party plugins:** Live in `plugins/`; `make ext ARGS="list"` prints current ids, docs, identity and settings (the declarative recipe is data; no code install). They produce `article@1`, `video@1`, `event@1` and `album@1` items; `music_releases` reads injected follows keylessly and declares `materials.json` deck, while `concerts` reads the same follows through `watch = "follows:artists"`.

### Add a configured operator plugin

Copy the three files of an existing folder (for example `plugins/all_events/`) into `PLUGINS_DIR/<id>/`, rename `id` in `plugin.toml` and the module folder, and mark the fields that identify a source `"readOnly": true` in `config.schema.json` (`additionalProperties: false`):

- `plugin.toml`: `id`, `name`, `version`, `sdk`, `produces`, and `[config] schema = "config.schema.json"`.
- `config.schema.json`: one or more `readOnly` identity properties (in `required` or with a `default`), optional settings, optional `secret` strings.
- `<id>/__init__.py`: `async fetch(ctx, config) -> FetchResult` (the SDK in `app.plugins.sdk`).

Restart the worker so it scans the manifest and records it in `plugins`, then `POST /v1/sources/plugin` creates and follows the source with no edit under `backend/app`. The worked example is `backend/tests/fixtures/plugins/board_demo/` (two identity keys, one setting), exercised end-to-end by `backend/tests/test_plugin_identity_contract_db.py`. Focused checks: `uv run pytest backend/tests/test_sources_identity_rules.py backend/tests/test_plugins_manifest.py`; with the test database, `uv run pytest backend/tests/test_plugin_identity_contract_db.py`.

## Interface

`async fetch(ctx, config) -> FetchResult`: a list of items or a typed failure. `ctx` provides:

| Attribute | Purpose |
|---|---|
| `ctx.http` | Shared guarded HTTP client — the **only** network path. `make ext` rejects statically identifiable direct HTTP calls or client construction (including ordinary import aliases) as `direct_http`; exception-only references such as `httpx.HTTPError` are not network I/O and stay clean (coverage and limits in [extension seams](extension-seams.md#source-plugin-front-door)) |
| `ctx.render(url)` | Worker-only stealth render for pages `ctx.http` cannot reach. Requires `render = true` in `[capabilities]`; under default stealth it renders and may solve Cloudflare challenges, while a safe-mode opt-out refuses it with a typed `unreachable`. One call is one browser launch; budget is the plugin's `timeout_s` |
| `ctx.scrape(recipe)` | Host-owned selector resolver; recipes and plugins never import Scrapling |
| `ctx.state` | Small per-source persisted state (`ETag`, cursor, last-seen ID) |
| `ctx.log`, `ctx.now` | Logging and clock |
| `ctx.follows` | Read-only canonical followed artists (empty unless `consume_follows = true`) |

Optional capability entries sit beside `fetch`:

- `async search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure`: typed name lookup. `query` carries `text`, `limit` and host-held `credentials` (declared secret fields or `access_token` for a connected account); the plugin uses `ctx.http` only and returns safe identity candidates (`id`, `display_name`, `source_name`, identity `config`, `avatar_url`, `url`). The host validates every candidate against the plugin identity schema, refuses credential echoes and caps results.
- `match_url(value) -> UrlMatch | None`: pure, synchronous URL/handle detection returning an identity config patch, source name and optional canonical URL/feed URLs; no network.

`POST /v1/sources/preview` (`backend/app/api/v1/source_preview.py::post_source_preview`) is the one non-mutating read used before adding a source. Request `{input, plugin_id?, limit?}`; without `plugin_id` it matches loaded `url_extract` plugins' pure detection (a provider claims only the URL/handle forms its adapter owns; more than one claim returns `ambiguous` with every matching provider), then falls back to host feed extraction (feed parsing, HTML alternate-feed discovery and recipe inspection on repeated blocks) when no provider claims the input. With `plugin_id` it previews a provider URL/match or name query, calls the plugin's `search`/`fetch` through the shared `ctx.http` layer with a bounded timeout, and returns typed `SourcePreviewOut`: `kind`, `state` (`ok|empty|no_results|no_feed|ambiguous|multiple_feeds|not_found|forbidden|private|auth_required|rate_limited|timeout|unreachable|refused|parse_error|plugin_crash|schema_violation|unsupported`), `plugin_id`, `display_name`, `capability`, `detected_provider`, `canonical_url`, `feed_urls`, `source_name`, safe identity `config`, `title`, sample `items`, `item_count`, `available`, `matches` and a structured `reason {kind, code, params}`. Capability absence or unmet `requires` returns typed `unsupported` or `requires_api_key`/`requires_account` with the provider's `setup_input`. Nothing is written to sources, runs or items; previews are per-user rate-limited, credential-free answers cached per-process for a short TTL, and every output string is plain text with only http(s) URLs.

Plugins have no database access. Shared feed parsing lives in `app.plugins.feedparse` (`parse_feed`, body blocks, `http_failure`, `with_body_html`), paged-feed addresses in `app.plugins.feedpages`, full-story fetching in `app.plugins.fullstory`, and declarative recipe parsing in `app.plugins.recipe`.

## Items

Envelope: `{type, schema_version, external_id, title, url, published_at, payload, length_hint}`.

- Unknown types render through the generic fallback; plugin types need no frontend rebuild.
- An event may carry `payload.starts_at` (timezone-aware ISO 8601); the composer ages it by when it happens, not when fetched.
- `length_hint` is `{kind: "words" | "duration", value}`; missing hints are measured conservatively.
- `payload.open_at: "source"` opens the item URL in a new tab; absent/other uses the in-paper reader.
- `payload.source_name` is the publisher's own name; the host lifts the first non-empty value to `sources.stated_name` (SDK 1.6.0).
- `payload.language` is the language the source states: RSS `channel/language`, Atom `xml:lang` (entry attribute overrides feed), Google News channel `<language>`. Trimmed, capped at 35 characters and limited to RFC 5646-like characters; absent when the source states nothing usable and facts never assume English. `ItemFacts.language` reads it; no page rule consumes it yet.
- `payload.coverage.position` is the item's 1-based place in the feed before Google News sorts by date and applies its limit; it sits beside `outlets` in the existing `Coverage` shape and the date sort does not renumber it.
- A paywalled type states `payload.paywall: {state: free|paid|unverified, body: full|preview|unknown, audience}`. Only `body: "full"` prints; absent means no paywall.
- A `longform` type tag marks items above roughly 1500 words or 20 minutes.
- `payload.rows` is a source's ordered material: each record states a `title` and, when stated, a duration in milliseconds (`ms`). Facts keep the title and whole seconds in source order (`ItemFacts.rows`, `OrderedRow.duration_s`); a row without a readable title is absent and a row without a positive duration states none.

### Content hash

`item_versions.content_hash` hashes the fields in `app.core.ingest_versions.STABLE_FIELDS`; everything else is volatile until declared. The allowlist covers the envelope fields and the payload keys facts read: `source_name`, `language`, `story`, `description`, `coverage`, `topics`, `rows`, `open_at`, `paywall`, AllEvents event fields, AniList episode/entry/credit/ranking keys, Taizen art keys (`artwork`, `clear_art`, `art`, `logo`; `updated_at` stays volatile), web-recipe method fields, music release fields (`artist`, `artist_mbids`, `release_group_mbid`, `release_mbid`, `primary_type`, `secondary_types`, `release_date`, `first_release_date`), and `video` without volatile `stats` and channel counters (`subscribers`, `videos`, `views`). A change in any of them appends a version; a `video.stats`/counter or tracking-only change does not.

`app.services.ingest_store.CONTENT_HASH_VERSION` tracks the rule (currently 9). Changing the allowlist appends one version on next fetch when the new hash differs; nothing rewrites stored rows.

## Sources and configuration

A live source the caller owns links to one paper — or is restored after stopping a follow — through `POST /v1/papers/{paper_id}/sources/{source_id}` with optional saved alias, desk, treatment and mute; `PUT` changes an existing paper link, `DELETE` removes it, and an absent link answers 404.

Source creation has four per-type routes: `POST /v1/sources/substack` (`handle_or_url`), `POST /v1/sources/feed` (`url`), `POST /v1/sources/plugin` (`plugin_id`, `config` and `name`; optional `alias`), and `POST /v1/sources/recipe` (`recipe_id`). Each accepts optional `paper_id`, `verify` (default true) and `tags` fields, and Substacks and recipes also accept optional `name`; there is no collection-wide add route and no discriminated `type` body.

| Route | Key input | Notes |
|---|---|---|
| `POST /v1/sources/substack` | `handle_or_url` | Optional `paper_id`, `verify` (default true), `tags`, `name` |
| `POST /v1/sources/feed` | `url` | Optional `paper_id`, `verify` (default true), `tags` |
| `POST /v1/sources/plugin` | `plugin_id`, `config`, `name` | Optional `alias`, `paper_id`, `verify` (default true), `tags`; retains source on `unreachable`/`timeout`/`rate_limited` during first verify |
| `POST /v1/sources/recipe` | `recipe_id` | Optional `paper_id`, `verify` (default true), `tags`, `name` |

- Following a source seeds a new link's per-paper home from the declarative taxonomy in [onboarding](onboarding.md#default-sections-and-source-routing); unknown metadata falls to More and an existing home is never overwritten.
- `PUT /v1/sources/{source_id}/tags` replaces one source's channels; the old bulk tags route is retired with no aliases.
- The API validates plugin configuration against `config.schema.json`, refuses secrets in plain config, applies schema defaults and returns `404 plugin_unknown` for an unknown plugin and `422 invalid_config` for invalid config. With `verify` (default) the first worker fetch runs within the plugin's `timeout_s`: an empty first fetch is accepted for a configured plugin source or a recipe; a failed first fetch removes the source, except that `POST /v1/sources/plugin` keeps it for later retry when the failure is `unreachable`, `timeout` or `rate_limited`. [`openapi.json`](../openapi.json) owns the source and plugin routes and fields.
- Stealth fetch is the default and may bypass robots.txt; safe mode is an explicit account opt-out that respects robots.txt. SSRF and network bounds remain hard in both modes.

## Taizen art source

`plugins/taizen` is the first-party anime art source keyed by one AniList id: `anilist_id` (readOnly identity) required; `artwork` (0–24, default 12) bounds gallery rows and `stills` (0–12, default 6) adds latest episode stills. One keyless `GET https://taizen.moe/api/v1/anime/{anilist_id}` (JSON, 120 requests/minute per IP for `/api/v1`, edge-cached 15 minutes) becomes one `article@1` item with `published_at: None`:

- The payload preserves source-stated `titles`, `studio`, `cover_color`, `image`/`image_extra_large` (cover/cover-xl), `banner_image`, `clear_art`, `art`, `logo`, validated `artwork[]` rows (`id`, `type`, `url`, `lang`, `likes`), and latest episode stills as body blocks (default 6; `stills` 0 leaves them out); the description is body paragraphs without Taizen's `(Source: ...)` tail.
- The `taizen` facts adapter maps the lead cover (`image_extra_large` preferred) and body image blocks through the existing `Picture` contract, carrying each block's source-stated `picture_kind` and the required credit `Data from Taizen` in `source_name` and every picture's `credit`. Body order is banner, the primary clear art and key art, then remaining gallery rows (the `HDTVLOGO` title treatment, poster, etc.; gallery rows whose type the primary already covers are skipped, and primaries are omitted when only a gallery row exists), then latest stills.
- Primary `/i/a/{id}/logo` URL stays payload provenance and is not offered: the source-chrome rule refuses `/logo` addresses; a gallery `HDTVLOGO` row is offered as a `title_card` illustration. The plugin fetches no image bytes and generates no cutout; clear art is Taizen's supplied transparent PNG.
- Taizen's terms (25 November 2026) require footer credit `Data from Taizen` linking to <https://taizen.moe> on every view that shows the data and forbid rival trackers. `plugin.toml` declares `[credit]` text `Data from Taizen` and URL <https://taizen.moe>; the host freezes that credit into new editions' `frozen_sources` and renders it default-ON through the generic credit seam on the reader footer and article overlay, colophon and print footer as a safe link ([reader](reader.md#credits-and-attribution)), while existing frozen editions keep stored bytes and ETags; per-picture credit stays text-only and a per-picture credit URL through plan/wire is deferred. Manifest declares SDK `>=1.7,<2.0`, `[capabilities] url_extract = false`, `render = false`, and `materials.json` offers `article` `body` and `picture` only. See [third-party assets](third-party-assets.md).

## Fetch layer and failures

- **Shared fetch layer:** Enforces timeouts, size caps, SSRF protection (private, loopback, link-local and metadata ranges rejected; every redirect hop checked; each connection resolves once and connects only to validated public addresses so DNS rebinding cannot redirect it; the render browser checks entry URL, final URL and every request route against the same rule), and one host-owned fetch runtime per running event loop (one loop per API or worker process) shared by every host-owned client. The runtime holds a per-origin robots cache (`ROBOTS_TTL_S`), a per-host budget (token bucket `HOST_BURST = 8`, `HOST_RATE_PER_S = 32`, concurrency `HOST_CONCURRENCY = 16`), deferral from `Retry-After` or `Cache-Control: max-age`, and shared crawl pacing. A cached robots disallow answers `403` before a pending host deferral; otherwise a deferred host answers its next host-owned request with `429` and headers `Retry-After` and `X-Tea-Host-Budget: deferred` without touching the network, and the plugin queues work and nothing is dropped. The runtime holds no response bodies or secrets, so user content and credentials are never shared. Conditional GETs use `ctx.state` (`ETag`/`Last-Modified`); retry/backoff and a shared response cache are not built yet.
- **Bounds & run records:** `DEFAULT_MAX_BYTES = 5 MiB`, `DEFAULT_TIMEOUT_S = 10.0 s`, `MAX_REDIRECTS = 5`. Every ingest writes a `source_runs` row: status `ok|partial|failed`, typed error (`timeout`, `unreachable`, `refused`, `not_found`, `parse_error`, `auth_required`, `rate_limited`, `plugin_crash`, `schema_violation`), duration, counts and a safe `error_detail` (never item content or secrets). `refused` means the host refused the request and waiting will not help; an unclassifiable status is `refused`, never `unreachable`. Invalid items are dropped and counted, making the run `partial`; repeated failures back off. A plugin crash affects only its own source.

### Fetch policy and stealth opt-out

Every account has a persisted fetch policy, default `stealth`, read from the account row on each source fetch.

| Mode | Behavior |
|---|---|
| `stealth` *(default)* | Browser-like headers + guarded stealth client without robots enforcement; may bypass `robots.txt`; enables `ctx.render` and `solve_cloudflare=True` on declared render paths. Same SSRF guard, size caps, host budget and timeouts. |
| `safe` *(explicit opt-out)* | Honest `User-Agent`, guarded HTTP transport, per-host rate limits, `robots.txt` enforced (cached in shared fetch runtime; disallowed → synthetic `403` with `X-Tea-Fetch-Policy: robots-disallowed` without touching target; 4xx robots = no rules; 429/unreachable/5xx robots refuses conservatively), `Crawl-delay`/`Request-rate` pacing (concurrent requests to one origin take turns against one paced schedule), `ctx.render` and Cloudflare solving disabled. |

- **API:** `GET /v1/me/fetch-policy` returns current mode, versioned warning/notice text, a structured policy reason, and whether the optional stealth engine is installed; `PUT /v1/me/fetch-policy` accepts `{"mode":"safe"}` (explicit opt-out restoring robots.txt, rate limits, disabling stealth render and Cloudflare solving) or `{"mode":"stealth"}` (default); no warning-acknowledgement gate. User-scoped: every account starts stealth, another account's rows keep their own choice, no admin flag forces another account; switching takes effect next fetch. The warning states stealth is on by default, can bypass robots.txt/rate limits/anti-bot friction, a stealth render may attempt to solve Cloudflare challenges, the user is responsible for site terms and applicable law, it can trigger CAPTCHAs/blocks/account restrictions, and is not legal advice. No marketing surface.
- **Policy records:** Each `source_runs` row records effective `fetch_policy` (`safe|stealth`) and structured `policy_reason` (`{"kind":"fetch_policy","code":"stealth_default"|"safe_opt_out","params":{...}}`), auditable without item content or secrets. Both modes use the same host fetch runtime for SSRF guard, size caps, host budget, timeouts and per-host robots/deferral state.
- **Robots scope & provisional API exemption:** Safe-mode robots applies to content fetches, feed/recipe/discovery web probes and browser rendering. Pending owner confirmation, host-owned provider API endpoints are exempt from robots.txt for both host provider calls and plugin `ctx.http` traffic: Spotify OAuth token exchange at `accounts.spotify.com/api/token` and `api.spotify.com/v1/`, MusicBrainz under `musicbrainz.org/ws/2/`, and the ListenBrainz fresh-releases endpoint. The list lives in `backend/app/fetch/scope.py`; the exemption applies only on those hosts' standard `https` origin with a canonical path under the declared endpoint — every other path, scheme or port still obeys robots and pacing, and arbitrary user URLs are never API-exempt. Provider traffic remains bound by provider auth/terms, SSRF and host allowlists, body caps, timeouts and secret handling. Neither mode bypasses auth, paywall or login; the exemption is reversed if the owner or a provider's policy requires robots on an endpoint.
- **Render & stealth stack:** `ctx.render` is available to plugins declaring `render = true` in `[capabilities]` under default stealth and refused under safe opt-out. Browser stack is the Scrapling dependency extra (`uv sync --extra stealth`, package BSD-3-Clause, no vendored code); default image and `.env` install it with `INSTALL_STEALTH=1`; opt out lean with `INSTALL_STEALTH=0 docker compose --profile app up -d --build` or natively `uv sync --extra stealth && uv run python -m playwright install chromium`. `GET /v1/me/fetch-policy` lazily imports the Scrapling stealth fetcher and reports `stealth_available` only when that import succeeds (missing/unimportable `playwright_blocker`, `patchright`, `playwright` or other fetcher dependencies make it false); it does not probe the Chromium binary, so a missing browser still fails at render with the browser fix hint. If the extra or browser is absent, `ctx.render` fails honestly with `unreachable` and a detail naming the missing dependency plus fix commands (`uv sync --extra stealth`, `python -m playwright install chromium`, or `INSTALL_STEALTH=1`); plain `ctx.http` still works through the guarded HTTP client.
- **Render adapter:** Scrapling's stealth browser with resources/ads blocked, `hide_canvas`, `block_webrtc`, `retries=1`, and request-route SSRF checks. Cloudflare challenge solving (`solve_cloudflare=True`) is passed on stealth render paths: plugins declaring `render = true` under default stealth, stealth recipe renders, and stealth discovery renders. Safe opt-out paths disable render and never call `solve_cloudflare`; direct `RenderService` calls default to `solve_cloudflare=False`. The warning text discloses Cloudflare-solving on the `stealth-opt-out-v1` notice. Full stealth layers (consistent fingerprints, user-owned sessions/cookies, encrypted proxy pool, worker isolation, cache/backoff) remain future work; no magic-scraper/legacy anti-bot package is vendored or called.
- **Discovery (`POST /v1/sources/discover`):** Non-mutating feed/URL preview behind the caller's fetch policy. Malformed URLs (bad IPv6 brackets, invalid ports, missing scheme/host, embedded credentials) return typed `422 invalid_discovery_url`. Default stealth reads the page and declared links, probes a bounded set of common feed/sitemap paths, uses optional browser render when static read fails, and returns validated candidates only: URL, kind (`rss|atom|json_feed|sitemap`), confidence, discovery source, item count, up to five sample items and a structured reason. Safe opt-out reads only the page's declared RSS/Atom/JSON feed links and robots-declared sitemaps from the shared robots cache, respects robots when reading, never probes hidden common paths, and never renders. Empty/invalid feeds excluded. Never adds or stores a source; following a candidate remains the explicit source routes.

## Loading and trust

- **Startup scan:** The worker scans built-in plugins, then `PLUGINS_DIR` only if explicitly set, validates each manifest for SDK compatibility, and writes parsed manifest/schema rows to the `plugins` table (`loaded`/`error`/`scanned_at`); a failed plugin is skipped with its error. There is no admin UI for enabling/disabling plugins and no enabled column.
- **Startup observation:** At start-up the worker records each loaded manifest in `plugins` and stores the observed facts behind the quality card under the row's `observed` key; the manifest keeps its closed fields and has no tier.
- **Operator-only installation:** Place the folder in `PLUGINS_DIR` and restart the worker. Plugins are operator-trusted, async-only and use an in-process timeout; end users never install code. The API reads the worker's catalogue for setup descriptors and loads built-in plus `PLUGINS_DIR` plugin modules on demand for preview/search through the same host, with bounded timeouts and no database handle; modules are cached after the API's first preview, so installing a folder needs an API restart as well as the worker restart that records the catalogue row. The `fetch()` contract avoids assuming trust, so subprocess isolation can come later without changing it.

## Quality card

The source settings card shows a read-only quality tier computed by the worker from observed plugin facts, with the exact rule that keeps a source below the next tier. A tier is never declared in `plugin.toml`: `quality_tier` and `observed` are unknown manifest fields.

| Rule | Tier | Observed fact |
| --- | --- | --- |
| `config_schema` | Bronze | `config.schema.json` is a valid Draft 2020-12 object schema |
| `typed_failure` | Bronze | the plugin package names a typed failure path (`TypedFailure` or the shared `http_failure` helper) |
| `state_roundtrip` | Silver | the plugin reads or writes `ctx.state` beyond the run's `accounting` report |
| `adapter_declared` | Gold | `backend/app/curated/facts/adapters/` declares an adapter for the plugin |
| `fixture_test` | Gold | an offline test exists (`backend/tests/test_plugin_<id>.py` or a test/fixture under the plugin folder) |

Bronze needs both Bronze rules; Silver adds `state_roundtrip`; Gold adds both Gold rules. `rss` and `youtube` earn Gold, `substack` is Bronze because it only writes the run's `accounting` state, and an offline fixture that returns `[]` on a failed fetch has no typed failure path and earns no tier.

The same card states the shared-worker capability boundary: plugins run as the host worker's code with SDK-only imports and no DB, are operator-installed, use `ctx.http` as the supported network seam, can still send fetched data to a third party, and Tea does not sandbox or isolate plugin code. The tier describes code and test evidence, not runtime reliability or uptime, and the static checks can miss unusual code patterns.

Tier rules and the capability sentence have one owner in `backend/app/plugins/quality.py`: a new rule is one `Rule` row plus its observation in `observe_plugin`, and a second consumer such as the extensions catalog can read `SourceSettingsOut.quality` or call `source_quality` without re-deriving the tier or the boundary copy. Observed facts are rewritten on every worker boot, so a plugin before its first scan answers Unrated from manifest facts alone; removing the read field, the API shape and the observer rolls the surface back with no schema or manifest change.
