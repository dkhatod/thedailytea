# SourceCapture — DESIGN stage (kickoff + design, no build)

**Next:** manager rules the five decisions at the end, then a build stage writes the
AniList plugin diff, the recorded-response fixture, the recipe source config and one
fresh capture. Nothing in this packet has been built. Ground: branch
`feat/composition-overhaul`, tip `8261d4f0`. Per brief, no plugin or product file,
test, doc, harness task, network fetch or corpus write was made in this stage.

## Reading, assumptions and corrections

**Reading of the goal:** give the engine real, typed material for three printed forms
(programme, procedure, ranking). **Goal beyond it:** every form claim rests on a
frozen, hash-recorded real day, so a reviewer can tell source fact from invented fact.

**Assumptions:** "saved corpus" means the untracked JSON under `harness-local/corpus/`;
"today" is the dev database's current pool, not the historical saved days; the dev
account and paper seed from `harness-local/freeze/dk0368_seed.py` are still the ones
the capture tool reads. I checked both assumptions against the live dev DB with
read-only queries (counts and public usernames only; no URL, password or item text
printed). Per protocol, no swarm, inbox or watcher was used.

**The brief is right about the corpora, wrong about the current plugin.** All six
`harness-local/corpus/real/*.json` files predate commit `69d0b55c`; a key scan finds
no `shape`/`episode`/`airs_at`/`steps`/`ingredients` and no recipe. At tip `8261d4f0`
the plugin **already** writes `shape="programme"` on aired episodes
(`plugins/anilist/anilist/__init__.py:400`) and `shape="ranking"` on trending
(`:492`); the schedule box writes `next[].airs_at` (`:432-436`) but no `shape`.
The missing piece for the schedule is the declaration plus art fields, not a new
shape vocabulary.

**Rulings received in this run and carried below:**
1. **UTC instants only.** Payloads and facts hold UTC instants (`airs_at`, `aired_at`).
   The paper converts to the reader's zone at compose, from `users.timezone` today
   and a stored location later. The plugin never converts or assumes a zone. This
   **supersedes** the FormRoute packet's "print `HH:MM UTC`" rule and the plugin's
   current `timezone` config behaviour.
2. **Smart testing.** Only tests that guard changed payload keys; update existing
   plugin tests; one recorded-response fixture; no live network in tests; no broad
   suites; report wall time.

## 1. How saved corpora are made today

### The exact tool

`harness-local/freeze/capture_day.py` (dev-only, psycopg, no new dependency, read-only
against PostgreSQL). Its own docstring gives the command:

```sh
# values come from the owner's shell; never print them
DKT_USER_ID=... DKT_PROFILE_ID=... DATABASE_URL=... \
  .venv/bin/python harness-local/freeze/capture_day.py
```

`main()` (`:90-140`) loops over the hardcoded `WINDOWS` table (`:22-37`), runs `SQL`
or `SQL_LIVE` scoped by `i.user_id = %(user)s` **and**
`profile_sources.profile_id = %(profile)s`, takes `DISTINCT ON (i.id)` latest version
by `fetched_at`, and writes `harness-local/corpus/real/<name>.json`. It prints only
counts and byte sizes; no title, body, URL or secret reaches stdout. Each file is
`schema: 1` with `name`, `blurb`, `window {start,end,pictureless}`, `profile_id`,
`counts`, and `items[]` of
`{item_id, version_id, plugin, source, kind, title, url, published_at,
facts{creator,duration_s,picture_url,picture_px,has_body,picture_blocks}, payload}`.
New payload keys inside `payload` are preserved by this tool without a code change.

The `paper-real-route-base/inputs/` files are **not produced by a harness command**.
`harness-local/agent-workflow/evidence/paper-real-route-base/run_baseline.py:366-372`
makes five symlinks into a staging directory; `ls -l` confirms
`inputs/representative/real/fullstory-2026-11-16.json -> harness-local/corpus/real/fullstory-2026-11-16.json`,
`quiet/...` and `no_image/...` similarly, and the two crowded inputs into
`harness-local/corpus/refetched/`. The generation command in that lane's README is:

