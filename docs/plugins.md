---
governs: backend/app/api/v1/sources.py backend/app/api/v1/source_shapes.py backend/app/api/v1/source_tags.py backend/app/services/sources.py backend/app/services/plugins.py backend/app/plugins/sdk.py
verified: 2026-12-31
---

# Plugins and ingestion

A plugin is a folder with `plugin.toml` and a Python module; first-party and third-party plugins share one structure. Plugins import only the SDK (`app.plugins.sdk` v1.7.0) and shared helpers (`feedparse`, `feedpages`, `fullstory`, `recipe`) — never app internals or each other.

- **Front door:** `make ext ARGS="list"`, `ARGS="new source <id> --dir plugins"`, `ARGS="check [<folder>]"` ([extension seams](extension-seams.md)).
- **Extensions catalog:** User-facing model lives in [extensions](extensions.md).
- **Material offers:** Optional `materials.json` (`{"schema": 1, "materials": {"<item type>": ["<capability tag>", ...]}}`) declares offers for routing ([paper sections](paper-sections.md)). Absence emits `routing.material_undeclared`.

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
consume_follows = false       # optional: inject canonical ctx.follows

[config]                      # JSON Schema Draft 2020-12
schema = "config.schema.json" # fields may be "secret": true or "readOnly": true

[auth]                        # optional connected account
provider = "spotify"          # only provider so far

[capabilities]                # optional capability descriptor
url_extract = true
setup_input = "name"          # name | words | handle_or_link | url | city | connect
render = false                # optional: allow ctx.render

[capabilities.name_search]
mode = "name"                 # name | query
requires = "none"             # none | api_key | connected_account

[capabilities.preview]
name = true
url = true

[credit]                      # optional attribution (opt-in, default-off)
text = "Data from Example"
url = "https://example.org/data"
```

- **Capabilities descriptor (`GET /v1/plugins`):** Exposes `{url_extract, connect, setup_input, identity_keys, name_search, preview, render, auth_kind, auth_requirements}`.
- **Secrets & identity (`config.schema.json`):**
  - `secret: true` fields are write-only and encrypted with `SECRETS_KEY`.
  - Every top-level `readOnly: true` property is an **identity key** feeding `config_hash` (must be non-secret and required or defaulted; else refused with `missing_identity` / `bad_config_schema` / `422 plugin_identity_missing`).
- **`[credit]`:** Opt-in, default-off. Validated at load, frozen into `frozen_sources`, and rendered default-ON once per surface with `rel="noopener noreferrer"` ([reader](reader.md#credits-and-attribution)).
- **`[auth]`:** Sources store `connection_id`; host refreshes tokens and passes `access_token` per call only.
- **`consume_follows = true`:** Injects read-only `ctx.follows` (`tuple[FollowedArtist, ...]`; [music follows](music-follows.md)).

### Add a configured operator plugin

Copy a folder such as `plugins/all_events/` into `PLUGINS_DIR/<id>/`, update `id` in `plugin.toml` and module folder, and mark identity fields `"readOnly": true` in `config.schema.json` (`additionalProperties: false`). Restart the worker so it scans the manifest, then add via `POST /v1/sources/plugin`.

- Worked example: `backend/tests/fixtures/plugins/board_demo/`
- Focused checks: `uv run pytest backend/tests/test_sources_identity_rules.py backend/tests/test_plugins_manifest.py`

## Interface

`async fetch(ctx, config) -> FetchResult` receives `ctx`:

| Attribute | Purpose |
|---|---|
| `ctx.http` | Shared guarded HTTP client — the **only** network path (`make ext` rejects direct HTTP as `direct_http`) |
| `ctx.render(url)` | Worker-only stealth render (`render = true` required; refused under safe opt-out; budget = `timeout_s`) |
| `ctx.scrape(recipe)` | Host-owned selector resolver (plugins never import Scrapling) |
| `ctx.state` | Small per-source persisted state (`ETag`, cursor, last-seen ID) |
| `ctx.log`, `ctx.now` | Logging and clock |
| `ctx.follows` | Read-only followed artists (empty unless `consume_follows = true`) |

Optional entries beside `fetch`:
- `async search(ctx, query: SearchQuery)` — typed name lookup returning safe identity candidates.
- `match_url(value) -> UrlMatch | None` — pure synchronous URL/handle detection (no network).

`POST /v1/sources/preview` (`backend/app/api/v1/source_preview.py::post_source_preview`) previews a URL/handle or `plugin_id` name query without creating a source, run, or item. Returns typed `SourcePreviewOut` with `state`, identity `config`, sample `items`, and structured `reason {kind, code, params}` (per-user rate-limited, cached for credential-free responses).

## Items

Envelope: `{type, schema_version, external_id, title, url, published_at, payload, length_hint}`.

- Unknown types render through the generic fallback (no frontend rebuild).
- Events use `payload.starts_at` (timezone-aware ISO 8601).
- `payload.open_at: "source"` opens in a new tab; `payload.source_name` lifts to `sources.stated_name`.
- `payload.language` keeps RFC 5646-like codes (≤35 chars); never assumes English.
- `payload.coverage.position` records 1-based feed order before date sort.
- `payload.paywall: {state, body, audience}` prints only when `body == "full"`.
- `payload.rows` keeps ordered `{title, ms?}` records in source order (`ItemFacts.rows`).

### Content hash

`item_versions.content_hash` hashes only `app.core.ingest_versions.STABLE_FIELDS` (envelope + fact-read keys; volatile `video.stats` and counters are excluded). `CONTENT_HASH_VERSION` (currently `9`) tracks the rule; changing it appends one version on next fetch without rewriting stored rows.

## Sources and configuration

Four per-type creation routes (no collection-wide add route):

| Route | Key input | Notes |
|---|---|---|
| `POST /v1/sources/substack` | `handle_or_url` | Optional `paper_id`, `verify`, `tags`, `name` |
| `POST /v1/sources/feed` | `url` | Optional `paper_id`, `verify`, `tags` |
| `POST /v1/sources/plugin` | `plugin_id`, `config`, `name` | Retains source on `unreachable`/`timeout`/`rate_limited` during first verify |
| `POST /v1/sources/recipe` | `recipe_id` | Optional `paper_id`, `verify`, `tags`, `name` |

`PUT /v1/sources/{source_id}/tags` replaces a source's channels. Unknown plugin → `404 plugin_unknown`; invalid config → `422 invalid_config`. Full schemas: [`openapi.json`](../openapi.json).

## Taizen art source

`plugins/taizen` is the keyless AniList-keyed anime art source (`anilist_id` identity, `artwork` 0–24, `stills` 0–12; `GET https://taizen.moe/api/v1/anime/{anilist_id}`, `article@1`).

