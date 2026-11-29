# SourceCapture — EVIDENCE exit

**Claim:** a fresh, hash-recorded real day now carries typed `programme` and
`ranking` payloads, UTC `airs_at` epochs, AniList key-art fields and one labelled
generic-scraper stand-in. The reader-visible AniList prose is byte-identical to
tip; the timezone setting stays and is only marked deprecated.

Worktree: `/Users/dkat/Documents/cs/thedailytea-wt/source-capture`, branch
`lane/source-capture`, base `8261d4f0`. No shared checkout file, task, stage or
commit was touched. No `make verify-fast`/`verify-full` was run (delegate rule).

## 1. Plugin diff (3 product files)

| file | change |
|---|---|
| `plugins/anilist/anilist/__init__.py` | +102/-6: both GraphQL media selections gain `extraLarge`, `color`, `bannerImage`, main `studios{isAnimationStudio}`, `season`, `seasonYear`, `nextAiringEpisode{airingAt}`; new `art_of`, `_utc_iso`, `_next_row`; `Airing` carries `media`; episode and trending payloads gain additive UTC/art keys; schedule box declares `shape="programme"` and each `next` row carries `airs_at`, `series`, `url`, art. Existing `image` (large), prose, `_when`, timezone and local-midnight publication are unchanged. |
| `plugins/anilist/config.schema.json` | +1/-1: `timezone.description` says deprecated for typed facts; default and key remain. |
| `backend/tests/test_plugin_anilist.py` | +129/-3: one recorded-response fixture, three falsifier tests, and the existing schedule-box assertion widened to the additive keys. |
| `backend/tests/fixtures/plugins/anilist/recorded-2026-11-28.json` | new, SHA-256 `25bc87eab025dbc41645eeed26fa3ce9af003816f3e54e166de6648b7c0c04ec`. |

No SDK or manifest field changed. `plugin-boundary.txt` records the grep:
imports are stdlib + `app.plugins.*`, and the only network call is one
`ctx.http.post`. `check-sizes.log`: `882 files, 10 over ceiling, 433 budgets, 0
problem(s)`, exit 0 (the 10 over-ceiling files are pre-existing). `ruff-check.log`:
all checks passed; `ruff format --check` is clean. Doc trigger: `harness.toml`
names `backend/app/plugins/`, not repo-root `plugins/`, so no harness rule fired;
the follow-up ADR is recorded in `FOLLOWUP-timezone.md`.

## 2. Tests — smart scope and wall time

| step | command (under shared `memguard.sh`) | result | wall | rc |
|---|---|---|---:|---:|
| baseline before edits | `pytest -q backend/tests/test_plugin_anilist.py backend/tests/test_plugin_web_recipe_shape.py` (tip) | 35 passed | 2.06 s | 0 |
| red | `pytest -q backend/tests/test_plugin_anilist.py -k recorded` | 2 failed (`airs_at`, `image_extra_large` KeyError), 1 passed (prose digest) | 1.56 s | 1 |
| green | `pytest -q backend/tests/test_plugin_anilist.py backend/tests/test_curated_anilist_facts.py` | **47 passed** | **1.04 s** | 0 |

Memguard peaks: 188 MB red, 162 MB green. `tests-red.log` and
`tests-green-final.log` hold the exact output. No live network reached any test;
`RecordedAniList` serves the one fixture through `httpx.MockTransport`.

The decisive falsifier passes: each payload `airs_at` is an aware ISO instant
whose `.timestamp()` equals AniList's `airingAt` epoch, for an aired episode, a
schedule `next` row and a trending item. The byte-identity falsifier passes: the
five recorded items' `{title,url,summary,body,published_at,image}` digests equal
the digests computed from unmodified tip code (`baseline-prose.json`). Absent
`extraLarge`/banner/colour/studio emits no invented key.

## 3. Capture and manifest

- **Manifest:** `harness-local/agent-workflow/evidence/source-capture/capture-manifest.json`.
  It records per-file SHA-256, bytes, window, profile, git sha, plugin file hashes,
  fixture/config/page hashes, fetch times and shape/key counts.