```sh
env PYTHONPATH="$WT/backend" TDT_BASELINE_WT="$WT" TDT_BASELINE_OUT="$OUT" \
  TDT_BASELINE_CORPUS=/Users/dkat/Documents/cs/thedailytea/harness-local/corpus \
  harness-local/agent-workflow/memguard.sh 2000 600 \
  /Users/dkat/Documents/cs/thedailytea/.venv/bin/python "$OUT/run_baseline.py"
```

Its `results.json → manifest.corpus_sha256` records both source and measured hashes.

### What the capture needs, and what it does not

- **Needs:** a running PostgreSQL dev DB (`DATABASE_URL` is present in `.env`; host
  verified without printing the value), the dev user id, the dev paper/profile id,
  and items already ingested into that profile. The account and paper exist:
  a read-only query shows user `dk0368`, profile
  `65048c32-cd36-455e-8afb-f4e4a9c769cd`, 24 followed sources over four plugins
  (anilist 4, rss 4, substack 10, youtube 6), user timezone `America/New_York`.
  Four configured public AniList lists exist (`itsac3d`, `dhawk`, `xinil`, `josh`;
  `itsac3d` has 128 stored versions, last fetch 2026-11-22). Credentials for a
  *refresh* are `DKT_PASSWORD` in the owner's shell (`dk0368_seed.py:74`); nothing
  in this stage read or printed it.
- **Does not need:** a running backend, FastAPI, the browser, a new signup, or a
  harness task. The capture is a direct SQL read.
- **Still needs before capture:** fresh items with the new keys. Add the recipe
  source to the dev profile, then run `app.services.ingest.run_ingest` per selected
  source (signature at `backend/app/services/ingest.py:199-209`) so only AniList and
  web_recipe fetch; a full `refresh_profile_sources` over all 24 sources is
  unnecessary and costly. Network ceiling for the build fetch: AniList ≤7 GraphQL
  requests per source (≤28 for four sources), recipe ≤2 (robots + page), each
  AniList source one run, no retries.

### Smallest path to a new frozen day with a hash

`capture_day.py` only accepts names in its hardcoded `WINDOWS`. To avoid editing a
shared dev tool, the build stage writes a small wrapper under this evidence folder
that imports the module, overrides `WINDOWS` with two new entries, and calls
`capture_day.main([name])`. Proposed names and windows:

| name | window | purpose |
|---|---|---|
| `live-2026-11-28` | `(None, None, False)` | crowded live pool; trending + schedule + art |
| `watching-2026-11-28` | 24 h UTC window on capture date, `pictureless=False` | same pool by day, for the existing review naming |

The wrapper is a build deliverable at
`harness-local/agent-workflow/evidence/source-capture/capture_new_days.py`; it writes
only the existing private corpus directory. Then, in this evidence folder:

```sh
shasum -a 256 harness-local/corpus/real/live-2026-11-28.json \
               harness-local/corpus/real/watching-2026-11-28.json
git rev-parse HEAD > MANIFEST.txt   # plus capture time, window, profile id, per-plugin counts
```

If the art lane needs measured pictures, run the existing dev-only recipe
`harness-local/agent-workflow/evidence/quality/backfill_measured.py` from a detached
worktree with `TDT_MEASURED_CORPUS` pointing at an evidence-local directory: it reads
cached picture bytes only (no network) and writes `<name>.json` beside the raw copy.
`review.py:77-79` prefers those measured copies by filename; record both raw and
measured SHA-256. Bundle generation stays the guarded `app.curated.dev.review` route
used by foundation-shots (`HEAVY_SLOTS=1 tools/heavy.sh` + `memguard.sh 3000 600`;
previous run peaked at 1,232 MB and exited 0).

## 2. AniList plugin enhancement — smallest diff

### Query change (exact field lists)

`LIST_QUERY` is unchanged: it only supplies media ids and progress. Both
`AIRING_QUERY` and `TRENDING_QUERY` change their `media { ... }` selection to:

