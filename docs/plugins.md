# Plugins and ingestion

**TL;DR:** source of truth for plugin manifests, the SDK, the shared fetch layer, the trust model, failure handling and source configuration; first-party and third-party plugins share one structure.

> Source of truth for: plugin manifest, SDK, shared fetch layer, trust model,
> failure handling, source configuration.

A plugin is a folder with a manifest and a Python module. First-party plugins
(`rss`, `substack`) have the same structure as anything in `PLUGINS_DIR`.

## 1. Manifest

``` toml
# plugin.toml
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"            # contract version it targets
produces = ["article@1"]      # item types + schema versions
data_class = "public"         # "public" | "personal"          (reserved)
timeout_s = 30                # the fetch budget, enforced by the host

[config]                       # JSON Schema: validates JSON config and drives the settings UI
schema = "config.schema.json"  # fields may be marked "secret": true or "personal": true

[auth]                         # optional: the outside account the host signs the plugin in with
provider = "spotify"           # the only provider so far (docs/adr/0118)
```

`[auth]` means the plugin reads a **connected account** instead of public data.
The source's config carries the account as `connection_id` (a read-only
identity field). At each fetch the worker loads that connection **through the
source's owner**, refreshes the access token if it is about to expire, and
passes `access_token` in the config for that call only. The plugin never sees
the refresh token or the app's secret, and the token is never stored in the
source. A connection that needs signing in again fails the source
`auth_required` without calling the plugin; the provider's account service
being down is `unreachable`. If the provider returns `401` during the fetch,
the host forces one token refresh and retries that fetch once; a second `401`
or any other authentication failure is `auth_required`. See docs/adr/0118 and
docs/connect-spotify.md.

`config.schema.json` (JSON Schema, Draft 2020-12) is the contract for a
source's settings (docs/adr/0014). It generates the settings form, drives
the JSON editor's live validation, and the API validates every save against
it. An invalid schema skips the plugin at load (`bad_config_schema`). Two
annotations on top-level properties:

- `"secret": true` — a string, write-only (§4).
- `"readOnly": true` — identity: shown, never changed. Every field that
  feeds `config_hash` must be read-only (docs/adr/0013), so an edit is never
  "a different source".

## 2. Interface

One function, `async fetch(ctx, config) -> FetchResult`. A result is a list of
items or a typed failure. `ctx` provides:

- `ctx.http`: the shared fetch client.
- `ctx.render(url)`: a stealth render of a walled page (ADR-0036). Returns
  `RenderedPage {html, final_url, status}`. Worker-only; one call is one
  browser launch (a cold render of the walled target measures ~20s with
  subresources off, ADR-0036), so use it for sources `ctx.http` cannot reach
  and keep it out of hot paths. The host gives it the plugin's `timeout_s`
  as the budget; the entry-point SSRF guard is the caller's URL only, not
  every redirect.
- `ctx.scrape(recipe)`: the host-owned selector resolver (ADR-0069). It
  fetches through `ctx.http` or `ctx.render`, then returns
  `ScrapedPage {url, status, items}`. Recipes and plugins never import
  Scrapling.
- `ctx.state`: a small per-source value persisted between runs (ETag, cursor,
  last-seen ID), so fetches are incremental. The host reads it from
  `source_state.state` and writes it back after the fetch.
- `ctx.log` and `ctx.now`.

Plugins have **no database access**.

The SDK is `app.plugins.sdk` (the types above) plus `app.plugins.feedparse`
(SDK 1.2): shared RSS / Atom parsing — `parse_feed`, the body-block
converter, and `http_failure` for feed status codes; SDK 1.3 adds
`with_body_html`, which rebuilds an item from a fuller copy of the post.
Plugins import the SDK, never each other, so code two plugins need lives here
(docs/adr/0043, 0044).

The SDK version history, newest first. Every step is additive, so an existing
manifest's `sdk = ">=1.0,<2.0"` still matches all of them:

- **1.6.0** — `payload.source_name` (§3; ADR-0095 §2).
- **1.5.0** — `ctx.scrape` and the typed recipe page (ADR-0069).
- **1.4.0** — the `refused` failure kind: one more value in the closed set, not
  a new member (ADR-0061).