- Preserves cover/cover-xl, banner, clear art, key art, gallery rows, and episode stills with `picture_kind` and credit `Data from Taizen` (`https://taizen.moe`).
- Primary `/logo` stays provenance only (gallery `HDTVLOGO` is offered as `title_card`). No bytes fetched, no cut-out generated.
- Declares `[credit]`, SDK `>=1.7,<2.0`, `url_extract = false`, `render = false`. See [third-party assets](third-party-assets.md).

## Fetch layer and failures

Shared fetch guard (`backend/app/fetch/guard.py`):

- **SSRF protection:** Rejects private, loopback, link-local, and metadata IPs; checks every redirect hop (`MAX_REDIRECTS = 5`); pins TCP connections to validated public IPs (blocks DNS rebinding); browser renders check entry, final, and every sub-resource route.
- **Bounds:** `DEFAULT_MAX_BYTES = 5 MiB`, `DEFAULT_TIMEOUT_S = 10.0 s`.
- **Per-host budget:** Token bucket `HOST_BURST = 8`, `HOST_RATE_PER_S = 32`, `HOST_CONCURRENCY = 16`. Deferred requests return `429` with `Retry-After` and `X-Tea-Host-Budget: deferred`.
- **Run records:** Every ingest writes `source_runs` (`ok|partial|failed`, typed error, duration, counts, safe `error_detail`). A plugin crash affects only its own source.

### Fetch policy and stealth opt-out

| Mode | Behavior |
|---|---|
| `stealth` *(default)* | Browser-like headers + guarded stealth client; may bypass `robots.txt`; enables `ctx.render` and `solve_cloudflare=True` on declared render paths. Same SSRF, size, timeout, and host-budget bounds. |
| `safe` *(explicit opt-out)* | Honest `User-Agent`, `robots.txt` enforced (disallowed → synthetic `403` with `X-Tea-Fetch-Policy: robots-disallowed`), `Crawl-delay` pacing, `ctx.render` and Cloudflare solving disabled. |

- `GET/PUT /v1/me/fetch-policy` reads/sets per-account mode (`{"mode":"safe"}` or `{"mode":"stealth"}`) and reports `stealth_available` (lazy import check; does not probe Chromium binary).
- **Provisional API exemption:** `backend/app/fetch/scope.py` exempts canonical `https` endpoints for Spotify OAuth/API, MusicBrainz `ws/2/`, and ListenBrainz fresh-releases from `robots.txt`.
- **Discovery (`POST /v1/sources/discover`):** Non-mutating preview (`422 invalid_discovery_url` on bad URLs). `stealth` probes common feed/sitemap paths and optional render; `safe` reads declared links and robots-declared sitemaps only.
- **Optional stack:** `INSTALL_STEALTH=1` (default) or `INSTALL_STEALTH=0` lean image; native: `uv sync --extra stealth && uv run python -m playwright install chromium`.

## Loading and trust

- At startup, the worker scans built-in plugins and `PLUGINS_DIR` (if set), validates SDK compatibility, and records rows in `plugins` (`loaded`/`error`/`scanned_at`). Failed plugins are skipped without affecting others.
- Installation is **operator-only** (no web upload, no admin enable/disable UI). Restart both worker (updates catalogue) and API (clears preview module cache) after installing a plugin folder.
- Plugins run in-process with timeouts; the `fetch()` contract keeps the door open for future subprocess isolation.