```graphql
media {
  id
  isAdult
  episodes
  siteUrl
  title { english romaji }
  coverImage { large extraLarge color }
  bannerImage
  studios(isMain: true) { nodes { name isAnimationStudio } }
  season
  seasonYear
  nextAiringEpisode { episode airingAt }
}
```

`airingSchedules` already requests `episode` and `airingAt`; keep them. That is the
whole request change: no new query, no new page, no extra request. A GraphQL fragment
for the repeated media block was considered and rejected as more plumbing than two
copied field lists (ponytail: fewer files, no abstraction for one reuse).

### Payload keys emitted

`cover_of` prefers `extraLarge`, falls back to `large` (the hashed CDN path means a
larger URL cannot be derived from a saved one — AniListArt proved this). A new small
`art_of(media, title)` returns the shared art facts only when the source states them:

| key | value | when omitted |
|---|---|---|
| `image` | `{url, alt}`; `url` is `coverImage.extraLarge` else `large` | neither URL is https |
| `banner_image` | `{url, alt}` from `bannerImage` | null/absent |
| `color` | AniList `coverImage.color` string | null/absent |
| `studio` | name of the main studio with `isAnimationStudio: true` | none stated |
| `season`, `season_year` | raw enum / int | null/absent |
| `airs_at` | `datetime.fromtimestamp(ts, tz=UTC).isoformat()` from `nextAiringEpisode.airingAt` | no next episode |

Per item:

- **Aired episode item** (`episode_item`): keep `title,url,summary,published_at,shape="programme",source_name,media_id,episode,watched,aired_at,[of],image`. Add `airs_at` (same UTC instant as `aired_at`, canonical key for the new fact), plus the `art_of` keys. `aired_at` stays for the existing adapter and old payload compatibility.
- **Schedule box** (`schedule_item`): add `shape="programme"`. Keep `body`, `summary`, `published_at` (change it to **UTC midnight**, not local midnight), and `next[]`. Each `next` row becomes
  `{media_id, series, episode, of, airs_at, url, image, banner_image?, color?, studio?, season?, season_year?}`
  with `airs_at` already the UTC ISO instant from the schedule row's `airingAt`. The
  prose lines and summary are formatted from UTC and carry the literal `UTC` tag;
  they are a fallback, not the fact. (FormRoute's typed-entry adapter reads `next`,
  so duplicating a few art keys per row is simpler than a media lookup table.)
- **Trending item** (`trending_item`): keep `shape="ranking",ordinal,of,source_name,body,image`; add `airs_at` and the `art_of` keys. Rank/ordinal logic is unchanged.

`ZoneInfo` and `config.timezone` leave the plugin: no conversion, no assumed zone,
no local-midnight publication. `users.timezone` is applied later at compose; that
compose-side formatter is FormRoute's work, not this lane's. Old stored configs that
still carry `timezone` are harmless: `_config` already ignores unknown keys. Removing
the key from `config.schema.json` stops new sources from setting a misleading option;
`dk0368_seed.py` becomes stale but still records a public username.

### Ownership of the typed entries

**Yes, declare `shape="programme"` on the schedule item.** The plugin declares the
shape and states typed entry rows; it does not invent episode identity for the facts
layer. FormRoute owns `ItemFacts.entries` (`ProgrammeEntry` with `entry_id`,
`series_id`, `series`, `episode`, `of`, `airs_at`, `picture`) and the eligibility rule;
its adapter decomposes `payload.next` and promotes `airs_at` as an aware UTC instant.
Because the current adapter sets `shape=None` when an item has no `episode`
(`facts/adapters/anilist.py:61-63`), the new declaration is inert until that adapter
lands. That is a dependency to record, not a defect: no prose line will be parsed
into an instant. No IANA zone fact is added; a printed hour comes from the instant at
compose.

### Tests (smart scope), fixture and wall time

What can break, and who notices: a changed payload key can be missing, wrong-typed,
locally converted, or stated when the source omitted it; the FormRoute adapter and
the art lane notice first. Guard only that boundary.