- `harness-local/corpus/real/live-2026-11-28.json` — SHA-256
  `7d67eadd89ce87efe72fe331a17de8bef602e083554778fe9eb84ffd01073a09`, 507 items,
  28,070 KB.
- `harness-local/corpus/real/watching-2026-11-28.json` — SHA-256
  `8bf9d7dd632e12d98d988f5bfee8645dbf7dca925a95479911e29088d03348cc`, 2 items.
- **Shape counts:** live day `ranking=9, programme=3, procedure=1`; day copy
  `programme=2`. All six pre-existing days still have **zero** shapes. The
  `procedure` payload is the labelled stand-in: **stand-in for a future
  food-recipe source, captured through the generic web_recipe scraper**. No form
  or shape is attributed to `web_recipe`; the shape comes from the generic
  `steps`/`ingredients` selector fields already mapped by ADR-0097.
- **Fetch:** one bounded AniList ingest (4 configured sources, ≤7 requests each;
  12 appended versions, one source answered `not_found`) and one single-page
  stand-in fetch through the generic scraper (1 appended item). Guarded by
  `HEAVY_SLOTS=1 tools/heavy.sh` + `memguard.sh`. Logs: `fetch-for-capture-final.log`,
  `fetch-standin.log`, `capture-run-final.log`. No retries.
- **Stand-in evidence:** `bbcgoodfood-provenance.json` and
  `bbcgoodfood-page-2026-11-28.html` (SHA-256
  `623f98f0dbdda6d435888bea1cb7f1a32944319b3c48f8d5a0c4b6a9080152e8`).
  `robots.txt` allows generic recipe paths and states `ai-train=no` (not our use).
  Immediate terms forbid copying except as permitted; the site's stated personal-use
  permission is the basis for this private, credited, non-commercial capture.

## 4. Image cache

`harness-local/image-cache/source-capture/` holds 10 files (743,075 bytes total)
with a `.json` sidecar per file: source URL, source page, credit, plugin, sha256,
bytes, cached time. Hard caps: 10 GETs, 5 MB per response, 500 MB total,
refuse-new at the cap (`image-cache-ledger.json`). The final run used 10
responses with zero failures and no retries. `harness-local/corpus/measured/live-2026-11-28.json` is a **derived**
copy whose picture URLs point at `/source-capture/<sha>.jpg`; the frozen raw day
was not rewritten. No browser render was run, so hot-link independence in a
render is not yet proved; a future review worktree must symlink
`frontend/static/source-capture` to this cache.

## 5. Not proved / defects outside this lane

- No A4/phone render, screenshot, picture crit, BodyCut extract or form-route
  proof was produced. Compile-time shape counts are not a printed-page claim.
- The dev DB predates tip's `sources.stated_name` column. The first product
  ingest failed with `psycopg.errors.UndefinedColumn` before writing items; the
  build used the product's scoped `PoolRepository`, `version_row` and
  `store_batch` directly, skipping only the source-name update. No migration was
  run. This is a shared DB/schema drift defect, not fixed here.
- One AniList list answered `not_found` on the fetch; the other three supplied
  the captured programme and ranking facts.
- Setup failures, not product failures: the first heavy-slot wait timed out
  (exit 75) behind another lane; a relative `.venv` path and a wrong `parents`
  index in the probe scripts were corrected before any capture. No memguard kill.
- The stand-in's `steps` selector includes the site's five "step N" labels
  alongside its five step texts (10 `steps` payload entries). It is a labelled
  stand-in, not a clean procedure source; a future food-recipe source should
  replace it.

## 6. Viewed and cleanup

Viewed: protocol, both AGENTS, design/evidence lane files, plugin and adapter
source, tests, corpus tool, recipe/recipe-preview code, scrape host, harness doc
triggers, DB schema columns (counts only), robots and terms pages, and every
artifact named above.

CLEANUP: removed all obsolete candidate-site probes, superseded logs and scratch
scripts from the evidence folder; no server, browser, port, process or temp file
remains. Kept the private corpus, image cache and symlinked read-only source files
in the isolated worktree because they are the deliverable and must not be written
into the shared checkout. Touched no other lane's file; no shared commit, stage,
reset, worktree cleanup or harness task was performed.