- **1.3.0** — `feedparse.with_body_html` (ADR-0044).
- **1.2.0** — `app.plugins.feedparse` joined the SDK (ADR-0043).
- **1.1.0** — the `ctx.render` member (ADR-0036).

**First-party plugins.**

- `rss` — any RSS / Atom feed.
- `substack` — a Substack publication's feed. It asks Substack's archive
  endpoint (`/api/v1/archive`) what each post costs and stores that on the item
  (`payload.paywall`, §3.2). The paper prints only a body it can prove is whole,
  so a paid preview never prints; with the reader's own login (`session_cookie`,
  a write-only secret), paid posts they subscribe to come in full from
  `/api/v1/posts/<slug>` and do print. Unless the source sets `include_paid`,
  proven paid posts are not stored at all. A refused login fails the run as
  `auth_required` (docs/adr/0043, 0044, 0061, 0070). A source may also follow
  a writer's profile, `https://substack.com/@<name>`: each fetch asks
  Substack's public profile which publication it writes (`primaryPublication`)
  and reads that feed (docs/adr/0077).
- `anilist` — one public AniList user, through AniList's public GraphQL API
  (no key). New episodes of the shows on their Watching list, a daily
  "Coming up on your list" box, and trending anime and manga, all `article`
  items; each part is a setting. An aired episode states the reader's progress
  as numbers beside its prose (§3.3). Adult titles
  are never printed; a private profile fails as `auth_required`
  (docs/adr/0045).
- `youtube` — one YouTube channel or playlist (a video link follows its
  channel), one `video` item per video with everything YouTube says about it
  under `payload.video`. The public feed needs no setup; an optional
  `api_key` (a write-only secret) reads the YouTube Data API for length,
  comments, tags, category, live status, captions and channel stats. A feed
  404 is `unreachable` (YouTube's feed has on-and-off outages); a refused key
  is `auth_required`; a spent quota falls back to the feed (docs/adr/0046).
  **The category is the one fact only the key states.** The feed's 20 elements
  (measured on a live channel feed, 2026-12-01) carry no category; the Data API
  refuses a keyless read (`403 forbidden`); and the watch page does state
  `playerMicroformatRenderer.category` — at about 1.5 MB a video, which is
  some 304 MB for the 203 videos of one real night. A keyless source therefore
  states no category, and the **channel** is the grouping key that costs
  nothing: every video states its channel (203 of 203), and the paper's facts
  carry it as the item's creator.
- `google_news` — one Google News topic (World, U.S., Business, Technology,
  Entertainment, Sports, Science, Health) or search, in a chosen country
  `edition`, from Google News's public RSS. One `article` headline per story:
  the outlet line and the related coverage Google clusters with it are the
  body; everything else is under `payload.news`, plus `payload.coverage`
  and `payload.language` (§3). Google's feed has no article
  text, and its links reach the publisher only in a browser (docs/adr/0078).
- `spotify` — one connected Spotify account, through the Web API and the `[auth]`
  block above (ADR-0118). New releases from the artists the account follows,
  and new episodes of the podcasts it has saved; one `article@1` item per
  release or episode, linking to its `open.spotify.com` page. Requests are
  capped (artists, 50 saved shows, four at a time) so a fetch stays inside the
  timeout and Spotify's rate limit. A refused token fails the run
  `auth_required`; one artist or show that cannot be read is left out.
- `web_recipe` — a declarative web adapter (ADR-0069). Its config is a JSON
  recipe: `url`, `mode` (`http` or `render`), `items`, `fields` and `limit`.
  `title` and `url` are required fields; `body`, `summary`, `author`, `image`,
  `published_at` and `external_id` are optional. The host resolves the
  selectors and the plugin maps the fields to `article@1`. Users can add this
  source without installing code.

## 3. Items

Items use an open envelope:
`{type, schema_version, external_id, title, url, published_at, payload,
length_hint}`.

First-party types (`article`, `release`, `status_event`) are a typed
discriminated union in the OpenAPI schema. Unknown types, such as a type from a
dropped-in plugin, render through the generic fallback, so plugin types need no
frontend rebuild.

**An item may carry its own time axis.** A type names the payload key that
holds it (`app.core.itemtime`; today only `event` → `payload.starts_at`).
The composer then ages that item by when it *happens*, not by when it was first
fetched: an event three weeks out stays inside every section window until it
starts, and a `soonest_first` section orders upcoming events by their start.
A value that is not a timezone-aware ISO 8601 string is ignored, so
a drifted payload never breaks the pool.

**`length_hint`** is `{ kind: "words" | "duration", value: number }`. Plugins
populate it when the source provides the data — word count for text, duration
in seconds for audio and video. The composer uses `length_hint` for pagination
measurement; items without it are measured conservatively (see
`docs/composition-engine.md`).

**`payload.open_at`** may be `"source"` when the source URL is where the full story is read, even if the payload has a summary. The reader opens a valid HTTP(S) item URL in a new tab. A missing or unrecognised value uses the in-paper reader; video and audio retain their platform behavior. This is an item fact, not a plugin-ID or URL-host rule (ADR-0144).

**`payload.source_name`** is the publisher's own words for itself: a feed's
`channel`/`feed` `<title>`, or a YouTube channel's title (SDK 1.6.0, ADR-0095
§2). A plugin that knows the name writes it on **every** item it returns; a
plugin that does not states no name and writes no key. The key is additive, so
every existing manifest's `>=1.0,<2.0` range still matches. The host lifts the
first non-empty `source_name` of a successful run onto the source row
(`sources.stated_name`), and every surface prints it as the source's name. A
plugin never writes the row itself, and the host owns the lift.