- Update `backend/tests/test_plugin_anilist.py` in place: extend its `media()` fixture
  with the new GraphQL fields; assert the new keys in
  `test_aired_episode_carries_its_numbers`, `test_the_schedule_box_states_what_is_next`
  and `test_a_trending_item_states_its_fetch_order_as_a_ranking`; turn
  `test_times_print_on_the_readers_clock` into a UTC-instant test (same payload under
  two `timezone` config values, byte-equal `airs_at`/`aired_at`); add one assertion
  that the schedule box declares `shape="programme"` and each `next` row carries an
  aware ISO `airs_at`. Add one negative assertion from the recorded response: a media
  with null `extraLarge`, `bannerImage`, `color` and no main animation studio emits
  no corresponding key.
- One recorded-response fixture file, e.g.
  `backend/tests/fixtures/plugins/anilist/recorded-2026-11-28.json`, holding the three
  real public GraphQL answers (list, one schedule page, one trending page) captured
  once at BUILD through the product's `ctx.http`-equivalent client, with a provenance
  note (endpoint, date, git sha, SHA-256). No secrets, no prose beyond what the API
  returns, no live network when tests run. The existing `FakeAniList` MockTransport
  serves this file instead of inline dictionaries.
- No new broad suite, no browser test, no test for the generic web_recipe scraper
  (it is unchanged), no FormRoute/BodyCut test in this lane.

Measured baseline just now, under memguard:
`env PYTHONPATH=backend memguard.sh 2000 180 .venv/bin/python -m pytest -q
backend/tests/test_plugin_anilist.py backend/tests/test_plugin_web_recipe_shape.py`
→ **35 passed in 0.61 s**, memguard peak 185 MB, total wall **2.06 s**, exit 0.
Estimate after the change: same file, roughly 30–35 tests, **2–4 s wall**; the
one-off recorded-response capture is ≤3 requests and **<10 s**; a ruff check on the
one plugin file is <2 s. Total scoped test budget **under 30 s**. A kill or timeout is
a finding, not a reason to raise the limit.

### Rate limits and doc tier

AniList allows about 30 requests a minute; the plugin makes at most one list query,
four schedule pages and two trending queries (≤7) per source per fetch. The field
addition does not change the count. 429 and GraphQL `status: 429` already map to a
typed `rate_limited` failure (`__init__.py:186-217`); one bounded run, no retries.

`harness/harness.toml` names `backend/app/plugins/` as gated, but the built-in plugins
live at repo-root `plugins/`; no harness doc-trigger rule matches this diff. The repo
rule still applies: plugins import only the SDK and use `ctx.http` only. There is no
manifest field and no SDK change, so no ADR is required by the brief's trigger. If
the owner treats removal of the `timezone` config key as an ADR-0045 behaviour
change, that is a `docs/` gated change with a human merge; this lane does not write
it. No reserved seam (`docs/extension-seams.md`) is touched. Facts/contract changes
belong to FormRoute and are gated there.

## 3. Recipe — candidates, config and facts

The shipped `web_recipe` plugin is declarative CSS selectors through `ctx.scrape`
(`backend/app/fetch/scrape.py:47-76`); it does **not** parse JSON-LD. All three
candidates below publish schema.org Recipe JSON-LD on a public recipe page, which is
a good promise that the page has the fields; a build-stage fetch must confirm `robots.txt`
and the DOM selectors. **No site was fetched in this design stage**, so terms and
selector strings are proposals, not measured facts.

| site | why it is a candidate | why not chosen / caveat |
|---|---|---|
| **BBC Good Food** (recommended) | public recipe pages, no login/paywall, schema.org Recipe JSON-LD with yield, total time, ingredients and method; stable semantic classes (`recipe-method__list`, `recipe-ingredients__list`, metadata duration) | Immediate Media copyright; one private capture with credit only, no republished recipe in docs; confirm `robots.txt` allows `/recipes/` |
| King Arthur Baking | detailed schema.org Recipe, explicit yield and times, method-first steps, static HTML | brand terms may restrict automated use; confirm before fetch |
| Serious Eats | clean schema.org Recipe and unusually explicit method steps | Dotdash Meredith terms, ad-heavy markup, selectors drift more often |

A rejected fourth: NYT Cooking — paywall and restrictive terms; the engine's own
full-story rule (ADR-0091) stops at a paywall.

