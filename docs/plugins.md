# Plugins and ingestion

A plugin is a folder with `plugin.toml` and a Python module; first-party and third-party plugins share one structure. The SDK is `app.plugins.sdk` (version 1.7.0) plus the shared plugin helpers `app.plugins.feedparse`, `app.plugins.feedpages`, `app.plugins.fullstory` and `app.plugins.recipe`. Plugins stay behind the SDK boundary, never import each other or app internals.

`make ext` is the front door for source plugins: `ARGS="list"` lists every plugin, `ARGS="new source <id> --dir plugins"` scaffolds a first-party plugin from the checked recipe (`--dir <plugins-dir>` for an operator folder), and `ARGS="check [<folder>]"` checks one folder or the whole repo offline. The full contract and finding codes live in [extension seams](extension-seams.md).

The user-facing **Extensions** catalog and package/capability model are in [extensions](extensions.md). Source plugins currently appear there as source capabilities derived from their loaded manifest; the manifest itself does not declare capability packages yet.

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
capabilities = ["render"]     # optional: plugin may call ctx.render (closed set: render)

[config]                      # JSON Schema Draft 2020-12; drives settings UI + API validation
schema = "config.schema.json" # fields may be "secret": true or "readOnly": true

[auth]                        # optional connected account
provider = "spotify"          # only provider so far
```

A `secret: true` field is write-only and stored encrypted (key from `SECRETS_KEY`); the API reports only whether it is set and never echoes it. **Identity is data in `config.schema.json`:** every top-level property marked `"readOnly": true` is an identity key, and those keys alone feed `config_hash`. Changing an identity value is a different source; changing any other property is a setting. The schema must declare at least one identity field, and each one must be listed in `required` (or have a `default`) and must not be `secret`; otherwise the worker refuses the plugin at manifest load with `missing_identity` or `bad_config_schema` and records it as skipped. No backend file names a plugin's identity keys. A catalog schema without an identity field answers `422 plugin_identity_missing`; a config missing an identity key answers `422 invalid_config` with `{field, code: "required"}`.
`[auth]` sources carry `connection_id`; the host loads the connection through the source's owner, refreshes tokens and passes `access_token` per call only. A connection needing sign-in fails as `auth_required`; the provider being down is `unreachable`.

`consume_follows = true` opts a source into read-only host injection of the owner's canonical `music_follows` rows as `ctx.follows` (a frozen `tuple[FollowedArtist, ...]`; SDK 1.7.0). A plugin without the flag receives `()`. The injected list is user-scoped and carries MBID, name and disambiguation only; it is not part of source identity or `config_hash`. Host storage, import and the two consumers are in [music follows](music-follows.md).

First-party plugins live in `plugins/`; `make ext ARGS="list"` prints the current ids, docs, identity and settings (the declarative recipe is data; no code install). They produce `article@1`, `video@1`, `event@1` and `album@1` items; `music_releases` reads injected follows keylessly and declares `materials.json` deck, while `concerts` reads the same follows through `watch = "follows:artists"`.

### Add a configured operator plugin

Copy the three files of an existing folder (for example `plugins/all_events/`) into `PLUGINS_DIR/<id>/`, rename `id` in `plugin.toml` and the module folder, and mark the fields that identify a source `"readOnly": true` in `config.schema.json`:

- `plugin.toml`: `id`, `name`, `version`, `sdk`, `produces`, and `[config] schema = "config.schema.json"`.
- `config.schema.json`: one or more `readOnly` identity properties (in `required` or with a `default`), optional settings, optional `secret` strings, `additionalProperties: false`.
- `<id>/__init__.py`: `async fetch(ctx, config) -> FetchResult` (the SDK in `app.plugins.sdk`).

Restart the worker so it records the manifest in `plugins`, then `POST /v1/sources/plugin` creates and follows the source with no edit under `backend/app`. The worked example is `backend/tests/fixtures/plugins/board_demo/` (two identity keys, one setting) exercised end-to-end by `backend/tests/test_plugin_identity_contract_db.py`. Focused rules: `uv run pytest backend/tests/test_sources_identity_rules.py backend/tests/test_plugins_manifest.py`; with the test database, `uv run pytest backend/tests/test_plugin_identity_contract_db.py`.

## Interface

`async fetch(ctx, config) -> FetchResult`: a list of items or a typed failure. `ctx` provides:

- `ctx.http`: the shared fetch client — the only route to the network.
- `ctx.render(url)`: worker-only opt-in stealth render for pages `ctx.http` cannot reach. A plugin must declare `capabilities = ["render"]` and the source owner's account must have acknowledged the stealth warning; otherwise the call is a typed `unreachable` refusal. One call is one browser launch; budget is the plugin's `timeout_s`.
- `ctx.scrape(recipe)`: host-owned selector resolver; recipes and plugins never import Scrapling.
- `ctx.state`: small per-source persisted state (ETag, cursor, last-seen ID).
- `ctx.log`, `ctx.now`.
- `ctx.follows`: read-only canonical followed artists (empty unless the manifest sets `consume_follows = true`).

Plugins have no database access. Shared feed parsing lives in `app.plugins.feedparse` (`parse_feed`, body blocks, `http_failure`, `with_body_html`), paged-feed addresses in `app.plugins.feedpages`, full-story fetching in `app.plugins.fullstory`, and declarative recipe parsing in `app.plugins.recipe`.


## Items

An item is `{type, schema_version, external_id, title, url, published_at, payload, length_hint}`.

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

`item_versions.content_hash` hashes the fields in `app.core.ingest_versions.STABLE_FIELDS`; everything else is volatile until declared. The allowlist covers the envelope fields and the payload keys facts read: `source_name`, `language`, `story`, `description`, `coverage`, `topics`, `open_at`, `paywall`, AllEvents event fields, AniList episode/entry/credit/ranking keys, web-recipe method fields, music release fields (`artist`, `artist_mbids`, `release_group_mbid`, `release_mbid`, `primary_type`, `secondary_types`, `release_date`, `first_release_date`), and `video` without volatile `stats` and channel counters (`subscribers`, `videos`, `views`). A change in any of them appends a version; a `video.stats`/counter or tracking-only change does not.

`app.services.ingest_store.CONTENT_HASH_VERSION` tracks the rule (currently 7). Changing the allowlist appends one version on next fetch when the new hash differs; nothing rewrites stored rows.

## Sources and configuration

Source creation is one discriminated `POST /v1/sources` body (`type: feed|substack|plugin|recipe`) with shared `profile_id`/`verify`/`tags` fields; the old per-type add routes and the `PUT /v1/sources/tags` bulk route are retired with no aliases. The API validates plugin configuration against `config.schema.json`, refuses secrets in plain config, applies schema defaults and returns `404 plugin_unknown` for an unknown plugin and `422 invalid_config` for invalid config. With `verify` (default) the first worker fetch runs within the plugin's `timeout_s`: a failed first fetch removes the source unless the failure is `unreachable`, `timeout` or `rate_limited`, which keeps it marked failing for later retry. [openapi.json](../openapi.json) owns the source and plugin routes and fields. Safe fetch is the default and respects robots.txt; SSRF and network bounds remain hard.

## Fetch layer and failures

The shared fetch layer enforces timeouts, size caps, SSRF protection (private, loopback, link-local and metadata ranges are rejected; every redirect hop is checked and each connection resolves once and connects only to the validated public addresses, so DNS rebinding cannot redirect it; the render browser checks its entry URL, final URL and every request route against the same rule), and a per-host budget: token bucket `HOST_BURST = 8`, `HOST_RATE_PER_S = 32`, concurrency `HOST_CONCURRENCY = 16`, deferral from `Retry-After` or `Cache-Control: max-age`. A deferred request returns `429` with `Retry-After` and `X-Tea-Host-Budget: deferred`; the plugin queues work and nothing is dropped. Conditional GETs use `ctx.state` (`ETag`/`Last-Modified`); retry/backoff and a shared response cache are not built yet.

### Fetch policy and stealth opt-out

Every account has a persisted fetch policy, default `safe`, read from the account row on each source fetch. Safe mode (the default for all accounts and all sources) uses an honest User-Agent, the guarded HTTP transport, per-host rate limits and robots.txt enforcement: an origin's `robots.txt` is cached and checked before each request, a disallowed path returns a synthetic `403` with `X-Tea-Fetch-Policy: robots-disallowed` without touching the target, 4xx robots means no rules, and unreachable or 5xx robots refuses conservatively. Crawl-delay/Request-rate directives pace requests; concurrent requests to one origin take turns against one paced schedule. Sources in safe mode cannot call `ctx.render`; a browser launch requires the account's explicit opt-out.

Safe-mode robots applies to content fetches, feed/recipe/discovery web probes and browser rendering. **Provisional policy, pending owner confirmation:** explicitly declared host-owned provider API/OAuth directions use the typed `provider_api` transport scope and are exempt from robots.txt; currently that covers the Spotify OAuth token/authorize exchange and `api.spotify.com`, and the MusicBrainz API used by music-follows import. Provider traffic remains bound by provider auth/terms, SSRF and host allowlists, body caps, timeouts and secret handling. Arbitrary user URLs are never API-exempt, and a content fetch for any host still obeys robots and pacing in safe mode. An acknowledged stealth opt-out never bypasses auth, paywall or login; the exemption is reversed if the owner or a provider's policy requires robots on an API endpoint.

`GET /v1/me/fetch-policy` returns the current mode, the versioned warning text, the acknowledgement timestamp, a structured policy reason, and whether the optional stealth engine is installed. `PUT /v1/me/fetch-policy` accepts `{"mode":"safe"}`, or `{"mode":"stealth","acknowledge_warning":true,"warning_version":"stealth-fetch-v1"}`; stealth without the current acknowledgement is `422 stealth_acknowledgement_required`. Choosing safe clears the acknowledgement. The setting is user-scoped: another account's rows keep the safe default, and no storage default or global flag enables stealth. Switching an account back to safe takes effect on its next fetch. The warning states that stealth can bypass robots.txt, rate limits and anti-bot friction, that the user is responsible for site terms and applicable law, and that it can trigger CAPTCHAs, blocks or account restrictions; it is not legal advice. There is no marketing surface and no admin default for it.

Each `source_runs` row records the effective `fetch_policy` (`safe|stealth`) and a structured `policy_reason` (`{"kind":"fetch_policy","code":"safe_default"|"stealth_opt_out_acknowledged"|"safe_fallback_unacknowledged","params":{...}}`), so a run can be audited without item content or secrets. The source fetch uses the safe shared client or, only after acknowledgement, a stealth client without robots enforcement but with the same SSRF guard, size caps, host budget and timeouts. `ctx.render` is available only to plugins declaring `capabilities = ["render"]` and only on an opted-in account; the browser stack is the optional Scrapling dependency extra (`uv sync --extra stealth`, package BSD-3-Clause, no vendored code, no browser downloaded by package install). If the extra or browser is absent, `ctx.render` fails honestly with `unreachable` and detail `stealth engine unavailable: scrapling[fetchers]`; plain `ctx.http` still works through the guarded HTTP client. The render adapter uses Scrapling's stealth browser with resources/ads blocked and request-route SSRF checks; it does not auto-solve CAPTCHAs in this phase. Full stealth layers (consistent fingerprints, user-owned sessions/cookies, encrypted proxy pool, consent-based CAPTCHA hooks, worker isolation, cache/backoff) are designed in the lane report and remain opt-in work; no magic-scraper/legacy anti-bot package is vendored or called.

`POST /v1/sources/discover` is a non-mutating feed/URL preview behind the caller's fetch policy. Malformed URLs (bad IPv6 brackets, invalid ports, missing scheme/host, embedded credentials) return typed `422 invalid_discovery_url`. It reads the page and its declared RSS/Atom/JSON feed links and robots-declared sitemaps in safe mode, respects robots when reading them, and never probes hidden common paths. On an opted-in stealth account it also probes a bounded set of common feed/sitemap paths, uses the optional browser render when the static read fails, and returns validated candidates only: URL, kind (`rss|atom|json_feed|sitemap`), confidence, discovery source, item count, up to five sample items and a structured reason. Empty or invalid feeds are excluded. It never adds or stores a source; following a candidate remains the explicit source routes.

Every ingest writes a `source_runs` row: status `ok|partial|failed`, typed error (`timeout`, `unreachable`, `refused`, `not_found`, `parse_error`, `auth_required`, `rate_limited`, `plugin_crash`, `schema_violation`), duration, counts and a safe `error_detail` (never item content or secrets). `refused` means the host refused the request and waiting will not help; an unclassifiable status is `refused`, never `unreachable`. Invalid items are dropped and counted, making the run `partial`; repeated failures back off. A plugin crash affects only its own source.

## Loading and trust

At worker start the worker scans built-in plugins, then `PLUGINS_DIR` only if explicitly set. It validates each manifest for SDK compatibility and writes parsed manifest/schema rows to the `plugins` table (`loaded`/`error`/`scanned_at`); a failed plugin is skipped with its error. There is no admin UI for enabling/disabling plugins and no enabled column.

Plugin code installation is operator-only: place the folder in `PLUGINS_DIR` and restart the worker. Plugins are operator-trusted, async-only and use an in-process timeout; end users never install code. The `fetch()` contract avoids assuming trust, so subprocess isolation can come later without changing it.