**`payload.language`** is the language the source states: RSS
`channel/language`, Atom `xml:lang` (an entry's own attribute overrides the
feed's), and Google News's channel `<language>`. The value is trimmed, capped
at 35 characters and limited to RFC 5646-like characters; when the source states
nothing usable the key is absent and facts never assume English. The facts
builder reads it into `ItemFacts.language`; no page rule consumes that fact yet.

**`payload.coverage.position`** is the item's 1-based place in the feed the
source returned, written by Google News before it sorts by date and applies its
limit. It sits beside `outlets` in the existing `Coverage` shape; the date
sort does not renumber it.

### 3.2 A paywall claim

A paywalled item type says what the source charges for the post, and whether the
stored text is all of it, under `payload.paywall` (ADR-0070):

``` json
{"state": "free" | "paid" | "unverified",
 "body":  "full" | "preview" | "unknown",
 "audience": "<the source's own word, or null>"}
```

`state` is the classification, `body` is the printability fact, and `audience`
is evidence that decides nothing. **The paper prints only `body: "full"`** — a
free post, or a paid post the reader's own login read in full. A "full" paid
body is only claimed when the signed-in read carried **more text than the feed
did**: the endpoint serves the anonymous preview or the whole post, so a login
accepted but not entitled to the publication gets the preview back and the claim
stays `preview`. A preview is half a story and an `unknown` body is a post whose
proof was lost; neither prints. A claim that is present but unreadable — an
explicit `null`, a string, a pair of values nobody defined — is refused too,
while an **absent** key is "this type has no paywall". The rule lives in
`app.core.paywall` and is applied at the pool, at the measure step and at
the edition read. The claim is part of the content hash, so a change in it
appends a version (docs/adr/0070).

The key is **absent** on a type with no paywall, so no other plugin needs to
write it. A plugin that can meet a paywall writes these exact keys and values;
`backend/tests/test_plugin_substack.py` parses them back with
`app.core.paywall`, so the writer and the reader cannot drift.

**The `longform` type tag** marks items above roughly 1500 words or 20 minutes.
It is populated by the plugin when the source's metadata supports the estimate,
and left absent otherwise. Sections may select on `types: ["longform"]`;
absence is not an error.

### 3.3 An AniList episode's numbers

AniList is the only source that states the reader's own progress, and the engine
ranks on it: the next episode of a show the reader is caught up on is the
decision's strongest continuity signal (ADR-0088 §6b).
The prose stays as it was — "Episode 7 of 12 aired Sat 15 Nov · 18:00. You've
watched 6." — and the same facts are written beside it:

``` json
{"media_id": 151807, "episode": 7, "of": 12, "watched": 6,
 "aired_at": "2026-11-15T18:00:00+00:00"}
```

`of` is absent when AniList states no total. `watched` is always written on an
episode item, `0` included, so "not started" and "unknown" cannot be confused;
`aired_at` is the instant the prose rounds to a weekday. The "Coming up on your
list" box adds `payload.next`, one `{media_id, episode, airs_at}` per episode it
lists, in airing order — an alert ahead of an episode is a fact too.

The keys are additive, so every manifest's `>=1.0,<2.0` range still matches. The
facts builder reads them first and falls back to the address (`?episode=N`,
`/anime/<media_id>`) and the sentence (`of <total>`, `You've watched <n>.`) for
versions stored before them. `ItemFacts.watched` states the count, bounded by
`of` where the total is known. Because the keys are inside the payload, an
already-stored episode gains one version on its next fetch.

### 3.4 The credits AniList states

A one-sheet states its studio and its title in the work's own script, and it states
nothing it does not know. AniList states both, and the episode item carries them:

``` json
{"titles": {"english": "Black Clover Season 2", "native": "ブラッククローバー 第2期"},
 "studio": "Studio Pierrot"}
```

**`titles`** holds the variants the source gave, in english/romaji/native order; a
variant it does not give is absent. **`studio`** is the studio AniList itself calls the
main one — the query asks `studios(isMain: true)` and takes the first node flagged
`isAnimationStudio` — so the name is the source's statement, not the first name in an
undocumented list. A producer (`isAnimationStudio: false`) is not a maker and states no
studio; a co-production states the first main studio the source lists. Both keys are
absent when the source states nothing, and both reach `ItemFacts.native_title` and
`ItemFacts.studio`.

The same keys travel on a **coming-up row** (`payload.next[]`) and on a **trending
title**, so a box's row and a card state the credits a page prints. A version stored
before this change states neither and gains them on its next fetch.

### 3.1 Body extraction

A feed body often carries the whole page: a promotion before the story, a
gift-subscription box after it, affiliate links between paragraphs. The RSS
plugin runs the plain conversion first, then asks the extractor which *text*
belongs to the article, so promotional boilerplate never reaches a stored item
version.

- **The extractor decides text, not structure.** Its own block output is not
  stored: it drops pictures (a real Substack body of five images came back with
  none) and can drop sections. The plugin keeps the plain conversion's blocks —
  order, pictures, lists, quotes — and prints a text block only when its opening
  appears in the extracted article. A picture always survives.
- **An `image` block may carry `width` and `height`.** They are optional and
  today the RSS plugin does not set them; the page falls back to the `WxH` in
  the source URL, and prints a picture by its size class (a divider as a line, a
  small picture at its own size, a photograph across the story's measure). The
  six block kinds are unchanged.
- Extraction is best-effort and never loses text. It is skipped for short bodies
  (under 200 visible characters), which are article fragments with nothing to
  strip. It is also rejected when the trim keeps less than 60% of the text the
  plain converter sees; the plain conversion is then used instead.
- **A block keeps its anchor's evidence beside its text.** The text is exactly
  what it printed before; a block whose HTML carried links also carries
  `links: [{text, href, standalone, at}]`: the anchor's text, the target as the
  source wrote it (no query string is stripped and no target is rewritten),
  whether the block is nothing but that link, and the anchor's character offset
  in the text. **A link is not a verdict.** An inline citation, a link to another
  article and a sponsor's link line carry the same shape at this layer, and no
  rule excludes, labels or scores a block because it holds a link — suitability
  is a separate decision on this evidence (ADR-0010 amendment 01). The field is
  inside `body`, so it is inside the content hash: an item's first re-fetch after
  this lands appends one version, and a changed target appends another (§3.2's
  reasoning about the paywall claim is the same rule).
- **A paragraph that is only a link keeps its words.** The extractor is asked for
  text, and it treats a paragraph whose whole text is a link as chrome: it removes
  the anchor *and its text*, in every mode, so a promo link line never became a
  block (ADR-0010, `TASK-DK0279`). It now reads a copy of the page whose anchors
  are flattened to their text (`feedparse._links_as_text`). That copy is the
  extractor's input only: the plain conversion still reads the real HTML, so the
  block keeps its `links` evidence, and nothing is printed from the copy. A
  paragraph with one word beside the link was never affected, and the logo/nav,
  promo strip and footer are still dropped by the extractor's own model.
  **Material stored before this change keeps the older blocks** — extraction runs
  before an item is stored and cannot rewrite a version that exists.
- **A paragraph set entirely in bold is a subhead**, not copy. Newsletters write
  section titles that way (`<p><strong>1 — Sacred margins</strong></p>`), and the
  block set has headings, so the page can set them apart instead of printing one
  wall of type.
- The extractor is pinned to a major version, because its heuristics change
  between releases and item versions must stay stable.
- Extraction runs in the plugin, before the item is stored. It cannot rewrite a
  version that already exists.

### 3.5 Content hash

`item_versions.content_hash` hashes the fields in
`app.core.ingest_versions.STABLE_FIELDS`; everything else is volatile until
declared. The allowlist covers the envelope fields and the payload keys the
facts builder reads: `source_name`, `language`, `story`, `description`,
`coverage`, `topics`, `open_at`, `paywall`, AllEvents event fields,
AniList episode, entry, credit and ranking keys, web-recipe method fields, and
`video` without its volatile `stats` and channel counters (`subscribers`,
`videos`, `views`). A change in any of them appends a version; a `video.stats`,
`video.channel` counter or tracking-only change does not. Facts metrics read
from `video.stats` refresh only when another field appends a version.

`app.services.ingest_store.CONTENT_HASH_VERSION` tracks the rule (currently
6). Changing the allowlist appends one extra version to an existing item on its
next fetch when its new hash differs (any newly hashed value is present); nothing
rewrites stored rows, and rows that stay equal keep their old version.

## 4. Sources

A source is a plugin ID plus config JSON, optional schedule override, tags,
enabled flag and plugin `state`.

Secrets live in a separate encrypted column (key from `SECRETS_KEY`). Secrets
are write-only through the API: it reports only whether each one is set, and
validation errors never echo a value. Ingest decrypts them into the config
of the plugin that declared them (docs/adr/0014). Export strips them. Declarative sources
("this RSS feed", "this CSS selector on this page") are just config for
first-party plugins. Users never submit code.

### 4.1 Adding a configured source

`POST /v1/sources/plugin` takes a plugin ID, a config document and a name.
Creation carries the same guards as an edit (`validate_create`): a
`"secret": true` field is refused in the plain config (it belongs in the
encrypted column), absent fields take their schema default, and the document
must satisfy `config.schema.json` before any row is written. An unknown plugin
is `404 plugin_unknown`.

With `verify` (the default) the request queues one worker fetch and waits up to
the plugin's own `timeout_s` (plus margin, capped): a first fetch that fails
removes the source and the request is refused with a typed reason — the same
guarantee as adding a feed. A **configured plugin's first fetch may hold
nothing**: an events listing on a quiet day is a normal answer, so an empty
result keeps the source (a feed that holds no print-ready article is still
refused). Nor is **a site that did not answer** a wrong link: a configured
plugin source whose first fetch fails as `unreachable`, `timeout` or
`rate_limited` is kept, unchecked and marked failing, and fetched again later
(ADR-0046: YouTube's feed has outages of hours, and its API key can only be
set on a source that exists). Feeds and Substacks stay strict: there an
unreachable host is most often a mistyped one.

Read-only identity fields (an all_events city slug) can only be set there: the
settings card shows them read-only, so creating the source is the only place
they can be set. The setup card takes the identity from the schema's first
`readOnly` property, so a second configured plugin needs no frontend change.
`all_events` is the first configured plugin: one source per city, rendered
through `ctx.render` (ADR-0036). `anilist` is the second: one source per
AniList username, stored lowercase (AniList names are case-insensitive).
`youtube` is the third: one source per channel or playlist address, in one
canonical form the setup card writes from any YouTube link. `google_news` is
the fourth: one source per topic or search (`topic:TECHNOLOGY`,
`search:climate change`); the edition is a setting, so changing it keeps the
source.

The catalog the client builds that form from is `GET /v1/plugins`: every loaded
plugin with its name, version, config schema, `timeout_s` and `auth_provider`
(`null` unless the manifest has `[auth]`).

## 5. Shared fetch layer

The shared fetch layer is the only route to the network. It does the
following:

- Sets timeouts, response size caps, and a **per-host budget** (ADR-0091 am. 03):
  a token bucket (`HOST_BURST = 8`, `HOST_RATE_PER_S = 32`), a concurrency cap
  (`HOST_CONCURRENCY = 16`), and a deferral window from `Retry-After`
  (seconds or HTTP-date) or `Cache-Control: max-age`. A deferred request is
  answered `429` with `Retry-After` and `X-Tea-Host-Budget: deferred` — a return
  flag, never an exception; the plugin queues the work, nothing is dropped.
- Blocks SSRF. It rejects private, loopback and link-local ranges. It checks
  after DNS resolution and again on every redirect.
- Conditional GETs are a plugin's own `ctx.state` (store the exact `ETag` /
  `Last-Modified` bytes, send `If-None-Match` / `If-Modified-Since`); retry with
  backoff and a shared response cache are not built yet.

## 6. Failure handling

Every ingest writes a `source_runs` row. The row records the status (`ok`,
`partial`, `failed`), a typed error (`timeout`, `unreachable`, `refused`,
`not_found`, `parse_error`, `auth_required`, `rate_limited`, `plugin_crash`,
`schema_violation`), the duration and the counts. The row also records a short
`error_detail` note (`http 400`) so a card can name the evidence. The detail
never holds item content or a secret (§13).

The kind says whose problem it is. `unreachable` means the network or the host
failed, so the same request can work next time. `refused` means the host
answered and refused the request: the address is right, the request is what it
will not take, and waiting changes nothing. `auth_required` is a wall,
`rate_limited` is politeness, and `not_found` is a missing address (ADR-0061).
A status we cannot classify is `refused`, never `unreachable`.

An advisory lookup is not a failure of the source. When a plugin cannot read
metadata it only uses to improve a run (the Substack archive says which posts
are paid), the run keeps what it did read and logs the loss with `ctx.log`.
The filter may remove an entry it can prove is unwanted. It may not remove one
it cannot prove.

Items that fail validation are dropped and counted. This makes the run
`partial`. Repeated failures back the source off and mark it degraded. The
composer then renders that source's slot as "unavailable" with the reason. A
plugin crash never affects other sources or the run.

## 7. Loading

At worker start, the worker scans built-in plugins first. It then scans
`PLUGINS_DIR`, and only when that directory is explicitly enabled. Hosted
deployments leave it unset. The worker validates each manifest for SDK
compatibility and writes it to the `plugins` table, parsed config schema
included, so the API can build the settings UI without importing plugin code.
A plugin that fails to load appears in the admin view and is skipped.

## 8. Installation and trust

Plugin code installation is **operator-only**. The operator places a plugin
folder in `PLUGINS_DIR` on the server filesystem and restarts the worker. The
admin UI shows each loaded plugin with its status, and lets the admin enable or
disable it. The admin UI does not accept code uploads.

Plugins are **operator-trusted**. They are async-only. The MVP applies an
in-process timeout. A plugin that blocks a thread cannot be force-killed
in-process. This is accepted for trusted plugins.

The `fetch()` contract does not assume trust. Moving plugins into subprocesses
or a sandbox later does not change the contract. **End users never install
code.** They install recipes: a URL plus selectors, executed by the host
(ADR-0069). A code plugin is an operator decision; a recipe is a user decision.