**Config for the recommended source** (one recipe page is the "listing"; `items: "body"`
gives one item, `limit: 1`). Add it to the dev profile with `add_configured`, plugin
id `web_recipe`, then run `run_ingest` for that source only:

```json
{
  "url": "https://www.bbcgoodfood.com/recipes/<chosen-slug>",
  "mode": "http",
  "items": "body",
  "limit": 1,
  "fields": {
    "title":     {"selector": "h1"},
    "url":       {"selector": "link[rel=canonical]", "attr": "href"},
    "steps":     {"selector": ".recipe-method__list", "html": true},
    "ingredients": {"selector": ".recipe-ingredients__list", "html": true},
    "yield":     {"selector": ".recipe-ingredients__header"},
    "total_time":{"selector": ".recipe-metadata__duration"},
    "source_name": {"selector": "meta[property='og:site_name']", "attr": "content", "required": false},
    "author":    {"selector": ".recipe-byline__author", "required": false},
    "image":     {"selector": "meta[property='og:image']", "attr": "content", "required": false}
  }
}
```

Two key rules for BUILD: (1) read `robots.txt` through the guarded client first and
stop on `Disallow`; (2) the yield text must be shaped like `4 servings`, not
`Serves 4` — `facts/shapes.py:_makes` (`:160-174`) parses only `^\d+\s+(.+)$`. If the
page states only `Serves 4`, map the selector to a JSON-LD-derived `4 servings` value
or accept `makes=None` and record the limit. Durations such as `35 min` or `PT35M`
both parse (`duration_s`, `:116-135`).

**Facts it will yield** through `facts/adapters/web_recipe.py` and
`facts/shapes.py:procedure()`:

- payload: `shape="procedure"`, ordered `steps`, `ingredients`, optional `tools`,
  `yield`, `total_time`, `image`, `source_name`, `author`, `body`;
- typed: `ShapeFacts.steps: Step[]` in source order (with a `Quantity` only when a
  step opens with one), `ingredients: Ingredient[]`, `tools: str[]`,
  `makes: Makes{value,unit}`, `duration_s: int` seconds, `Picture` from `image`.
  A method with fewer than two steps stays Story by contract. `body` still carries
  the article text; FormRoute later decides how the Procedure prints it.

## 4. Capture plan

**Account/list:** use the existing dev account `dk0368` and its paper
`65048c32…` (verified in the DB). Its four AniList sources include `itsac3d` — the
list behind every saved AniList item — plus `dhawk`, `xinil` and `josh`. Public
usernames only; no credential was read or printed. Refresh only the AniList sources
and the new recipe source.

**How many captures:** **one crowded capture now is the honest recommendation.**
AniList's schedule is relative to fetch time, so a past quiet week cannot be
re-created; a quiet day needs either a second paper with one AniList source
(`upcoming_days: 1`, `trending_anime: false`) or a later date when the list has ≤2
episodes. The existing `watching-2026-11-15.json` (2 episodes, no art) stays the
labelled negative control; it is not evidence for the new fields. If the manager
wants both variants in one build, add the second paper — that is a new dev setup,
not a plugin change. Propose names `live-2026-11-28` (crowded, required) and
`watching-2026-11-28` (same pool by 24 h day, cheap because it is the same DB read).
This gives the art lane a crowded day and a day-window comparator; a genuinely
quiet week remains a later decision.

**Storage and naming:** raw files under `harness-local/corpus/real/<name>.json`,
schema 1, byte-identical structure to the six existing files. Record in this
evidence folder a `MANIFEST.txt` (or JSON) with: UTC capture time, git sha, name,
window, profile id and user id (public ids), per-plugin item counts, raw SHA-256,
measured-copy SHA-256 when made, plugin manifest versions, fetch counts and the
recipe source URL + robots verdict. No item text, title or secret goes into the
manifest or stdout. The recorded AniList response fixture carries its own provenance
note and hash.

**BodyCut's minimal CI extracts:** BodyCut's design
(`evidence/bodycut-design/DESIGN.md:181-184`) asks for tracked, pinned extracts
instead of untracked 43 MB corpus days. Build a dev-only extractor here that reads a
frozen day and emits, for each named case, one small JSON object containing only:
`item_id`, `version_id`, `kind`, `plugin`, `title`, `published_at`, `payload.body`
blocks (including image kind and any stated size), and the shape facts the case
asserts; plus `provenance {source_file, source_sha256, git_sha, window, item_ids,
counts}`. Target: at most one long-read case, one quiet case, one crowded case and
one recipe case, **under 2 MB total**. The tracked location and test wiring belong to
BodyCut (`backend/tests/test_curated_body_cut.py`); SourceCapture supplies the bytes,
the extractor and the hashes, and does not touch that lane's files. A stale-source
falsifier: change one source SHA in the manifest and the extractor must refuse to
overwrite the pinned file.

## 5. Risks

- **Terms / robots:** a recipe fetch without a robots check would break the engine's
  own rule (ADR-0091). Build must check `robots.txt` first, one page, no retries, and
  stop if disallowed. The candidate table is unverified until then.
- **Rate limits:** four AniList sources × ≤7 requests is the ceiling; a 429 is a
  typed failure, not a retry. Recipe is ≤2 requests. No test fetches live data.
- **Image hot-linking:** the review renderer draws raw URLs
  (`frontend/src/lib/curated/picture-src.ts:18-20`) and the foundation-shots browser
  blocked external image requests. For the picture crit, cache a bounded set of
  extraLarge/banner bytes under this evidence folder (`images/<sha256>.jpg` with URL,
  fetched_at, source sha and size in a ledger), then make a **derived** measured copy
  whose picture URLs point at `/source-capture/<sha>.jpg` served from a temporary
  symlink into the detached worktree's `frontend/static/`. Never rewrite the frozen
  raw corpus. Ceiling: 10 GETs, 5 MB each, one run; abort on the first failure. If
  the owner does not want the cache, say so: art cannot be judged, only slots.
- **Secrets in logs:** capture and fixture scripts print counts and hashes only.
  `DATABASE_URL`, `DKT_PASSWORD` and user ids never appear in stdout, tests or this
  document beyond the public dev username. AniList is a public API with no key.
- **Stale evidence:** saved corpora are historical; all new-field claims are scoped
  to the new capture's date and hashes. A rerun produces a new name and hash; never
  overwrite a frozen day.
- **Zone drift:** leaving `timezone` in the plugin would let two authors (plugin and
  compose) decide the printed hour. Removing it and keeping UTC instants closes that
  class; FormRoute must consume the instant, not the prose.
- **Selectors:** BBC Good Food markup can change. One recorded page makes the
  failure visible; a fallback to King Arthur Baking is cheap if robots permit.

## Strongest rival and why it loses

**Rival:** skip the plugin diff; use saved medium covers, prose dates and a
synthetic recipe payload, then render the forms. It is the smallest change and needs
no network. It loses on measured evidence: AniListArt proved `extraLarge` cannot be
derived from the hashed `large` URL (404), 5 of 15 saved media have no banner, no
saved payload states `color`, `studio` or `airs_at`, and no saved corpus has a
recipe. FormRoute would be choosing forms from invented facts. A second rival —
parse schema.org JSON-LD inside `web_recipe` — is a real option if the chosen DOM
selectors fail, but it changes the plugin's selector contract and needs an owner
decision; one site with recorded CSS selectors is the lazier first move.

## Falsifiers for the build stage (before any claim)

| failure class (evidence-discipline) | probe | expected |
|---|---|---|
| stale record | scan the six saved days for `shape`, `airs_at`, `steps` | zero; proves why a new capture is needed |
| two authors (zone) | same recorded response with two `timezone` config values | payload bytes identical; no local hour in facts |
| unbound claim | media with null art fields | keys absent, no URL or colour invented |
| broken association | schedule row with episode + `airingAt` | one `next` row per row, source order, UTC ISO instant, no dedupe by title |
| order and continuity | recorded recipe with five steps | step order in payload equals DOM order; typed steps preserve it |
| boundary off-by-one | studio connection with no main animation studio | no `studio` key; no first-node guess |
| label outranks evidence | schedule box `shape="programme"` with no `next` | no printed form; FormRoute's eligibility refuses it |

## Size, seams and doc triggers

`plugins/anilist/anilist/__init__.py` is about 600 lines; adding `art_of` plus fields
stays under the repository's 700-line Python ceiling — **verify with
`make check-sizes` at BUILD**, do not raise a budget. `config.schema.json` loses one
property. No Svelte, no backend service, no SDK and no manifest change. Harness doc
trigger: no match for root `plugins/`; plugin boundary rules still apply. FormRoute's
facts adapter, BodyCut's contracts and any style JSON are gated in their own lanes.

## Recommendation and decisions needed

1. **Capture scope** — **one crowded capture now** (plus the cheap day-window
   copy); quiet week later or via a second paper. Option (b) two papers now costs a
   dev setup and one more refresh.
2. **Recipe site** — **BBC Good Food**, subject to a robots check at build. Fallbacks:
   King Arthur Baking, then Serious Eats. Need owner approval to fetch one recipe at
   all (this stage fetched nothing).
3. **`timezone` config key** — **remove from plugin schema and DEFAULTS**; old stored
   configs are ignored; compose converts from `users.timezone`. Option (b) keep it
   as a deprecated ignored key is one line smaller but misleading.
4. **Image cache** — **yes, bounded derived cache** for the picture crit (10 GETs,
   5 MB each), no rewrite of the frozen corpus. Option (b) no cache: no art verdict.
5. **Dev-tool edit** — **wrapper in this evidence folder**, not an edit to
   `harness-local/freeze/capture_day.py`, which other lanes may be reading.

## Claims / evidence / not proved / viewed

| claim | probe | result | limit |
|---|---|---|---|
| Corpus tool and command identified | read `capture_day.py:1-140` and `dk0368_seed.py` | exact env names and SQL path | no capture was run |
| `inputs/` are symlinks made by a script | `ls -l` + `run_baseline.py:366-372` | five symlinks, hashes in `results.json` | no new baseline run |
| Dev account, lists and paper exist | read-only DB queries via `.venv/bin/python` + psycopg | user `dk0368`, 24 sources, four AniList usernames, last fetch 2026-11-22 | no item content read; DB state can change before build |
| Plugin at tip already emits some shapes | read `plugins/anilist/anilist/__init__.py:396-500` | `programme` on episodes, `ranking` on trending; no shape on schedule | not a saved-corpus claim |
| Scoped test baseline | memguard + pytest command above | 35 passed in 0.61 s, 2.06 s wall, exit 0 | tests not yet changed; estimate is not a post-change measurement |
| Three recipe candidates and selectors are proposals | repo scan found no saved recipe HTML; no network read | candidate table | ToS, robots and DOM selectors unverified |

**Not proved:** no capture, no plugin diff, no recipe fetch, no render, no screenshot,
no `make check-sizes`, no harness gate. All GraphQL field names are from the source
queries plus the plugin-skill read of the public schema in `evidence/anilist-art/KICKOFF.md`;
a build-stage recorded response is the proof.

**Viewed:** root/harness AGENTS, `agent-protocol.md` (including the updated Test smart
block), be-ambitious, ponytail, evidence-discipline skills; foundation-shots REPORT §2,
formroute-design DESIGN, anilist-art KICKOFF, paper-real-route-base README and runner,
bodycut-design DESIGN; `capture_day.py`, `to_days.py`, `dk0368_seed.py`,
`backfill_measured.py`, `review.py`, `run_baseline.py`; the AniList, web_recipe,
recipe, scrape and facts adapter files; both plugin manifests and config schemas;
harness doc triggers; `picture-src.ts`; plugin tests; six saved corpus headers.

CLEANUP: removed nothing — no temp script, scratch file, log, server, browser, port
or worktree was created; no product, test, style, doc, task or corpus file was touched.
Kept only `harness-local/agent-workflow/evidence/source-capture/DESIGN.md` (this
packet). The two read-only DB queries and the scoped pytest run created no repo file;
no cache directory was left behind. Another lane's files were read only.
